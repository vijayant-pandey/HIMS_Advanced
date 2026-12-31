"""The outpatient visit's life (HIMS-CLIN-001; P0 part 03 "Encounter (outpatient)"). Every rule
lives here, used by the OPD queue, the visits API, the admin console and the demo. See
docs/architecture/data-architecture/encounters.md.

* **Arrive:** a booked patient checked in, or a walk-in, gets a visit with its number, in the same
  transaction as the check-in (``arrive``): the numbering service hands numbers out in order and a
  rolled-back check-in leaves no gap.
* **Start and finish:** the doctor starts the visit of a waiting patient and finishes it
  (``encounters.manage``); the front desk's **Call next** and **Seen** on the OPD queue do the same
  (``started`` and ``finished`` keep the visit in step with the queue). A doctor sees one patient
  at a time: starting another while one is with them is refused.
* **Cancel:** a patient who leaves before being seen cancels the visit.
* **Reopen:** a finished visit, the same day, with a reason (P0 part 03).
* **Entered in error:** medical records (``patients.records_correct``), with a reason; nothing is
  deleted.

Lock order, as the OPD queue: the doctor's staff row, then the appointment, then the visit.
Appointments checked in before this release have no visit; the queue keeps working for them.
"""

from django.db import transaction
from django.utils import timezone

from apps.audit.services import AuditAction, record_audit_event
from apps.numbering.models import NumberingScheme
from apps.numbering.services import issue_number
from apps.organizations.dates import hospital_date, hospital_today
from apps.scheduling.models import Appointment
from common.concurrency import bump_version
from common.exceptions import ConflictError

from .models import Encounter

Status = Encounter.Status
REASON_MAX = 255
LEFT_UNSEEN = "The patient left before being seen"


def _refuse(message: str, code: str):
    raise ConflictError(message, code=code)


def _audit(action, encounter, *, actor, request=None, reason="", before="", metadata=None):
    record_audit_event(
        action=action,
        resource_type="encounter",
        resource_id=encounter.pk,
        facility_id=encounter.facility_id,
        actor=actor,
        request=request,
        reason=reason,
        changes={"before": {"status": before or None}, "after": {"status": encounter.status}},
        metadata={"number": encounter.number, **(metadata or {})},
    )


def _save(encounter: Encounter) -> None:
    bump_version(encounter)
    encounter.save()


def _reason(text: str) -> str:
    reason = " ".join((text or "").split())[:REASON_MAX]
    if not reason:
        _refuse("Give the reason.", "REASON_REQUIRED")
    return reason


# --- With the OPD queue (called inside its transactions) ----------------------------------------


def arrive(appointment: Appointment, *, actor, request=None) -> Encounter:
    """The visit of a patient just checked in (booked or walk-in), with its visit number."""
    number = issue_number(
        document_type=NumberingScheme.DocumentType.ENCOUNTER,
        facility=appointment.facility,
        actor=actor,
        reference=f"appointment:{appointment.pk}",
    ).value
    encounter = Encounter.objects.create(
        organization_id=appointment.organization_id,
        patient_id=appointment.patient_id,
        facility_id=appointment.facility_id,
        department_id=appointment.department_id,
        attending_id=appointment.staff_id,
        appointment=appointment,
        number=number,
        chief_complaint=appointment.reason[:300],
        arrived_at=appointment.checked_in_at or timezone.now(),
        created_by=actor,
    )
    _audit(
        AuditAction.ENCOUNTER_ARRIVED,
        encounter,
        actor=actor,
        request=request,
        metadata={"appointment": str(appointment.pk), "source": appointment.source},
    )
    return encounter


def _of(appointment: Appointment) -> Encounter | None:
    return Encounter.objects.select_for_update().filter(appointment=appointment).first()


def started(appointment: Appointment, *, actor, request=None) -> None:
    """The patient was called in to the doctor (Call next): the visit starts."""
    encounter = _of(appointment)
    if encounter is None or encounter.status != Status.ARRIVED:
        return  # checked in before visits existed
    encounter.status = Status.IN_PROGRESS
    encounter.started_at = appointment.called_at or timezone.now()
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_STARTED,
        encounter,
        actor=actor,
        request=request,
        before=Status.ARRIVED,
        metadata={"via": "queue"},
    )


def finished(appointment: Appointment, *, actor, request=None) -> None:
    """The doctor is done (Seen, or the next patient called in): the visit is finished."""
    encounter = _of(appointment)
    if encounter is None or encounter.status != Status.IN_PROGRESS:
        return
    encounter.status = Status.FINISHED
    encounter.finished_at = appointment.seen_at or timezone.now()
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_FINISHED,
        encounter,
        actor=actor,
        request=request,
        before=Status.IN_PROGRESS,
        metadata={"via": "queue"},
    )


def cancelled(appointment: Appointment, *, actor, request=None) -> None:
    """The patient left before being seen: the waiting visit is cancelled."""
    encounter = _of(appointment)
    if encounter is None or encounter.status != Status.ARRIVED:
        return
    encounter.status = Status.CANCELLED
    encounter.cancelled_at = timezone.now()
    encounter.cancel_reason = LEFT_UNSEEN
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_CANCELLED,
        encounter,
        actor=actor,
        request=request,
        before=Status.ARRIVED,
        reason=LEFT_UNSEEN,
    )


# --- The doctor -----------------------------------------------------------------------------------


def _locked(encounter_id, version: int, request):
    """The doctor's staff row, the appointment and the visit, locked in the queue's order, with
    the version the person saw."""
    from apps.scheduling.services import _lock_doctor, _require_opd

    found = Encounter.objects.select_related("appointment", "facility").get(pk=encounter_id)
    _require_opd(found.facility_id, request)
    staff = _lock_doctor(found.attending)
    appointment = None
    if found.appointment_id:
        appointment = Appointment.objects.select_for_update().get(pk=found.appointment_id)
    encounter = Encounter.objects.select_for_update().select_related("facility").get(pk=found.pk)
    if encounter.version != version:
        raise ConflictError(
            "This visit changed since you loaded it. Reload and try again.", code="STALE_VERSION"
        )
    return staff, appointment, encounter


def _today(encounter: Encounter):
    return hospital_today(encounter.facility)


def _day(encounter: Encounter):
    """The visit's day on the facility's clock."""
    return hospital_date(encounter.arrived_at, encounter.facility)


def _busy(staff, day, *, but=None) -> Appointment | None:
    return (
        Appointment.objects.filter(
            staff=staff, local_date=day, status=Appointment.Status.IN_CONSULTATION
        )
        .exclude(pk=getattr(but, "pk", None))
        .first()
    )


def _appointment_step(appointment, status, action, before, *, actor, request, **fields) -> None:
    from apps.scheduling.opd_queue import _move
    from apps.scheduling.opd_queue import _save as save_appointment

    appointment.status = status
    for field, value in fields.items():
        setattr(appointment, field, value)
    save_appointment(appointment)
    _move(
        action,
        appointment,
        before,
        actor=actor,
        request=request,
        metadata={"token": appointment.token_number, "via": "visit"},
    )


@transaction.atomic
def start(*, actor, encounter_id, version: int, request=None) -> Encounter:
    """The doctor starts the visit of a waiting patient (they are now with the doctor)."""
    staff, appointment, encounter = _locked(encounter_id, version, request)
    if encounter.status != Status.ARRIVED:
        _refuse("Only a waiting patient's visit can be started.", "NOT_WAITING")
    if _day(encounter) != _today(encounter):
        _refuse("Visits are started on their day.", "NOT_TODAY")
    busy = _busy(staff, _today(encounter), but=appointment)
    if busy is not None:
        _refuse(
            f"Token {busy.token_number} is still with the doctor: finish that visit first.",
            "DOCTOR_BUSY",
        )
    now = timezone.now()
    if appointment is not None:
        _appointment_step(
            appointment,
            Appointment.Status.IN_CONSULTATION,
            AuditAction.APPOINTMENT_CALLED,
            Appointment.Status.CHECKED_IN,
            actor=actor,
            request=request,
            called_at=now,
        )
    encounter.status = Status.IN_PROGRESS
    encounter.started_at = now
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_STARTED,
        encounter,
        actor=actor,
        request=request,
        before=Status.ARRIVED,
    )
    return encounter


@transaction.atomic
def finish(*, actor, encounter_id, version: int, request=None) -> Encounter:
    """The doctor finishes the visit. Until consultation notes exist (HIMS-CLIN-005) no signed
    note is asked for (D17)."""
    _staff, appointment, encounter = _locked(encounter_id, version, request)
    if encounter.status != Status.IN_PROGRESS:
        _refuse("Only a visit with the doctor can be finished.", "NOT_IN_PROGRESS")
    now = timezone.now()
    if appointment is not None and appointment.status == Appointment.Status.IN_CONSULTATION:
        _appointment_step(
            appointment,
            Appointment.Status.COMPLETED,
            AuditAction.APPOINTMENT_SEEN,
            Appointment.Status.IN_CONSULTATION,
            actor=actor,
            request=request,
            seen_at=now,
        )
    encounter.status = Status.FINISHED
    encounter.finished_at = now
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_FINISHED,
        encounter,
        actor=actor,
        request=request,
        before=Status.IN_PROGRESS,
    )
    return encounter


@transaction.atomic
def reopen(*, actor, encounter_id, version: int, reason: str, request=None) -> Encounter:
    """A finished visit opened again by the doctor, the same day, with a reason (P0 part 03)."""
    reason = _reason(reason)
    staff, appointment, encounter = _locked(encounter_id, version, request)
    if encounter.status != Status.FINISHED:
        _refuse("Only a finished visit can be reopened.", "NOT_FINISHED")
    if _day(encounter) != _today(encounter):
        _refuse("A visit is reopened only on its day.", "NOT_TODAY")
    busy = _busy(staff, _today(encounter), but=appointment)
    if busy is not None:
        _refuse(
            f"Token {busy.token_number} is with the doctor: finish that visit first.",
            "DOCTOR_BUSY",
        )
    if appointment is not None and appointment.status == Appointment.Status.COMPLETED:
        _appointment_step(
            appointment,
            Appointment.Status.IN_CONSULTATION,
            AuditAction.APPOINTMENT_CALLED,
            Appointment.Status.COMPLETED,
            actor=actor,
            request=request,
            seen_at=None,
        )
    encounter.status = Status.IN_PROGRESS
    encounter.finished_at = None
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_REOPENED,
        encounter,
        actor=actor,
        request=request,
        before=Status.FINISHED,
        reason=reason,
    )
    return encounter


# --- Medical records ------------------------------------------------------------------------------


@transaction.atomic
def mark_entered_in_error(*, actor, encounter_id, version: int, reason: str, request=None):
    """A visit made for the wrong patient, or by mistake: marked entered in error with the reason.
    It stays on record (struck through on the chart); its appointment is left as it was."""
    from common.concurrency import lock_for_update

    reason = _reason(reason)
    encounter = lock_for_update(Encounter, pk=encounter_id, expected_version=version)
    if encounter.status == Status.ENTERED_IN_ERROR:
        _refuse("This visit is already marked entered in error.", "ALREADY_IN_ERROR")
    before = encounter.status
    encounter.status = Status.ENTERED_IN_ERROR
    encounter.error_reason = reason
    encounter.error_at = timezone.now()
    encounter.error_by = actor
    _save(encounter)
    _audit(
        AuditAction.ENCOUNTER_ENTERED_IN_ERROR,
        encounter,
        actor=actor,
        request=request,
        before=before,
        reason=reason,
    )
    return encounter
