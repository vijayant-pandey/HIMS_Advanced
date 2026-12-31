"""Outpatient visits for the demo hospitals (HIMS-CLIN-001). All people are invented.

Today's visits come by themselves: the OPD queue examples check patients in through the services,
and each check-in opens a visit with its number. This adds, per branch, a short history so the
chart's Visits tab and the patient list's "Last visit" have something to show:

* three of the branch's patients seen by the cardiologist one, two and three weeks ago (finished
  visits, numbered by the hospital's encounter scheme on their day), written as they would have
  been then;
* in the first branch, medical records mark one of them entered in error ("Opened for the wrong
  patient"), through the service, so it shows struck through.

Used by the seed and, for a hospital filled before HIMS-CLIN-001 (the hosted Development hospital),
by ``add_demo_visits``, which also gives the head of cardiology the Doctor role.
"""

from datetime import datetime, time, timedelta

from apps.access_control.models import Role, RoleAssignment
from apps.access_control.services import assign_role
from apps.encounters import services as visit_services
from apps.encounters.models import Encounter
from apps.facilities.models import Department, Facility
from apps.numbering.models import NumberingScheme
from apps.numbering.services import issue_number
from apps.organizations.dates import hospital_timezone, hospital_today

from .appointments import _patients
from .opd import _doctors

COMPLAINTS = ("Blood pressure review", "Chest pain on walking", "ECG report")


def give_doctor_role(hods: dict) -> int:
    """The head of cardiology of each branch (``hod.<branch>@``) is its consultant: the Doctor role
    in that department, unless they hold it already. Returns how many were given."""
    role = Role.objects.get(code="doctor")
    given = 0
    for facility_id, user in hods.items():
        cardiology = Department.objects.filter(facility_id=facility_id, code="CARD").first()
        if (
            cardiology is None
            or RoleAssignment.objects.filter(
                user=user, role=role, department=cardiology, revoked_at__isnull=True
            ).exists()
        ):
            continue
        assign_role(
            actor=None,
            user=user,
            role=role,
            facility=cardiology.facility,
            department=cardiology,
            reason="Demo: the cardiologist sees OPD patients",
        )
        given += 1
    return given


def add_visit_history(*, records=None) -> list[str]:
    """Earlier finished visits per branch, and one entered in error; the lines to look at."""
    notes = []
    for n, facility in enumerate(Facility.objects.order_by("created_at")):
        cardiology = Department.objects.filter(
            facility=facility, code="CARD", status=Department.Status.ACTIVE
        ).first()
        doctors = _doctors(cardiology) if cardiology else []
        people = _patients(facility)[:3]
        if not doctors or not people:
            continue
        zone = hospital_timezone(facility)
        today = hospital_today(facility)
        made = []
        for k, patient in enumerate(people):
            day = today - timedelta(days=7 * (k + 1))
            arrived = datetime.combine(day, time(9, 15 * k), tzinfo=zone)
            number = issue_number(
                document_type=NumberingScheme.DocumentType.ENCOUNTER,
                facility=facility,
                reference=f"patient:{patient.pk}",
                on=day,
            ).value
            made.append(
                Encounter.objects.create(
                    organization_id=facility.organization_id,
                    patient=patient,
                    facility=facility,
                    department=cardiology,
                    attending=doctors[0],
                    number=number,
                    status=Encounter.Status.FINISHED,
                    chief_complaint=COMPLAINTS[k % len(COMPLAINTS)],
                    arrived_at=arrived,
                    started_at=arrived + timedelta(minutes=10),
                    finished_at=arrived + timedelta(minutes=25),
                )
            )
        if n == 0 and records is not None and len(made) >= 2:
            wrong = made[-1]
            visit_services.mark_entered_in_error(
                actor=records,
                encounter_id=wrong.pk,
                version=wrong.version,
                reason="Opened for the wrong patient",
            )
        notes.append(
            f"{facility.name}: {len(made)} earlier visit(s) in {cardiology.name} (Visits tab)"
            + (", one entered in error" if n == 0 and records is not None else "")
        )
    return notes
