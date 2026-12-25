"""Emails to patients about their OPD appointments (HIMS-OPD-004; spec 4.6, 4.23; P0 part 01
section 4 "Reminders", part 06 "Privacy"). All people and addresses are invented.

Only patients who agreed to email are emailed; the others get a "not sent" row with why. An email
names the day, time, doctor and branch, never the reason for the visit or the department, and its
subject only the hospital. Each goes through the outbox: recorded with the change, sent once it
commits, never when the change is refused.
"""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core import mail

from apps.audit.models import AuditEvent
from apps.audit.services import AuditAction
from apps.features.models import FeatureFlag
from apps.notifications.models import Notification
from apps.notifications.services import retry_due
from apps.organizations.dates import hospital_today
from apps.patients.models import PatientConsent
from apps.patients.services import record_consent, register_patient
from apps.scheduling import booking, opd_queue, patient_emails, services
from apps.scheduling.models import Appointment
from common.exceptions import ConflictError

from .conftest import API
from .test_appointments import at, day_view

REASON = "Chest pain on walking"  # never in an email


def _today(department):
    return hospital_today(department.facility)


def clock(department, days, hour, minute=0):
    """The clock at this time, ``days`` from today, on the facility's clock."""
    moment = at(department, _today(department) + timedelta(days=days), hour, minute)
    return patch("django.utils.timezone.now", return_value=moment)


@pytest.fixture
def emailed(desk, facility_a):
    """A patient who agreed to email, with an address."""

    def factory(given="Asha", family="Kumar", *, consent=True, email="asha.kumar@synthetic.test"):
        return register_patient(
            actor=desk,
            facility=facility_a,
            data={
                "given_name": given,
                "family_name": family,
                "sex": "female",
                "age_years": 40,
                "has_no_phone": True,
            },
            email=email,
            privacy_notice="given",
            email_consent=consent,
        )

    return factory


def _book(person, staff, department, *, days=1, hour=9, **extra):
    return booking.book(
        actor=None,
        patient=person,
        staff=staff,
        department=department,
        starts_at=at(department, _today(department) + timedelta(days=days), hour),
        reason=REASON,
        **extra,
    )


def _emails(appointment):
    """The emails about the appointment, oldest first."""
    return list(
        Notification.objects.filter(
            related_type="appointment", related_id=str(appointment.pk)
        ).order_by("created_at")
    )


def _booked_yesterday(department, *appointments):
    """``created_at`` takes the real clock (its default is the function itself), so the day it
    was booked is set here."""
    yesterday = at(department, _today(department) - timedelta(days=1), 12)
    Appointment.objects.filter(pk__in=[a.pk for a in appointments]).update(created_at=yesterday)


# --- Confirmations -----------------------------------------------------------------------------


@pytest.mark.django_db
def test_booking_emails_the_patient_the_day_time_doctor_and_branch_only(
    emailed, ravi, department_a, sessions, organization, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        appointment = _book(emailed(), ravi, department_a)
    (sent,) = mail.outbox
    assert sent.to == ["asha.kumar@synthetic.test"]
    assert sent.subject == f"Your appointment at {organization.display_name}"
    assert f"{ravi.given_name} {ravi.family_name}" in sent.body
    assert "09:00" in sent.body and department_a.facility.name in sent.body
    assert REASON not in sent.body and department_a.name not in sent.body
    (row,) = _emails(appointment)
    assert (row.template, row.status, row.category) == (patient_emails.BOOKED, "sent", "patient")
    # The log keeps no readable copy of a patient's appointment, and no text once delivered.
    assert "asha" not in row.body.lower() and "09:00" not in row.body and not row.body_encrypted


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("consent", "email", "why"),
    [
        (None, "asha.kumar@synthetic.test", "has not been asked about email"),
        (False, "asha.kumar@synthetic.test", "said no to email"),
        (True, "", "No email address"),
    ],
)
def test_without_consent_or_address_nothing_is_sent_and_the_log_says_why(
    emailed, ravi, department_a, sessions, consent, email, why, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        appointment = _book(emailed(consent=consent, email=email), ravi, department_a)
    assert mail.outbox == []
    (row,) = _emails(appointment)
    assert row.status == "skipped" and why in row.skip_reason and row.recipients == []


@pytest.mark.django_db
def test_consent_withdrawn_stops_the_emails(
    emailed, desk, ravi, department_a, sessions, django_capture_on_commit_callbacks
):
    asha = emailed()
    record_consent(
        actor=desk, patient_id=asha.pk, kind="email", status="withdrawn", method="verbal"
    )
    with django_capture_on_commit_callbacks(execute=True):
        appointment = _book(asha, ravi, department_a)
    assert mail.outbox == [] and "withdrew" in _emails(appointment)[0].skip_reason


@pytest.mark.django_db
def test_moving_tells_the_new_time_once_and_cancelling_tells_it_is_cancelled(
    emailed, ravi, department_a, sessions, django_capture_on_commit_callbacks
):
    appointment = _book(emailed(), ravi, department_a)
    with django_capture_on_commit_callbacks(execute=True):
        moved = booking.reschedule(
            actor=None,
            appointment_id=appointment.pk,
            version=appointment.version,
            starts_at=at(department_a, _today(department_a) + timedelta(days=1), 10),
        )
    (sent,) = mail.outbox  # the new time only, not a second "booked"
    assert "has a new time" in sent.subject and "09:00" in sent.body and "10:00" in sent.body
    assert [n.template for n in _emails(moved)] == [patient_emails.MOVED]
    with django_capture_on_commit_callbacks(execute=True):
        booking.cancel(
            actor=None,
            appointment_id=moved.pk,
            version=Appointment.objects.get(pk=moved.pk).version,
            reason="patient_request",
        )
    assert "is cancelled" in mail.outbox[-1].subject
    assert [n.template for n in _emails(moved)] == [patient_emails.MOVED, patient_emails.CANCELLED]


@pytest.mark.django_db
def test_a_refused_booking_sends_nothing(emailed, ravi, department_a, sessions):
    _book(emailed("Bina", email="bina@synthetic.test"), ravi, department_a)
    before = Notification.objects.count()
    with pytest.raises(ConflictError):
        _book(emailed(), ravi, department_a)  # the same slot
    assert Notification.objects.count() == before


@pytest.mark.django_db
def test_walk_ins_and_patients_leaving_the_queue_are_not_emailed(
    emailed, ravi, department_a, sessions
):
    with clock(department_a, 0, 9, 30):
        walked = opd_queue.walk_in(
            actor=None, patient=emailed(), staff=ravi, department=department_a
        )
        opd_queue.left_unseen(actor=None, appointment_id=walked.pk, version=walked.version)
    assert _emails(walked) == []


@pytest.mark.django_db
def test_switched_off_for_the_facility_nothing_is_sent(
    emailed, ravi, department_a, sessions, django_capture_on_commit_callbacks
):
    FeatureFlag.objects.create(
        organization_id=department_a.organization_id,
        facility=department_a.facility,
        key="outpatient.patient_emails",
        enabled=False,
    )
    with django_capture_on_commit_callbacks(execute=True):
        appointment = _book(emailed(), ravi, department_a)
    assert mail.outbox == [] and "switched off" in _emails(appointment)[0].skip_reason


# --- Reminders ---------------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_job_reminds_tomorrows_patients_once_from_ten_oclock(
    emailed, ravi, mohan, department_a, sessions
):
    with clock(department_a, -1, 12):  # booked yesterday, for tomorrow (two days from then)
        early = _book(emailed(), ravi, department_a, days=2)
        no_email = _book(emailed("Bina", consent=None), mohan, department_a, days=2)
    _booked_yesterday(department_a, early, no_email)
    booked_today = _book(
        emailed("Chitra", email="chitra@synthetic.test"), ravi, department_a, hour=10
    )
    with clock(department_a, 0, 9, 59):
        assert patient_emails.send_reminders() == 0
    with clock(department_a, 0, 10, 5):
        assert patient_emails.send_reminders() == 2
        assert patient_emails.send_reminders() == 0  # once
        assert retry_due() >= 1  # the retry job sends the queued reminder
    (sent,) = [m for m in mail.outbox if "Reminder" in m.subject]
    assert sent.to == ["asha.kumar@synthetic.test"] and "tomorrow" in sent.body
    assert REASON not in sent.body
    assert [n.status for n in _emails(early) if n.template == patient_emails.REMINDER] == ["sent"]
    (skipped,) = [n for n in _emails(no_email) if n.template == patient_emails.REMINDER]
    assert skipped.status == "skipped"
    assert Appointment.objects.get(pk=no_email.pk).reminded_at is not None
    # Booked today, the confirmation was just sent: no reminder.
    assert Appointment.objects.get(pk=booked_today.pk).reminded_at is None


@pytest.mark.django_db
def test_no_reminder_when_the_doctor_cannot_come(emailed, ravi, department_a, sessions):
    with clock(department_a, -1, 12):
        appointment = _book(emailed(), ravi, department_a, days=2)
    _booked_yesterday(department_a, appointment)
    services.add_exception(
        actor=None,
        kind="leave",
        facility=department_a.facility,
        staff=ravi,
        department=department_a,
        start_date=_today(department_a) + timedelta(days=1),
        reason="Called away",
    )
    with clock(department_a, 0, 11):
        assert patient_emails.send_reminders() == 0
    appointment.refresh_from_db()
    assert appointment.reminded_at is None
    assert not [n for n in _emails(appointment) if n.template == patient_emails.REMINDER]


# --- Telling a patient on the To move list ----------------------------------------------------


@pytest.mark.django_db
def test_the_front_desk_emails_a_patient_whose_doctor_cannot_come_once(
    client_for, desk, emailed, ravi, department_a, sessions, django_capture_on_commit_callbacks
):
    appointment = _book(emailed(), ravi, department_a, days=2)
    client = client_for(desk)

    def tell():
        appointment.refresh_from_db()
        return client.post(
            f"{API}/appointments/{appointment.pk}/tell-patient/", {"version": appointment.version}
        )

    nothing = tell()
    assert nothing.status_code == 409 and nothing.json()["code"] == "NOT_TO_MOVE"
    services.add_exception(
        actor=None,
        kind="leave",
        facility=department_a.facility,
        staff=ravi,
        department=department_a,
        start_date=_today(department_a) + timedelta(days=2),
        reason="Conference",
    )
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        answer = tell()
    assert answer.status_code == 200, answer.content
    assert "needs a new time" in mail.outbox[0].subject and "Conference" not in mail.outbox[0].body
    # In a test the whole request is one transaction, so the email goes after the answer is made.
    shown = [e for e in answer.json()["emails"] if e["message"] == patient_emails.TO_MOVE]
    assert shown[0]["status"] in ("pending", "sent") and shown[0]["to"] == "a•••@synthetic.test"
    again = tell()
    assert again.status_code == 409 and again.json()["code"] == "ALREADY_TOLD"
    assert AuditEvent.objects.filter(action=AuditAction.APPOINTMENT_PATIENT_TOLD).count() == 1
    listed = client.get(f"{API}/appointments/to-rebook/", {"department": department_a.pk}).json()
    assert listed[0]["appointment"]["emails"][-1]["label"] == "Needs a new time"


@pytest.mark.django_db
def test_only_the_front_desk_tells_patients(client_for, hod, emailed, ravi, department_a, sessions):
    appointment = _book(emailed(), ravi, department_a, days=2)
    answer = client_for(hod).post(
        f"{API}/appointments/{appointment.pk}/tell-patient/", {"version": appointment.version}
    )
    assert answer.status_code == 403


# --- What the front desk and the message log see ----------------------------------------------


@pytest.mark.django_db
def test_the_day_shows_each_appointments_emails_with_the_address_masked(
    client_for, desk, emailed, ravi, department_a, sessions, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        _book(emailed(), ravi, department_a)
        _book(emailed("Bina", consent=False), ravi, department_a, hour=10)
    view = day_view(client_for(desk), department_a, _today(department_a) + timedelta(days=1))
    shown = {a["patient_name"]: a["emails"] for a in view["appointments"]}
    asha, bina = shown["Asha Kumar"], shown["Bina Kumar"]
    assert (asha[0]["label"], asha[0]["status"], asha[0]["to"]) == (
        "Confirmation",
        "sent",
        "a•••@synthetic.test",
    )
    assert bina[0]["status"] == "skipped" and "said no" in bina[0]["not_sent"]


@pytest.mark.django_db
def test_the_message_log_masks_patients_and_does_not_search_their_addresses(
    client_for, admin_user, emailed, ravi, department_a, sessions
):
    _book(emailed(), ravi, department_a)
    client = client_for(admin_user)
    rows = client.get(f"{API}/notifications/", {"search": "Your appointment"}).json()["results"]
    assert rows[0]["recipients"] == ["a•••@synthetic.test"]
    assert "asha" not in rows[0]["body"].lower()
    found = client.get(f"{API}/notifications/", {"search": "asha.kumar"}).json()["results"]
    assert found == []


@pytest.mark.django_db
def test_a_patient_message_subject_names_only_the_hospital(admin_user):
    from django.core.exceptions import ValidationError

    from apps.notifications.message_templates import ensure_templates, update_template
    from apps.notifications.models import MessageTemplate

    ensure_templates()
    template = MessageTemplate.objects.get(key=patient_emails.REMINDER)
    with pytest.raises(ValidationError) as refused:
        update_template(
            actor=admin_user,
            template_id=template.pk,
            version=template.version,
            subject="Reminder: {{doctor}} tomorrow",
            body="Hello {{name}}, see you {{when}}.",
        )
    assert "cannot go in the subject" in str(refused.value)


@pytest.mark.django_db
def test_an_email_consent_is_read_from_the_latest_decision(desk, emailed):
    asha = emailed()
    assert patient_emails.addresses([asha.pk])[asha.pk] == ("asha.kumar@synthetic.test", "")
    record_consent(actor=desk, patient_id=asha.pk, kind="email", status="refused", method="verbal")
    assert patient_emails.addresses([asha.pk])[asha.pk][1] == "The patient said no to email."
    assert PatientConsent.objects.filter(patient=asha, kind="email").count() == 2
