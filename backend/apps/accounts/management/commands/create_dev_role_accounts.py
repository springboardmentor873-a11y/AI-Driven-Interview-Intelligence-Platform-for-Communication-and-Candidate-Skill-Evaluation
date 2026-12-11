import getpass
import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

User = get_user_model()


class Command(BaseCommand):
    help = (
        "Development-only command to create one test RECRUITER and one test ADMIN "
        "account without modifying any existing users."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--recruiter-username",
            default="dev_recruiter",
            help="Username for the development RECRUITER account (default: dev_recruiter).",
        )
        parser.add_argument(
            "--recruiter-email",
            default="dev_recruiter@smarthire.local",
            help="Email for the development RECRUITER account.",
        )
        parser.add_argument(
            "--admin-username",
            default="dev_admin",
            help="Username for the development ADMIN account (default: dev_admin).",
        )
        parser.add_argument(
            "--admin-email",
            default="dev_admin@smarthire.local",
            help="Email for the development ADMIN account.",
        )

    def _resolve_password(self, env_var: str, label: str, user: User) -> str:
        password = os.environ.get(env_var, "").strip()
        if not password:
            password = getpass.getpass(f"Enter password for {label}: ")
            confirm = getpass.getpass(f"Confirm password for {label}: ")
            if password != confirm:
                raise CommandError(f"Passwords for {label} did not match.")
        if not password:
            raise CommandError(f"A non-empty password is required for {label}.")
        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            raise CommandError(f"Invalid password for {label}: {'; '.join(exc.messages)}") from exc
        return password

    def _ensure_role_account(
        self,
        *,
        username: str,
        email: str,
        role: str,
        first_name: str,
        last_name: str,
        env_var: str,
    ) -> None:
        existing = User.objects.filter(Q(username=username) | Q(email__iexact=email)).first()
        if existing is not None:
            self.stdout.write(
                self.style.WARNING(
                    f"Skipping {role} '{username}' ({email}): existing user '{existing.username}' "
                    f"(role={existing.role}) left untouched."
                )
            )
            return

        candidate_user = User(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            role=role,
        )
        password = self._resolve_password(env_var, f"{role} ({username})", candidate_user)
        User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
        )
        self.stdout.write(
            self.style.SUCCESS(f"Created development {role} account '{username}' ({email}).")
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "create_dev_role_accounts can only be executed when settings.DEBUG is True."
            )

        self._ensure_role_account(
            username=options["recruiter_username"].strip(),
            email=options["recruiter_email"].strip().lower(),
            role=User.Role.RECRUITER,
            first_name="Dev",
            last_name="Recruiter",
            env_var="DEV_RECRUITER_PASSWORD",
        )
        self._ensure_role_account(
            username=options["admin_username"].strip(),
            email=options["admin_email"].strip().lower(),
            role=User.Role.ADMIN,
            first_name="Dev",
            last_name="Admin",
            env_var="DEV_ADMIN_PASSWORD",
        )
