import time

from django.core.management.base import BaseCommand

from tasks_overdue.services import OverdueTaskService


class Command(BaseCommand):
    help = "Automatically mark tasks past their due date and not DONE as OVERDUE."

    def add_arguments(self, parser):
        parser.add_argument(
            "--loop",
            action="store_true",
            help="Continuously poll on an interval (for background worker containers).",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=60,
            help="Polling interval in seconds when --loop is enabled (default: 60).",
        )

    def handle(self, *args, **options):
        run_loop = options["loop"]
        interval = max(5, options["interval"])

        while True:
            result = OverdueTaskService.sync_overdue_tasks()
            self.stdout.write(
                self.style.SUCCESS(
                    f"[{result.checked_at}] Marked {result.updated_count} task(s) as OVERDUE. IDs={result.task_ids}"
                )
            )
            if not run_loop:
                break
            time.sleep(interval)
