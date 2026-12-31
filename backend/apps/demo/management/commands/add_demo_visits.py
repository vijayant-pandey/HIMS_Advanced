"""Add outpatient visits (HIMS-CLIN-001) to a demo hospital filled earlier, such as the hosted
Development hospital (Render and Neon): the head of cardiology gets the Doctor role, each branch
gets three earlier visits (one entered in error in the first branch), and, when today has no OPD
queue yet, today's queue, whose check-ins open visits with their numbers.

Same safety rules as the seed: only demo deployments, or with ``--hosted-development`` only the
hosted Development environment (synthetic data only). Needs the doctors' OPD sessions and the demo
patients first. Refused when the hospital already has earlier visits. One transaction: stopped
half-way, nothing is kept.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.access_control.models import RoleAssignment
from apps.demo.appointments import front_desks
from apps.demo.opd_queue import add_queue_examples
from apps.demo.seed import DemoError, check_safe
from apps.demo.visits import add_visit_history, give_doctor_role
from apps.encounters.models import Encounter
from apps.identity.accounts import active_administrators
from apps.organizations.dates import hospital_today
from apps.scheduling.models import Appointment, DoctorSchedule


def _heads_of_cardiology() -> dict:
    found = {}
    for assignment in RoleAssignment.objects.filter(
        role__code="department-head", department__code="CARD", revoked_at__isnull=True
    ).select_related("user"):
        found.setdefault(assignment.facility_id, assignment.user)
    return found


def _records_officer():
    assignment = (
        RoleAssignment.objects.filter(role__code="medical-records-officer", revoked_at__isnull=True)
        .select_related("user")
        .first()
    )
    return assignment.user if assignment else None


class Command(BaseCommand):
    help = "Add outpatient visits (earlier visits, today's queue, the Doctor role) to a demo."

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
        if Encounter.objects.filter(appointment__isnull=True).exists():
            raise CommandError("This hospital already has earlier visits: nothing added.")
        admin = active_administrators().order_by("date_joined").first()
        if admin is None:
            raise CommandError("Provision the hospital and fill the demo first.")
        with transaction.atomic():
            given = give_doctor_role(_heads_of_cardiology())
            notes = add_visit_history(records=_records_officer())
            if not Appointment.objects.filter(
                local_date=hospital_today(), token_number__isnull=False
            ).exists():
                notes += add_queue_examples(actor=admin, desks=front_desks())
        self.stdout.write(self.style.SUCCESS("Added the outpatient visits:"))
        self.stdout.write(f"  Doctor role given to {given} head(s) of cardiology")
        for note in notes:
            self.stdout.write(f"  {note}")
        self.stdout.write(
            "See them on a patient's chart (Visits tab) and on the OPD queue (the Visit column); "
            "the head of cardiology (hod.<branch>@) starts and finishes visits."
        )
