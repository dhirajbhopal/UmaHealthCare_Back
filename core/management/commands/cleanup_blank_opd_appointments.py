
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from core.models import OPDAppointment


class Command(BaseCommand):
    help = "Delete OPD appointments without patient_id created before today."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only show records that would be deleted."
        )

    def handle(self, *args, **options):
        today = timezone.localdate()

        # Only appointments created before today's date
        # and having blank or NULL patient_id
        queryset = OPDAppointment.objects.filter(
            Q(patient_id__isnull=True) | Q(patient_id=""),
            created_at__date__lt=today
        )

        total = queryset.count()

        if options["dry_run"]:
            self.stdout.write(
                self.style.WARNING(
                    f"DRY RUN: {total} blank-patient-ID appointments "
                    f"would be deleted."
                )
            )
            return

        if total == 0:
            self.stdout.write(
                self.style.SUCCESS("No expired blank-ID appointments found.")
            )
            return

        with transaction.atomic():
            deleted_count, details = queryset.delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully deleted {deleted_count} records. "
                f"Details: {details}"
            )
        )
