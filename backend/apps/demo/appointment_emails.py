"""Emails to patients about their appointments, for the demo hospitals (HIMS-OPD-004). All people
are invented; every address is on the reserved ``.test`` domain, so nothing can be delivered.

Per branch, through the services (so every rule is checked and every change audited):

* the patients the appointment examples book get an email address and agree to email at the
  front desk, except the first one, who says no: the Appointments page shows "not sent (The patient
  said no to email.)" for them;
* the appointment examples are then booked, moved and cancelled, each telling the patient;
* the reminders of the branch's first day with booked patients are sent at once, as the job
  sends them the day before from 10:00 (so they can be seen without waiting a day);
* each patient on the To move list is told that the doctor cannot see them then.

Used by the seed and, for a hospital filled before HIMS-OPD-004 (the hosted Development
hospital), by ``add_demo_appointment_emails``, which books a fresh set of appointment examples.
"""

import re

from django.utils import timezone

from apps.facilities.models import Department, Facility
from apps.notifications.services import retry_due
from apps.patients.models import PatientConsent, PatientContact
from apps.patients.services import add_contact, record_consent
from apps.scheduling.models import Appointment
from apps.scheduling.patient_emails import remind_day, tell_to_move
from apps.scheduling.selectors import to_rebook
from common.exceptions import DomainError

from .appointments import _patients, add_appointment_examples

DOMAIN = "patients.demo.test"  # reserved for testing (RFC 2606): never delivered
SAYS_NO = 0  # the first patient of each branch (booked, kept) does not want emails
TOLD_PER_DEPARTMENT = 3
CONSENT_NOTE = "Demo: asked at the front desk"


def _address(patient) -> str:
    def part(text: str) -> str:
        return re.sub(r"[^a-z]", "", (text or "").lower()) or "patient"

    number = re.sub(r"\D", "", patient.mrn)[-6:]
    return f"{part(patient.given_name)}.{part(patient.family_name)}.{number}@{DOMAIN}"


def give_email_consents(*, desk, facility) -> int:
    """The branch's demo patients' email address and consent (the first one says no). Patients
    who already have an email decision are left as they are. Returns how many were recorded."""
    done = 0
    for n, patient in enumerate(_patients(facility)):
        if PatientConsent.objects.filter(patient=patient, kind=PatientConsent.Kind.EMAIL).exists():
            continue
        if not PatientContact.objects.filter(
            patient=patient, kind=PatientContact.Kind.EMAIL, is_active=True
        ).exists():
            add_contact(
                actor=desk,
                patient_id=patient.pk,
                kind=PatientContact.Kind.EMAIL,
                email=_address(patient),
            )
        record_consent(
            actor=desk,
            patient_id=patient.pk,
            kind=PatientConsent.Kind.EMAIL,
            status=PatientConsent.Status.REFUSED if n == SAYS_NO else PatientConsent.Status.GIVEN,
            method=PatientConsent.Method.VERBAL,
            note=CONSENT_NOTE,
        )
        done += 1
    return done


def _tell_to_move(desk, facility) -> int:
    told = 0
    for department in Department.objects.filter(
        facility=facility, status=Department.Status.ACTIVE
    ).select_related("facility"):
        for row in to_rebook(department, details=False)[:TOLD_PER_DEPARTMENT]:
            appointment = row["appointment"]
            try:
                tell_to_move(actor=desk, appointment_id=appointment.pk, version=appointment.version)
            except DomainError:
                continue  # told already
            told += 1
    return told


def add_email_examples(*, actor, desks: dict | None = None, book: bool = True) -> list[str]:
    """Consents, then (``book``) the appointment examples, the first day's reminders and the To
    move emails in every branch; returns lines saying what to look at."""
    desks = desks or {}
    consents = {
        facility.pk: give_email_consents(desk=desks.get(facility.pk) or actor, facility=facility)
        for facility in Facility.objects.order_by("created_at")
    }
    notes = add_appointment_examples(actor=actor, desks=desks) if book else []
    for facility in Facility.objects.order_by("created_at"):
        desk = desks.get(facility.pk) or actor
        first_day = (
            Appointment.objects.filter(
                facility=facility,
                status=Appointment.Status.BOOKED,
                starts_at__gt=timezone.now(),
            )
            .order_by("starts_at")
            .values_list("local_date", flat=True)
            .first()
        )
        reminded = remind_day(facility, first_day) if first_day else 0
        told = _tell_to_move(desk, facility)
        parts = [f"{consents[facility.pk]} asked about email (one said no)"]
        if reminded:
            parts.append(f"{reminded} reminder(s) for {first_day:%a %d %b}")
        if told:
            parts.append(f"{told} told their doctor cannot come (To move)")
        notes.append(f"{facility.name}: emails to patients: {', '.join(parts)}")
    # The reminders wait for the "send waiting and failed messages" job; send them now.
    retry_due()
    return notes
