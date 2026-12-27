"""Management command: python manage.py build_daily_digest [--date YYYY-MM-DD] [--dry-run]"""
from datetime import date

from django.core.management.base import BaseCommand

from apps.knowledge.services.digest import build_daily_digests


class Command(BaseCommand):
    help = "Summarize undigested team chat & external events into DailyDigest and index into RAG."

    def add_arguments(self, parser):
        parser.add_argument("--date", type=str, default="", help="Target digest date (YYYY-MM-DD)")
        parser.add_argument("--dry-run", action="store_true", help="Do not write changes")

    def handle(self, *args, **options):
        target = date.fromisoformat(options["date"]) if options["date"] else None
        digests = build_daily_digests(target_date=target, dry_run=options["dry_run"])
        self.stdout.write(self.style.SUCCESS(f"Built {len(digests)} daily digest(s)."))
