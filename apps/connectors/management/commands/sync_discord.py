from django.core.management.base import BaseCommand

from apps.connectors.services.discord import sync_discord_channels


class Command(BaseCommand):
    help = "Pull Discord channel messages incrementally via REST API v10."

    def handle(self, *args, **options):
        res = sync_discord_channels()
        self.stdout.write(f"Discord sync: {res}")
