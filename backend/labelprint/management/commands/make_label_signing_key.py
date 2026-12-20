from django.core.management.base import BaseCommand

from labelprint.security import new_signing_seed


class Command(BaseCommand):
    help = "Print a new LABEL_JOB_SIGNING_KEY. Store it as a secret; never commit it."

    def handle(self, *args: object, **options: object) -> None:
        self.stdout.write(new_signing_seed())
        self.stderr.write(
            "Set this as the LABEL_JOB_SIGNING_KEY secret on the server. Changing it later means "
            "every agent must be given the new public key (GET /api/v1/labelprint/signing-key/)."
        )
