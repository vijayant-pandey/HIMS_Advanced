"""Add the emails to patients (HIMS-OPD-004) to a demo hospital filled earlier, such as the hosted
Development hospital (Render and Neon): the demo patients' email addresses (on the reserved
``.test`` domain, never delivered) and consents (one says no), then a fresh set of appointment
examples in the next two weeks, each telling the patient (booked, moved, cancelled), the first
booked day's reminders and the To move patients told.

Same safety rules as the seed: only demo deployments, or with ``--hosted-development`` only the
hosted Development environment (synthetic data only). Needs the doctors' OPD sessions first
(``add_demo_doctor_schedules``). Refused when the demo patients were already asked about email.
One transaction: stopped half-way, nothing is kept.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.demo.appointment_emails import CONSENT_NOTE, add_email_examples
from apps.demo.appointments import front_desks
from apps.demo.seed import DemoError, check_safe
from apps.identity.accounts import active_administrators
from apps.patients.models import PatientConsent
from apps.scheduling.models import DoctorSchedule


class Command(BaseCommand):
    help = "Add appointment emails to patients (consents, confirmations, reminders) to a demo."

    def add_arguments(self, parser):
        parser.add_argument(
            "--hosted-development",
            action="store_true",
            help="The hosted Development hospital (synthetic data only), not a PC demo one",
        )

    def handle(self, *args, **opts):
        try:
            check_safe(hosted_development=opts["hosted_development"])
        except DemoError as exc:
            raise CommandError(str(exc)) from exc
        if not DoctorSchedule.objects.exists():
            raise CommandError("No doctors' OPD sessions yet: run add_demo_doctor_schedules first.")
        if PatientConsent.objects.filter(
            kind=PatientConsent.Kind.EMAIL, note=CONSENT_NOTE
        ).exists():
            raise CommandError("The demo patients were already asked about email: nothing added.")
        admin = active_administrators().order_by("date_joined").first()
        if admin is None:
            raise CommandError("Provision the hospital and fill the demo first.")
        with transaction.atomic():
            notes = add_email_examples(actor=admin, desks=front_desks())
        self.stdout.write(self.style.SUCCESS("Added the appointment emails to patients:"))
        for note in notes:
            self.stdout.write(f"  {note}")
        self.stdout.write(
            "See them on Appointments (the Email column) and under Messages; the front desk "
            "(frontdesk.<branch>@) emails the To move patients."
        )
