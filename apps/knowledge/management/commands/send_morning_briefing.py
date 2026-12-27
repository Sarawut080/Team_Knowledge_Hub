"""Management command: python manage.py send_morning_briefing [--date YYYY-MM-DD] [--dry-run]"""
from datetime import date, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.knowledge.models import DailyDigest
from apps.linebot.services import push_line_message


class Command(BaseCommand):
    help = "Push yesterday's Daily Digest summary to LINE OA target group/user."

    def add_arguments(self, parser):
        parser.add_argument("--date", type=str, default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        target_date = (
            date.fromisoformat(options["date"])
            if options["date"]
            else (timezone.localdate() - timedelta(days=1))
        )
        digests = list(DailyDigest.objects.filter(digest_date=target_date))
        if not digests:
            self.stdout.write(f"No daily digests found for {target_date}.")
            return

        lines = [f"สรุปงานประจำวันที่ {target_date.isoformat()}"]
        for d in digests[:5]:
            first_line = next(
                (ln.strip("-# ") for ln in d.summary_markdown.splitlines() if ln.strip()),
                d.scope_name,
            )
            lines.append(f"• {d.scope_name}: {first_line[:120]}")
        base_url = getattr(settings, "PUBLIC_BASE_URL", "http://127.0.0.1:8000")
        lines.append(f"ดูฉบับเต็ม: {base_url}/digest/?date={target_date.isoformat()}")
        message = "\n".join(lines)

        if options["dry_run"]:
            self.stdout.write(message)
            return

        target_id = getattr(settings, "LINE_BRIEFING_TARGET_ID", "")
        if not target_id:
            self.stdout.write(self.style.WARNING("LINE_BRIEFING_TARGET_ID not set; skipping push."))
            return

        ok = push_line_message(target_id, message)
        if ok:
            self.stdout.write(self.style.SUCCESS("Morning briefing pushed to LINE."))
        else:
            self.stdout.write(self.style.ERROR("Failed to push morning briefing to LINE."))
