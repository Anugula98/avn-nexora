"""For someone who lost their phone: the next login sets up two-step login again."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from accounts import services
from accounts.models import User


class Command(BaseCommand):
    help = "Reset two-step login for one account. Check who is asking before you run it."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("email")

    def handle(self, *args: Any, **options: Any) -> None:
        user = User.objects.filter(email=options["email"].strip().lower()).first()
        if user is None:
            raise CommandError("No account has that email address.")
        services.reset_mfa(user=user)
        self.stdout.write(self.style.SUCCESS("Two-step login was reset for this account."))
