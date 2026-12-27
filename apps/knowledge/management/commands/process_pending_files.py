"""Management command: python manage.py process_pending_files (recovery after uvicorn restart)."""
from django.core.management.base import BaseCommand

from apps.chat.models import FileAsset
from apps.knowledge.services.extractors import index_file_asset


class Command(BaseCommand):
    help = "Recover and index any FileAsset stuck in 'pending' status."

    def handle(self, *args, **options):
        pending = list(FileAsset.objects.filter(extracted_status=FileAsset.ExtractedStatus.PENDING))
        processed = 0
        for asset in pending:
            index_file_asset(asset)
            processed += 1
        self.stdout.write(self.style.SUCCESS(f"Processed {processed} pending file(s)."))
