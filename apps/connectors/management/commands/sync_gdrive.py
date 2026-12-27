from django.core.management.base import BaseCommand

from apps.connectors.services.gdrive import sync_gdrive_changes


class Command(BaseCommand):
    help = "Sync Google Drive (Local G:\\My Drive mount or Service Account) into RAG."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dir",
            action="append",
            dest="dirs",
            default=None,
            help="Subfolder under GDRIVE_LOCAL_ROOT to sync (repeatable, e.g. --dir 03_Smart_City)",
        )
        parser.add_argument(
            "--max-files",
            type=int,
            default=0,
            help="Limit number of new/updated files processed in one run (0 = unlimited)",
        )

    def handle(self, *args, **options):
        res = sync_gdrive_changes(
            include_dirs=options["dirs"],
            max_files=max(0, int(options["max_files"])),
        )
        self.stdout.write(f"Google Drive sync: {res}")
