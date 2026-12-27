"""Dual-mode Hybrid Search backend (PG17 + pgvector HNSW OR PG17 pg_trgm + Python cosine RRF).

Fixes applied from Advisor audit:
1. Uses pg_trgm word_similarity (`<%`) instead of full-string `%` so Thai unspaced queries match 500-800 char chunks.
2. Filters strictly by `embedding_model` to prevent mixing vectors across model migrations.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Q

from apps.knowledge.models import KnowledgeChunk


@dataclass
class SearchHit:
    id: str
    source_type: str
    ref_id: str
    title: str
    content: str
    source_url: str
    updated_at: object
    score: float


class SearchBackend(Protocol):
    def hybrid_search(
        self,
        query_text: str,
        query_vec: list[float] | None,
        embedding_model: str,
        *,
        source_filter: str | None = None,
        date_from: date | None = None,
        top_k: int = 8,
    ) -> list[SearchHit]: ...


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class PgVectorHybridBackend:
    """Native PostgreSQL + pgvector(1024) + pg_trgm word_similarity (<%) + RRF."""

    def hybrid_search(
        self,
        query_text: str,
        query_vec: list[float] | None,
        embedding_model: str,
        *,
        source_filter: str | None = None,
        date_from: date | None = None,
        top_k: int = 8,
    ) -> list[SearchHit]:
        if not query_vec:
            return PostgresFallbackSearchBackend().hybrid_search(
                query_text,
                query_vec,
                embedding_model,
                source_filter=source_filter,
                date_from=date_from,
                top_k=top_k,
            )

        vec_literal = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"
        extra_clauses = ["embedding_model = %s"]
        extra_params: list[object] = [embedding_model]
        if source_filter:
            extra_clauses.append("source_type = %s")
            extra_params.append(source_filter)
        if date_from:
            extra_clauses.append("updated_at >= %s")
            extra_params.append(date_from)
        where_sql = " AND ".join(extra_clauses)

        sql = f"""
        WITH vec_search AS (
            SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS rank_vec
            FROM knowledge_chunks
            WHERE {where_sql} AND embedding IS NOT NULL
            ORDER BY embedding <=> %s::vector
            LIMIT 25
        ),
        kw_search AS (
            SELECT id, ROW_NUMBER() OVER (
                ORDER BY (
                    word_similarity(%s, coalesce(title, '') || ' ' || coalesce(content, '')) +
                    ts_rank(to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(content, '')),
                            plainto_tsquery('simple', %s))
                ) DESC
            ) AS rank_kw
            FROM knowledge_chunks
            WHERE {where_sql}
              AND (
                %s <%% (coalesce(title, '') || ' ' || coalesce(content, ''))
                OR to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(content, ''))
                   @@ plainto_tsquery('simple', %s)
              )
            LIMIT 25
        ),
        rrf AS (
            SELECT
                COALESCE(v.id, k.id) AS id,
                COALESCE(1.0 / (60 + v.rank_vec), 0.0) * 0.7 +
                COALESCE(1.0 / (60 + k.rank_kw), 0.0) * 0.3 AS score
            FROM vec_search v
            FULL OUTER JOIN kw_search k ON v.id = k.id
        )
        SELECT c.id, c.source_type, c.ref_id, c.title, c.content, c.source_url, c.updated_at, r.score
        FROM rrf r
        JOIN knowledge_chunks c ON c.id = r.id
        ORDER BY r.score DESC
        LIMIT %s;
        """
        params = [
            vec_literal,
            *extra_params,
            vec_literal,
            query_text,
            query_text,
            *extra_params,
            query_text,
            query_text,
            top_k,
        ]
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.25")
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        return [
            SearchHit(
                id=str(row[0]),
                source_type=row[1],
                ref_id=str(row[2]),
                title=row[3],
                content=row[4],
                source_url=row[5],
                updated_at=row[6],
                score=float(row[7]),
            )
            for row in rows
        ]


class PostgresFallbackSearchBackend:
    """PG17 pg_trgm word_similarity (<%) + pure-Python cosine similarity RRF (no pgvector DLL needed)."""

    def hybrid_search(
        self,
        query_text: str,
        query_vec: list[float] | None,
        embedding_model: str,
        *,
        source_filter: str | None = None,
        date_from: date | None = None,
        top_k: int = 8,
    ) -> list[SearchHit]:
        base_qs = KnowledgeChunk.objects.filter(embedding_model=embedding_model)
        if source_filter:
            base_qs = base_qs.filter(source_type=source_filter)
        if date_from:
            base_qs = base_qs.filter(updated_at__date__gte=date_from)

        # 1. Keyword/Trigram candidates
        kw_ranks: dict[str, int] = {}
        clean_q = (query_text or "").strip()
        if clean_q:
            if connection.vendor == "postgresql":
                kw_ids = self._pg_trgm_keyword_ids(
                    clean_q,
                    embedding_model=embedding_model,
                    source_filter=source_filter,
                    date_from=date_from,
                )
            else:
                tokens = [t for t in clean_q.split() if t]
                q_obj = Q(title__icontains=clean_q) | Q(content__icontains=clean_q)
                for tok in tokens[:5]:
                    q_obj |= Q(title__icontains=tok) | Q(content__icontains=tok)
                kw_ids = [str(cid) for cid in base_qs.filter(q_obj).values_list("id", flat=True)[:25]]
            for rank, cid in enumerate(kw_ids, start=1):
                kw_ranks[cid] = rank

        # 2. Vector similarity over embedding_json (strictly filtered by embedding_model)
        vec_ranks: dict[str, int] = {}
        chunks_by_id: dict[str, KnowledgeChunk] = {}
        candidates = list(base_qs.order_by("-updated_at")[:500])
        for chunk in candidates:
            chunks_by_id[str(chunk.id)] = chunk

        if query_vec:
            scored_vec: list[tuple[float, str]] = []
            for cid, chunk in chunks_by_id.items():
                emb = chunk.embedding_json
                if isinstance(emb, list) and emb:
                    sim = _cosine_similarity(query_vec, emb)
                    if sim > 0.12:
                        scored_vec.append((sim, cid))
            scored_vec.sort(key=lambda pair: pair[0], reverse=True)
            for rank, (_, cid) in enumerate(scored_vec[:25], start=1):
                vec_ranks[cid] = rank

        # 3. Reciprocal Rank Fusion (0.7 vector + 0.3 keyword, k=60)
        all_ids = set(kw_ranks.keys()) | set(vec_ranks.keys())
        if not all_ids:
            return []

        fused: list[tuple[float, str]] = []
        for cid in all_ids:
            v_score = (1.0 / (60 + vec_ranks[cid])) * 0.7 if cid in vec_ranks else 0.0
            k_score = (1.0 / (60 + kw_ranks[cid])) * 0.3 if cid in kw_ranks else 0.0
            fused.append((v_score + k_score, cid))
        fused.sort(key=lambda pair: pair[0], reverse=True)

        missing_ids = [cid for _, cid in fused[:top_k] if cid not in chunks_by_id]
        if missing_ids:
            for chunk in KnowledgeChunk.objects.filter(id__in=missing_ids):
                chunks_by_id[str(chunk.id)] = chunk

        results: list[SearchHit] = []
        for score, cid in fused[:top_k]:
            chunk = chunks_by_id.get(cid)
            if not chunk:
                continue
            results.append(
                SearchHit(
                    id=str(chunk.id),
                    source_type=chunk.source_type,
                    ref_id=str(chunk.ref_id),
                    title=chunk.title,
                    content=chunk.content,
                    source_url=chunk.source_url,
                    updated_at=chunk.updated_at,
                    score=round(score, 6),
                )
            )
        return results

    @staticmethod
    def _pg_trgm_keyword_ids(
        query_text: str,
        *,
        embedding_model: str,
        source_filter: str | None,
        date_from: date | None,
    ) -> list[str]:
        clauses = ["embedding_model = %s"]
        params: list[object] = [embedding_model]
        if source_filter:
            clauses.append("source_type = %s")
            params.append(source_filter)
        if date_from:
            clauses.append("updated_at::date >= %s")
            params.append(date_from)
        where_sql = " AND ".join(clauses)

        sql = f"""
        SELECT id
        FROM knowledge_chunks
        WHERE {where_sql}
          AND (
            %s <%% (coalesce(title, '') || ' ' || coalesce(content, ''))
            OR title ILIKE %s
            OR content ILIKE %s
            OR to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(content, ''))
               @@ plainto_tsquery('simple', %s)
          )
        ORDER BY word_similarity(%s, coalesce(title, '') || ' ' || coalesce(content, '')) DESC
        LIMIT 25;
        """
        like_pat = f"%{query_text}%"
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.25")
                cursor.execute(
                    sql,
                    [*params, query_text, like_pat, like_pat, query_text, query_text],
                )
                return [str(row[0]) for row in cursor.fetchall()]
        except Exception:
            # Fallback to ORM icontains if pg_trgm extension not enabled on a test DB
            qs = KnowledgeChunk.objects.filter(embedding_model=embedding_model).filter(
                Q(title__icontains=query_text) | Q(content__icontains=query_text)
            )
            if source_filter:
                qs = qs.filter(source_type=source_filter)
            if date_from:
                qs = qs.filter(updated_at__date__gte=date_from)
            return [str(cid) for cid in qs.values_list("id", flat=True)[:25]]


def get_search_backend() -> SearchBackend:
    if getattr(settings, "USE_PGVECTOR", False) and connection.vendor == "postgresql":
        return PgVectorHybridBackend()
    return PostgresFallbackSearchBackend()
