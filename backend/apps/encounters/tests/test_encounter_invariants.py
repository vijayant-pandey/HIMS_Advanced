"""Every database rule on the visits table, broken on purpose (spec 28.8 "critical invariants";
HIMS-CLIN-001). The service never breaks them; these prove the database refuses it if code or a
script ever did. A new rule without a test here fails ``test_every_rule_has_a_test``."""

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.encounters.models import Encounter

RULES = {
    "encounter_number_unique": "test_a_visit_number_is_never_given_twice",
    "encounter_has_number": "test_a_visit_has_its_number",
    "encounter_status_times": "test_each_status_has_its_own_times",
    "encounter_times_in_order": "test_times_run_forwards",
}


def _new(patient, ravi, department, **values) -> Encounter:
    now = timezone.now()
    fields = {
        "organization_id": department.organization_id,
        "patient": patient,
        "facility_id": department.facility_id,
        "department": department,
        "attending": ravi,
        "number": f"ENC-TEST-{Encounter.objects.count() + 1:04d}",
        "arrived_at": now,
        **values,
    }
    return Encounter(**fields)


def _refused(encounter: Encounter) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        encounter.save()


def test_every_rule_has_a_test():
    names = {c.name for c in Encounter._meta.constraints}
    assert names == set(RULES), "add the new rule and its test to RULES"
    assert all(name in globals() for name in RULES.values())


@pytest.mark.django_db
def test_a_visit_number_is_never_given_twice(patient, ravi, department_a):
    asha = patient("Asha")
    _new(asha, ravi, department_a, number="ENC-TEST-1").save()
    _refused(_new(patient("Bina"), ravi, department_a, number="ENC-TEST-1"))


@pytest.mark.django_db
def test_a_visit_has_its_number(patient, ravi, department_a):
    _refused(_new(patient(), ravi, department_a, number=""))


@pytest.mark.django_db
def test_each_status_has_its_own_times(patient, ravi, department_a):
    person = patient()
    now = timezone.now()
    later = now + timedelta(minutes=10)
    for broken in (
        {"status": "arrived", "started_at": later},  # waiting, yet started
        {"status": "in_progress"},  # with the doctor, never started
        {"status": "in_progress", "started_at": later, "finished_at": later},  # and finished
        {"status": "finished", "started_at": later},  # finished without when
        {"status": "cancelled", "cancelled_at": later},  # cancelled without why
        {"status": "cancelled", "cancel_reason": "Left"},  # cancelled without when
        {"status": "entered_in_error", "error_at": later},  # in error without why
        {"status": "entered_in_error", "error_reason": "Wrong patient"},  # without when
    ):
        _refused(_new(person, ravi, department_a, arrived_at=now, **broken))
    # Each shape as it should be is accepted.
    for fine in (
        {"status": "arrived"},
        {"status": "in_progress", "started_at": later},
        {"status": "finished", "started_at": later, "finished_at": later},
        {"status": "cancelled", "cancelled_at": later, "cancel_reason": "Left"},
        {"status": "entered_in_error", "error_at": later, "error_reason": "Wrong patient"},
    ):
        _new(person, ravi, department_a, arrived_at=now, **fine).save()


@pytest.mark.django_db
def test_times_run_forwards(patient, ravi, department_a):
    person = patient()
    now = timezone.now()
    _refused(
        _new(
            person,
            ravi,
            department_a,
            arrived_at=now,
            status="in_progress",
            started_at=now - timedelta(minutes=1),
        )
    )
    _refused(
        _new(
            person,
            ravi,
            department_a,
            arrived_at=now,
            status="finished",
            started_at=now + timedelta(minutes=5),
            finished_at=now + timedelta(minutes=1),
        )
    )


@pytest.mark.django_db
def test_one_visit_per_appointment(client_for, desk, patient, ravi, department_a, sessions):
    from apps.scheduling.tests.test_opd_queue import book_today, step

    booked = book_today(ravi, department_a, patient(), 9)
    step(client_for(desk), booked, "check-in")
    _refused(_new(patient("Bina"), ravi, department_a, appointment=booked))
