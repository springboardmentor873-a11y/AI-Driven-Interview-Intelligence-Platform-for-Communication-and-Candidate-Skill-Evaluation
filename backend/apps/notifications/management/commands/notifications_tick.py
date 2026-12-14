import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.notifications import delivery, schedule


class Command(BaseCommand):
    help = "Make the notifications that are due (reminders, nudges, alerts) and send the emails that are waiting."

    def add_arguments(self, parser):
        parser.add_argument("--loop", type=int, default=0, metavar="SECONDS", help="Keep running, once every this many seconds (for a scheduler container).")
        parser.add_argument("--no-email", action="store_true", help="Make notifications but do not send any email.")

    def tick(self, send_email):
        now = timezone.now()
        try:
            made = schedule.run_due(now)
        except Exception as exc:  # noqa: BLE001 - keep the loop alive
            made = {}
            self.stderr.write(f"Could not make notifications: {exc}")
        sent = {}
        if send_email:
            try:
                sent = delivery.deliver_pending(now)
            except Exception as exc:  # noqa: BLE001
                self.stderr.write(f"Could not send emails: {exc}")
        self.stdout.write(f"{now:%Y-%m-%d %H:%M:%S} made {made} emails {sent}")

    def handle(self, *args, **options):
        send_email = not options["no_email"]
        if not options["loop"]:
            self.tick(send_email)
            return
        self.stdout.write(f"Running every {options['loop']} seconds. Stop with Ctrl+C.")
        try:
            while True:
                self.tick(send_email)
                time.sleep(options["loop"])
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")
