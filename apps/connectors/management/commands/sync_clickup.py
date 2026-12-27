from django.core.management.base import BaseCommand

from apps.connectors.services.clickup import sync_clickup_tasks


class Command(BaseCommand):
    help = "Sync ClickUp tasks incrementally via API v2."

    def handle(self, *args, **options):
        res = sync_clickup_tasks()
        self.stdout.write(f"ClickUp sync: {res}")
