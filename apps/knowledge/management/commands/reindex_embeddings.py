"""Management command: python manage.py reindex_embeddings (run when switching Cloud <-> Local bge-m3)."""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection

from apps.knowledge.models import KnowledgeChunk
from apps.knowledge.services.ai_gateway import get_ai_gateway


class Command(BaseCommand):
    help = "Re-embed all KnowledgeChunks using the currently configured EMBEDDING_MODEL."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=32)

    def handle(self, *args, **options):
        batch_size = max(1, int(options["batch_size"]))
        gateway = get_ai_gateway()
        target_model = gateway.embedding_model
        use_pgvector = bool(getattr(settings, "USE_PGVECTOR", False)) and connection.vendor == "postgresql"

        qs = list(KnowledgeChunk.objects.all().order_by("id"))
        total = len(qs)
        updated = 0

        for i in range(0, total, batch_size):
            batch = qs[i : i + batch_size]
            vectors = gateway.embed_texts([c.content for c in batch])
            for chunk, vec in zip(batch, vectors, strict=True):
                chunk.embedding_model = target_model
                chunk.embedding_json = vec
            KnowledgeChunk.objects.bulk_update(batch, ["embedding_model", "embedding_json"])
            if use_pgvector:
                with connection.cursor() as cursor:
                    for chunk, vec in zip(batch, vectors, strict=True):
                        vec_literal = "[" + ",".join(f"{v:.6f}" for v in vec) + "]"
                        cursor.execute(
                            "UPDATE knowledge_chunks SET embedding = %s::vector WHERE id = %s",
                            [vec_literal, chunk.id],
                        )
            updated += len(batch)

        self.stdout.write(
            self.style.SUCCESS(f"Re-indexed {updated}/{total} chunk(s) with model '{target_model}'.")
        )
