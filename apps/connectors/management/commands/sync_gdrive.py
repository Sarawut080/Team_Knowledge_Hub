from django.core.management.base import BaseCommand

from apps.connectors.services.gdrive import sync_gdrive_changes


class Command(BaseCommand):
    help = "Sync Google Drive shared folders incrementally via Service Account."

    def handle(self, *args, **options):
        res = sync_gdrive_changes()
        self.stdout.write(f"Google Drive sync: {res}")
