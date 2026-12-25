"""Emails to patients about their OPD appointments (spec 4.6, 4.23; HIMS-OPD-004; P0 part 01
section 4 "Reminders", part 03 "Appointment", part 06 "Privacy"). Every rule lives here, used by
the booking services, the API, the admin console and the reminder job. See
docs/workflows/appointment-emails.md.

Who is emailed: only a patient whose latest email consent is "given" (D9) and who has an active
email address, and only when the facility's feature "Appointment emails to patients" is on. A
walk-in is never emailed (they are standing at the desk). When an email cannot go, it is still
recorded in the message log as not sent, with why, so the front desk can see it and phone instead.

What is sent: the day, time, doctor and branch, never the reason for the visit, the department or
a diagnosis; the subject names only the hospital. Each email goes through the outbox
(``queue_message``): recorded with the change, sent once it commits, retried if it fails.

* booked, moved (to the new time) and cancelled (not when moved, nor "left before being seen");
* the reminder the day before, from ``REMINDER_FROM`` on the facility's clock, by a job every 15
  minutes: once per appointment (``reminded_at``, set under a row lock), not when it was booked
  that same day (the confirmation was just sent) and not when the doctor can no longer see the
  patient at that time (the patient is on the To move list instead);
* "needs a new time", when the front desk tells a patient on the To move list.
"""

from collections import defaultdict
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from apps.audit.services import AuditAction
from apps.facilities.models import Facility
from apps.features.catalog import F
from apps.features.services import is_enabled
from apps.notifications.models import Notification
from apps.notifications.services import queue_message, shown_recipients
from apps.organizations.dates import hospital_time
from apps.patients.models import PatientConsent, PatientContact
from common.concurrency import lock_for_update

from . import availability
from .booking import _audit, _refuse
from .models import Appointment
from .selectors import _why_off
from .services import _name, _require_opd

BOOKED = "scheduling.appointment_booked"
MOVED = "scheduling.appointment_moved"
CANCELLED = "scheduling.appointment_cancelled"
REMINDER = "scheduling.appointment_reminder"
TO_MOVE = "scheduling.appointment_to_move"
# Short names for the Appointments page and the console.
LABELS = {
    BOOKED: "Confirmation",
    MOVED: "New time",
    CANCELLED: "Cancellation",
    REMINDER: "Reminder",
    TO_MOVE: "Needs a new time",
}
RELATED = "appointment"
REMINDER_FROM = time(10, 0)  # on the facility's clock: not at midnight
REMINDER_BATCH = 200
SWITCHED_OFF = "Appointment emails are switched off for this facility (Features page)."
_NO_CONSENT = {
    None: "The patient has not been asked about email (record it under Consents).",
    PatientConsent.Status.REFUSED: "The patient said no to email.",
    PatientConsent.Status.WITHDRAWN: "The patient withdrew their consent to email.",
}
_NO_ADDRESS = "No email address is recorded for the patient."
# A message that went, or is still trying: telling the patient again is refused.
_GOING = (Notification.Status.PENDING, Notification.Status.SENT, Notification.Status.FAILED)


def addresses(patient_ids) -> dict:
    """Per patient: (email, "") when they may be emailed, else ("", why not). Two queries."""
    ids = set(patient_ids)
    consent = {}
    for row in (
        PatientConsent.objects.filter(patient_id__in=ids, kind=PatientConsent.Kind.EMAIL)
        .order_by("patient_id", "-created_at")
        .values("patient_id", "status")
    ):
        consent.setdefault(row["patient_id"], row["status"])
    email = {}
    for row in (
        PatientContact.objects.filter(
            patient_id__in=ids, kind=PatientContact.Kind.EMAIL, is_active=True
        )
        .order_by("-is_primary", "created_at")
        .values("patient_id", "email")
    ):
        email.setdefault(row["patient_id"], row["email"])
    found = {}
    for patient_id in ids:
        status = consent.get(patient_id)
        if status != PatientConsent.Status.GIVEN:
            found[patient_id] = ("", _NO_CONSENT.get(status, _NO_CONSENT[None]))
        elif not email.get(patient_id):
            found[patient_id] = ("", _NO_ADDRESS)
        else:
            found[patient_id] = (email[patient_id], "")
    return found


def _when(moment: datetime, facility) -> str:
    local = hospital_time(moment, facility)
    return f"{local:%a %d %b %Y}, {local:%H:%M} {local:%Z}"


def _values(appointment: Appointment, old: Appointment | None = None) -> dict:
    facility = appointment.facility
    patient = appointment.patient
    place = ", ".join(p for p in (facility.name, facility.address_line1, facility.city) if p)
    call = f"call {facility.phone}" if facility.phone else f"contact {facility.name}"
    values = {
        "name": patient.given_name or patient.full_name,
        "when": _when(appointment.starts_at, facility),
        "doctor": _name(appointment.staff),
        "place": place,
        "call": call,
    }
    if old is not None:
        values["old_when"] = _when(old.starts_at, old.facility)
    return values


def tell(
    appointment: Appointment,
    key: str,
    *,
    actor=None,
    old: Appointment | None = None,
    address: tuple[str, str] | None = None,
    send_now: bool = True,
) -> Notification | None:
    """Email the patient about this appointment, or record why it cannot go. Call inside the
    change's transaction: nothing goes if it is rolled back. None for a walk-in."""
    if appointment.source == Appointment.Source.WALK_IN:
        return None
    email, why_not = address or addresses([appointment.patient_id])[appointment.patient_id]
    if not is_enabled(F.PATIENT_EMAILS, facility_id=appointment.facility_id):
        email, why_not = "", SWITCHED_OFF
    return queue_message(
        key,
        to=[email] if email else [],
        values=_values(appointment, old),
        related=(RELATED, appointment.pk),
        requested_by=actor,
        not_sent=why_not,
        send_now=send_now,
    )


def email_out(notification: Notification) -> dict:
    """One email as the Appointments page and the console show it."""
    return {
        "message": notification.template,
        "label": LABELS.get(notification.template, notification.template),
        "status": notification.status,
        "status_label": notification.get_status_display(),
        "to": ", ".join(shown_recipients(notification)),
        "not_sent": notification.skip_reason,
        "at": notification.sent_at or notification.created_at,
    }


def emails_for(appointment_ids) -> dict:
    """The emails about these appointments, oldest first, per appointment id (one query)."""
    ids = {str(pk): pk for pk in appointment_ids}
    found = defaultdict(list)
    # Always one query, even for an empty day, so a screen's query count never depends on its rows.
    for notification in Notification.objects.filter(
        related_type=RELATED, related_id__in=list(ids) or [""], template__in=list(LABELS)
    ).order_by("created_at"):
        found[ids[notification.related_id]].append(email_out(notification))
    return found


def _cannot_come(appointments, day) -> set:
    """The appointments whose doctor can no longer see the patient at that time (the To move
    list's rule), worked out per department."""
    by_department = defaultdict(list)
    for appointment in appointments:
        by_department[appointment.department].append(appointment)
    found = set()
    for department, group in by_department.items():
        plan = availability.plan_for(
            staff_ids={a.staff_id for a in group},
            first=day,
            last=day,
            department=department,
            details=False,
        )
        for appointment in group:
            if _why_off(appointment, plan.on(appointment.staff_id, day)):
                found.add(appointment.pk)
    return found


def remind_day(facility, day, *, now=None, booked_before=None) -> int:
    """Queue the reminders for one facility's booked appointments on ``day`` not reminded yet
    (those booked before ``booked_before``). Each is dealt with once, under a row lock; the
    retry job sends them. Returns how many were dealt with."""
    now = now or timezone.now()
    done = 0
    doctor_away = set()  # left for the To move list; not read again in this run
    while True:
        with transaction.atomic():
            rows = Appointment.objects.select_for_update(skip_locked=True, of=("self",)).filter(
                facility=facility,
                local_date=day,
                status=Appointment.Status.BOOKED,
                reminded_at__isnull=True,
                starts_at__gt=now,
            )
            if booked_before is not None:
                rows = rows.filter(created_at__lt=booked_before)
            batch = list(
                rows.exclude(pk__in=doctor_away)
                .select_related("patient", "staff", "facility", "department")
                .order_by("starts_at")[:REMINDER_BATCH]
            )
            if not batch:
                return done
            away = _cannot_come(batch, day)
            doctor_away |= away
            found = addresses({a.patient_id for a in batch})
            reminded = []
            for appointment in batch:
                if appointment.pk in away:
                    continue
                tell(appointment, REMINDER, address=found[appointment.patient_id], send_now=False)
                reminded.append(appointment.pk)
            Appointment.objects.filter(pk__in=reminded).update(reminded_at=now)
            done += len(reminded)
        if len(batch) < REMINDER_BATCH:
            return done


def send_reminders(now=None) -> int:
    """The job (every 15 minutes): from ``REMINDER_FROM`` on each facility's clock, tomorrow's
    booked patients are reminded. Safe to run again: each appointment once."""
    now = now or timezone.now()
    done = 0
    for facility in Facility.objects.filter(status=Facility.Status.ACTIVE).order_by("created_at"):
        if not (
            is_enabled(F.OUTPATIENT, facility_id=facility.pk)
            and is_enabled(F.PATIENT_EMAILS, facility_id=facility.pk)
        ):
            continue
        local = hospital_time(now, facility)
        if local.time() < REMINDER_FROM:
            continue
        start_of_today = datetime.combine(local.date(), time.min, tzinfo=local.tzinfo)
        done += remind_day(
            facility, local.date() + timedelta(days=1), now=now, booked_before=start_of_today
        )
    return done


@transaction.atomic
def tell_to_move(*, actor, appointment_id, version: int, request=None) -> Notification:
    """The front desk tells a patient on the To move list that the doctor cannot see them at the
    booked time: "the hospital will contact you to choose a new time". Once (again only if the
    last one could not be sent or gave up)."""
    appointment = lock_for_update(Appointment, pk=appointment_id, expected_version=version)
    _require_opd(appointment.facility_id, request)
    if appointment.status != Appointment.Status.BOOKED or appointment.starts_at <= timezone.now():
        _refuse("Only a booked appointment still to come is on the To move list.", "NOT_BOOKED")
    if appointment.pk not in _cannot_come([appointment], appointment.local_date):
        _refuse(
            "The doctor can see this patient at the booked time: there is nothing to tell.",
            "NOT_TO_MOVE",
        )
    earlier = Notification.objects.filter(
        related_type=RELATED, related_id=str(appointment.pk), template=TO_MOVE, status__in=_GOING
    ).first()
    if earlier is not None:
        _refuse(
            f"The patient was already emailed about this ({earlier.get_status_display()}).",
            "ALREADY_TOLD",
        )
    notification = tell(appointment, TO_MOVE, actor=actor)
    _audit(
        AuditAction.APPOINTMENT_PATIENT_TOLD,
        appointment,
        actor=actor,
        request=request,
        metadata={"message": TO_MOVE, "outcome": notification.status},
    )
    return notification
