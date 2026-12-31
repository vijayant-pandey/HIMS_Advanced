"""HIMS-QA-004: demo hospitals with synthetic data. All data is invented."""

import os
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.access_control.models import AccessDelegation, RoleAssignment, SupportAccess
from apps.beds.models import Bed
from apps.demo import seed as seed_module
from apps.demo import setup
from apps.demo.appointment_emails import DOMAIN
from apps.demo.appointments import add_appointment_examples
from apps.demo.hospitals import all_hospitals, by_key
from apps.demo.patients import patients_for
from apps.demo.seed import SUPPLIER_EMAIL, DemoError, check_safe, seed_hospital
from apps.encounters.models import Encounter
from apps.equipment.models import Equipment
from apps.facilities.location_models import Building, Ward
from apps.facilities.models import Department, Facility
from apps.identity.models import User
from apps.notifications.models import Notification
from apps.patients import search
from apps.patients.models import EmergencyAccess, Patient, PatientAlias
from apps.performance.models import PerformanceCheck
from apps.rosters.models import Shift
from apps.scheduling.models import Appointment, DoctorSchedule, ScheduleException
from apps.scheduling.selectors import to_rebook
from apps.staff.models import StaffCredential, StaffMember


def test_five_indian_and_five_us_hospitals_with_three_branches_each():
    hospitals = all_hospitals()
    assert [h.country for h in hospitals].count("IN") == 5
    assert [h.country for h in hospitals].count("US") == 5
    assert all(len(h.branches) == 3 for h in hospitals)
    assert all("(Demo)" in h.display_name for h in hospitals)
    ports = [p for h in hospitals for p in (h.backend_port, h.frontend_port)]
    assert len(set(ports)) == len(ports)
    # Not the ports of this PC's own hospitals or the browser tests.
    assert not set(ports) & {8000, 8001, 8100, 8110, 5173, 5174, 5175, 5180, 5190}
    assert len({h.database for h in hospitals}) == 10


def test_only_demo_deployments_can_be_filled(settings):
    check_safe()  # the test deployment is allowed
    settings.HIMS_DEPLOYMENT_ID = "local-dev"
    with pytest.raises(DemoError, match="only into demo deployments"):
        check_safe()
    settings.HIMS_DEPLOYMENT_ID = "demo-in-sunrise"
    settings.HIMS_ENVIRONMENT = "production"
    with pytest.raises(DemoError, match="Refused"):
        check_safe()


@pytest.fixture
def provisioned(admin_user, make_user, system_roles):
    make_user(role=system_roles["supplier-support"], email=SUPPLIER_EMAIL)
    return admin_user


def test_a_small_demo_hospital_gets_records_for_every_screen(
    provisioned, django_capture_on_commit_callbacks
):
    # The emails to patients are sent once the seed's transaction commits (the outbox).
    with django_capture_on_commit_callbacks(execute=True):
        ctx = seed_hospital(
            by_key("in-sunrise"), password="Synthetic-Demo-Passw0rd-0004", small=True
        )
    assert Facility.objects.get().name == "Sunrise Dwarka"
    assert Department.objects.count() == 6
    assert Department.objects.filter(head__isnull=False).count() == 6
    assert Building.objects.count() == 2
    assert Ward.objects.filter(ward_type="icu").exists() is False  # ICU is not in the small set
    assert Ward.objects.filter(ward_type="emergency").exists()
    assert Bed.objects.count() > 20
    assert Bed.objects.exclude(status=Bed.Status.AVAILABLE).exists()
    assert StaffMember.objects.count() >= 18
    assert StaffCredential.objects.filter(verification_status="verified").exists()
    assert Shift.objects.count() > 30
    assert Equipment.objects.filter(status=Equipment.Status.MAINTENANCE).exists()
    assert AccessDelegation.objects.count() == 0  # one branch administrator only
    assert SupportAccess.objects.count() == 2
    # Patients (HIMS-PAT-001): six invented ones and one unknown, registered by the front desk.
    assert Patient.objects.count() == 7
    assert Patient.objects.filter(mrn="MRN-00000001").exists()
    assert Patient.objects.filter(is_unknown=True).count() == 1
    desk = User.objects.get(email="frontdesk.dwk@in-sunrise.demo.test")
    assert Patient.objects.filter(registered_by=desk).count() == 7
    assert "records@in-sunrise.demo.test" in dict(ctx.logins)
    # Sign-in accounts work with the demo password and are listed for the product owner.
    accounts = dict(ctx.logins)
    assert "admin.dwk@in-sunrise.demo.test" in accounts
    assert "hr@in-sunrise.demo.test" in accounts
    user = User.objects.get(email="hod.dwk@in-sunrise.demo.test")
    assert user.check_password("Synthetic-Demo-Passw0rd-0004")
    # Patient search (HIMS-PAT-002): every example printed for the product owner finds someone.
    assert len(ctx.examples) >= 6
    for typed, finds in ctx.examples:
        assert search.find(typed).patients.exists(), (typed, finds)
    if PatientAlias.objects.exists():  # a woman of 25 or more changed her family name
        alias = PatientAlias.objects.get()
        assert search.find(alias.family_name).patients.filter(pk=alias.patient_id).exists()
    # Restricted records and emergency access (HIMS-PAT-006): one VIP, two emergency accesses by
    # the head of department, one reviewed by medical records and one waiting.
    vip = Patient.objects.get(is_restricted=True)
    assert vip.restriction == Patient.Restriction.VIP
    assert any(typed == vip.mrn for typed, _ in ctx.examples)
    accesses = EmergencyAccess.objects.all()
    assert {a.user.email for a in accesses} == {"hod.dwk@in-sunrise.demo.test"}
    assert sorted(bool(a.reviewed_at) for a in accesses) == [False, True]
    with pytest.raises(CommandError, match="already has restricted records"):
        call_command("add_demo_restricted_records")
    # Performance screen (HIMS-DATA-003): an index check on the hospital's own records, with
    # the patient queries grouped under Patients.
    check = PerformanceCheck.objects.get()
    patient_queries = [r for r in check.results if r["area"] == "Patients"]
    assert len(patient_queries) >= 10
    assert {r["key"]: r["detail"] for r in patient_queries if not r["passed"]} == {}
    # Doctor schedules (HIMS-OPD-001): weekly sessions, every kind of exception, an OPD scheduler,
    # and their queries in the index check.
    assert DoctorSchedule.objects.count() >= 10
    assert set(ScheduleException.objects.values_list("kind", flat=True)) == {
        "leave",
        "holiday",
        "extra_session",
    }
    assert "opd.dwk@in-sunrise.demo.test" in accounts
    assert ctx.notes
    opd_queries = [r for r in check.results if r["area"] == "Outpatient (OPD)"]
    assert len(opd_queries) == 17  # with the emails (HIMS-OPD-004) and the visits (HIMS-CLIN-001)
    assert {r["key"]: r["detail"] for r in opd_queries if not r["passed"]} == {}
    # Appointments (HIMS-OPD-002): booked by the front desk, one over the slots, one moved, one
    # cancelled, and one to move because its doctor was called away.
    statuses = list(Appointment.objects.values_list("status", "cancel_reason", "is_extra"))
    assert ("booked", "", True) in statuses
    assert ("cancelled", "rescheduled", False) in statuses
    assert ("cancelled", "patient_request", False) in statuses
    assert Appointment.objects.filter(booked_by__email__startswith="frontdesk.").exists()
    obgy = Department.objects.filter(code="OBGY").order_by("facility__created_at").first()
    assert len(to_rebook(obgy, details=True)) == 1
    # Today's OPD queue (HIMS-OPD-003): four tokens (one a walk-in), one seen, one with the
    # doctor, two waiting.
    today = Appointment.objects.filter(token_number__isnull=False).order_by("token_number")
    assert [a.status for a in today] == ["completed", "in_consultation", "checked_in", "checked_in"]
    assert today.last().source == "walk_in"
    assert today.first().checked_in_by.email.startswith("frontdesk.")
    with pytest.raises(CommandError, match="already has today's OPD queue"):
        call_command("add_demo_opd_queue")
    # Emails to patients (HIMS-OPD-004): consents (the first patient says no), each booking,
    # move and cancellation tells the patient, the first day's reminders, the To move email.
    emails = Notification.objects.filter(related_type="appointment")
    sent = set(emails.filter(status="sent").values_list("template", flat=True))
    assert {
        "scheduling.appointment_booked",
        "scheduling.appointment_moved",
        "scheduling.appointment_cancelled",
        "scheduling.appointment_reminder",
        "scheduling.appointment_to_move",
    } <= sent
    assert emails.filter(status="skipped", skip_reason="The patient said no to email.").exists()
    assert all(
        e.category == "patient" and DOMAIN in e.recipients[0]
        for e in emails.exclude(status="skipped")
    )
    assert Appointment.objects.filter(reminded_at__isnull=False).exists()
    with pytest.raises(CommandError, match="already asked about email"):
        call_command("add_demo_appointment_emails")
    # Outpatient visits (HIMS-CLIN-001): each of today's check-ins opened a numbered visit; three
    # earlier visits, one entered in error by medical records; the head of cardiology is a doctor.
    checked_in = Appointment.objects.filter(token_number__isnull=False)
    assert Encounter.objects.filter(appointment__in=checked_in).count() == checked_in.count()
    assert Encounter.objects.filter(appointment__isnull=True).count() == 3
    wrong = Encounter.objects.get(status="entered_in_error")
    assert wrong.error_by.email.startswith("records@")
    assert RoleAssignment.objects.filter(
        user__email="hod.dwk@in-sunrise.demo.test", role__code="doctor"
    ).exists()
    with pytest.raises(CommandError, match="already has earlier visits"):
        call_command("add_demo_visits")
    with pytest.raises(DemoError, match="already"):
        seed_hospital(by_key("in-sunrise"), password=None, small=True)


def test_a_hospital_filled_before_restricted_records_gets_them_added(provisioned, monkeypatch):
    with monkeypatch.context() as patch:  # as filled before HIMS-PAT-006
        patch.setattr(seed_module, "add_restricted_examples", lambda **_: [])
        seed_hospital(by_key("in-sunrise"), password=None, small=True)
    assert not Patient.objects.filter(is_restricted=True).exists()
    out = StringIO()
    call_command("add_demo_restricted_records", stdout=out)
    assert Patient.objects.filter(is_restricted=True).count() == 1
    assert EmergencyAccess.objects.count() == 2
    assert "records@in-sunrise.demo.test" in out.getvalue()


def test_a_hospital_filled_before_doctor_schedules_gets_them_added(provisioned, monkeypatch):
    with monkeypatch.context() as patch:  # as filled before HIMS-OPD-001 (and what follows)
        patch.setattr(seed_module, "add_opd_examples", lambda **_: [])
        patch.setattr(seed_module, "add_queue_examples", lambda **_: [])
        seed_hospital(by_key("in-sunrise"), password=None, small=True)
    assert not DoctorSchedule.objects.exists()
    out = StringIO()
    call_command("add_demo_doctor_schedules", stdout=out)
    assert DoctorSchedule.objects.count() >= 10
    assert ScheduleException.objects.filter(kind="extra_session").count() == 1
    assert "weekly OPD sessions" in out.getvalue()
    with pytest.raises(CommandError, match="already has doctors' OPD sessions"):
        call_command("add_demo_doctor_schedules")


def test_a_hospital_filled_before_appointments_gets_them_added(provisioned, monkeypatch):
    with monkeypatch.context() as patch:  # as filled before HIMS-OPD-002 (and what follows)
        patch.setattr(seed_module, "add_email_examples", lambda **_: [])
        patch.setattr(seed_module, "add_queue_examples", lambda **_: [])
        seed_hospital(by_key("in-sunrise"), password=None, small=True)
    assert not Appointment.objects.exists()
    out = StringIO()
    call_command("add_demo_appointments", stdout=out)
    assert Appointment.objects.filter(status="booked").count() >= 3
    assert "appointments" in out.getvalue()
    with pytest.raises(CommandError, match="already has appointments"):
        call_command("add_demo_appointments")


def test_demo_records_fit_only_a_hospital_of_the_same_country(provisioned):
    with pytest.raises(DemoError, match="choose a demo hospital of that country"):
        seed_hospital(by_key("us-lakeside"), password=None, small=True)
    assert not Facility.objects.exists()


def test_hosted_development_only_when_asked_and_only_there(settings):
    settings.HIMS_ENVIRONMENT = "development"
    settings.HIMS_DEPLOYMENT_ID = "hims-dev-in"
    check_safe(hosted_development=True)  # the free hosted Development environment
    with pytest.raises(DemoError, match="Refused: HIMS_ENVIRONMENT is 'development'"):
        check_safe()  # not without asking for it by name
    for environment in ("qa", "staging", "production"):
        settings.HIMS_ENVIRONMENT = environment
        with pytest.raises(DemoError, match="hosted Development environment"):
            check_safe(hosted_development=True)


def test_settings_file_and_child_processes_never_reuse_this_pcs_hospital(monkeypatch):
    hospital = by_key("us-lakeside")
    text = setup.env_text(hospital, "postgres://owner@localhost:5432/hims_demo_us_lakeside")
    values = setup._values(text)
    assert values["HIMS_DEPLOYMENT_ID"] == "demo-us-lakeside"
    assert values["HIMS_ENVIRONMENT"] == "local"
    assert values["HIMS_APP_BASE_URL"] == "http://localhost:5206"
    assert values["HIMS_SESSION_COOKIE_NAME"] == "hims_demo_us_lakeside_session"
    monkeypatch.setenv("DATABASE_URL", "postgres://owner@localhost:5432/hims")
    monkeypatch.setenv("HIMS_DEPLOYMENT_ID", "local-dev")
    monkeypatch.setenv("HIMS_DEMO_TEST_PW", "Synthetic-Demo-Passw0rd-0005")
    env = setup.child_env(hospital.env_file, values, "HIMS_DEMO_TEST_PW")
    assert env["DATABASE_URL"].endswith("/hims_demo_us_lakeside")
    assert env["HIMS_DEPLOYMENT_ID"] == "demo-us-lakeside"
    assert env["HIMS_ENV_FILE"] == ".env.demo-us-lakeside"
    assert env["HIMS_DEMO_TEST_PW"] == "Synthetic-Demo-Passw0rd-0005"


def test_patients_are_invented_the_same_way_every_time(capsys):
    hospital = by_key("in-ganga")
    first = list(patients_for(hospital, per_branch=5))
    assert first == list(patients_for(hospital, per_branch=5))
    assert len(first) == 15 and {p.branch for p in first} == {"LKO", "VNS", "PRY"}
    assert all(p.phone.startswith("+91 90000") for p in first)
    call_command("demo_patients", "--hospital=us-bluegrass", "--per-branch=2")
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("branch,given_name,family_name")
    assert out.count("+1 312 555 01") == 6


def test_setup_needs_the_password_first(monkeypatch):
    monkeypatch.delenv("HIMS_DEMO_PASSWORD", raising=False)
    with pytest.raises(DemoError, match="Set HIMS_DEMO_PASSWORD"):
        setup.set_up(
            by_key("in-sunrise"), password_env="HIMS_DEMO_PASSWORD", reset=False, small=True
        )
    assert "HIMS_DEMO_PASSWORD" not in os.environ


def test_a_hospital_filled_before_the_opd_queue_gets_todays_queue_added(provisioned, monkeypatch):
    with monkeypatch.context() as patch:  # as filled before HIMS-OPD-003, or on an earlier day
        patch.setattr(seed_module, "add_queue_examples", lambda **_: [])
        seed_hospital(by_key("in-sunrise"), password=None, small=True)
    assert not Appointment.objects.filter(token_number__isnull=False).exists()
    out = StringIO()
    call_command("add_demo_opd_queue", stdout=out)
    assert Appointment.objects.filter(source="walk_in").count() == 1
    assert "OPD queue today" in out.getvalue()
    with pytest.raises(CommandError, match="already has today's OPD queue"):
        call_command("add_demo_opd_queue")


def test_a_hospital_filled_before_appointment_emails_gets_them_added(
    provisioned, django_capture_on_commit_callbacks, monkeypatch
):
    with monkeypatch.context() as patch:  # as filled before HIMS-OPD-004: appointments, no emails
        patch.setattr(
            seed_module, "add_email_examples", lambda **kw: add_appointment_examples(**kw)
        )
        patch.setattr(seed_module, "add_queue_examples", lambda **_: [])
        seed_hospital(by_key("in-sunrise"), password=None, small=True)
    assert not Notification.objects.filter(template="scheduling.appointment_reminder").exists()
    out = StringIO()
    with django_capture_on_commit_callbacks(execute=True):
        call_command("add_demo_appointment_emails", stdout=out)
    assert "emails to patients" in out.getvalue()
    sent = Notification.objects.filter(related_type="appointment", status="sent")
    assert sent.filter(template="scheduling.appointment_booked").exists()
    assert sent.filter(template="scheduling.appointment_reminder").exists()
    with pytest.raises(CommandError, match="already asked about email"):
        call_command("add_demo_appointment_emails")


def test_a_hospital_filled_before_visits_gets_them_added(
    provisioned, django_capture_on_commit_callbacks, monkeypatch
):
    with monkeypatch.context() as patch:  # as filled before HIMS-CLIN-001: no earlier visits
        patch.setattr(seed_module, "add_visit_history", lambda **_: [])
        seed_hospital(by_key("in-sunrise"), password=None, small=True)
    assert not Encounter.objects.filter(appointment__isnull=True).exists()
    out = StringIO()
    with django_capture_on_commit_callbacks(execute=True):
        call_command("add_demo_visits", stdout=out)
    assert "earlier visit(s)" in out.getvalue()
    assert Encounter.objects.filter(appointment__isnull=True).count() == 3
    with pytest.raises(CommandError, match="already has earlier visits"):
        call_command("add_demo_visits")
