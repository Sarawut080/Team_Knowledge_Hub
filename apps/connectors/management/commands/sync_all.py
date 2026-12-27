from django.core.management.base import BaseCommand

from apps.connectors.services.clickup import sync_clickup_tasks
from apps.connectors.services.discord import sync_discord_channels
from apps.connectors.services.gdrive import sync_gdrive_changes


class Command(BaseCommand):
    help = "Run all configured external connectors (ClickUp, Google Drive, Discord)."

    def handle(self, *args, **options):
        for label, fn in (
            ("ClickUp", sync_clickup_tasks),
            ("Google Drive", sync_gdrive_changes),
            ("Discord", sync_discord_channels),
        ):
            res = fn()
            self.stdout.write(f"[{label}] {res}")
