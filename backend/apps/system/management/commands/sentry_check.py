from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Send one test message to Sentry, to check that SENTRY_DSN works. Does nothing if Sentry is not set up."

    def handle(self, *args, **options):
        import sentry_sdk

        client = sentry_sdk.get_client()
        if not client.is_active() or not client.dsn:
            raise CommandError("Sentry is not switched on. Set SENTRY_DSN (and use the production settings), then run this again.")
        event_id = sentry_sdk.capture_message("SmartHire Sentry check: if you can read this in Sentry, error reporting works.", level="info")
        delivered = sentry_sdk.flush(timeout=10) is not False
        self.stdout.write(self.style.SUCCESS(f"Sent test event {event_id}. Look for it in your Sentry project.") if delivered else self.style.WARNING("Queued, but it could not be confirmed delivered."))
