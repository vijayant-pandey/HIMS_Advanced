"""Outpatient visits with visit numbers (HIMS-CLIN-001; spec 4.7; P0 part 02 "encounters", part 03
"Encounter (outpatient)"). All people are invented.

A visit is opened with its number when the patient is checked in or walks in, in the same
transaction; the queue's Call next, Seen and Left keep it in step; the doctor starts, finishes and
reopens it; medical records mark one entered in error. Booked appointments for today are made with
the clock just after midnight, so their slots are still to come at any hour.
"""

import re

import pytest

from apps.audit.models import AuditEvent
from apps.audit.services import AuditAction
from apps.encounters.models import Encounter
from apps.numbering.models import IssuedNumber
from apps.scheduling import opd_queue
from apps.scheduling.models import Appointment
from apps.scheduling.tests.conftest import API
from apps.scheduling.tests.test_opd_queue import book_today, clock, step, walk_in

NUMBER = re.compile(r"^ENC-\d{4}-\d{7}$")


def _visit(appointment) -> Encounter:
    return Encounter.objects.get(appointment_id=appointment.pk)


def visit_step(client, encounter, name, **body):
    encounter.refresh_from_db()
    return client.post(
        f"{API}/encounters/{encounter.pk}/{name}/", {"version": encounter.version, **body}
    )


# --- Opened at check-in --------------------------------------------------------------------------


@pytest.mark.django_db
def test_check_in_and_walk_in_open_a_visit_with_the_next_number(
    client_for, desk, patient, ravi, department_a, sessions
):
    client = client_for(desk)
    asha, bina = patient("Asha"), patient("Bina")
    booked = book_today(ravi, department_a, asha, 9)
    assert step(client, booked, "check-in").status_code == 200
    answer = walk_in(client, bina, ravi, department_a, reason="Fever since yesterday")
    assert answer.status_code == 201, answer.content
    first, second = _visit(booked), Encounter.objects.get(appointment_id=answer.json()["id"])
    assert NUMBER.match(first.number) and NUMBER.match(second.number)
    assert int(second.number[-7:]) == int(first.number[-7:]) + 1  # in order, never twice
    assert (first.status, first.attending_id, first.department_id) == (
        "arrived",
        ravi.pk,
        department_a.pk,
    )
    assert second.chief_complaint == "Fever since yesterday"
    # The queue shows each patient's visit number.
    queue = client.get(f"{API}/appointments/queue/", {"department": department_a.pk}).json()
    assert {a["visit"]["number"] for a in queue["appointments"]} == {first.number, second.number}
    assert AuditEvent.objects.filter(action=AuditAction.ENCOUNTER_ARRIVED).count() == 2
    assert IssuedNumber.objects.filter(value=first.number, document_type="encounter").exists()


@pytest.mark.django_db
def test_a_refused_check_in_issues_no_number(
    client_for, desk, patient, ravi, department_a, sessions
):
    booked = book_today(ravi, department_a, patient(), 9)
    client = client_for(desk)
    assert step(client, booked, "check-in").status_code == 200
    again = step(client, booked, "check-in")
    assert again.status_code == 409
    assert Encounter.objects.count() == 1
    assert IssuedNumber.objects.filter(document_type="encounter").count() == 1


# --- The queue keeps the visit in step ----------------------------------------------------------


@pytest.mark.django_db
def test_call_next_starts_seen_finishes_and_leaving_cancels(
    client_for, desk, patient, ravi, department_a, sessions
):
    client = client_for(desk)
    first = book_today(ravi, department_a, patient("Asha"), 9)
    second = book_today(ravi, department_a, patient("Bina"), 9, 10)
    third = book_today(ravi, department_a, patient("Chitra"), 9, 20)
    for appointment in (first, second, third):
        step(client, appointment, "check-in")
    call = {"department": str(department_a.pk), "staff": str(ravi.pk)}
    assert client.post(f"{API}/appointments/call-next/", call).status_code == 200
    assert _visit(first).status == "in_progress" and _visit(first).started_at
    client.post(f"{API}/appointments/call-next/", call)  # Bina in; Asha done
    assert _visit(first).status == "finished" and _visit(second).status == "in_progress"
    assert step(client, second, "seen").status_code == 200
    assert _visit(second).status == "finished"
    assert step(client, third, "left", note="Could not wait").status_code == 200
    left = _visit(third)
    assert left.status == "cancelled" and "left before" in left.cancel_reason


# --- The doctor ----------------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_doctor_starts_and_finishes_one_visit_at_a_time(
    client_for, desk, doctor_user, patient, ravi, department_a, sessions
):
    front = client_for(desk)
    first = book_today(ravi, department_a, patient("Asha"), 9)
    second = book_today(ravi, department_a, patient("Bina"), 9, 10)
    step(front, first, "check-in")
    step(front, second, "check-in")
    queue = client_for(doctor_user).get(
        f"{API}/appointments/queue/", {"department": department_a.pk}
    )
    assert queue.json()["can_run_visits"] and not queue.json()["can_manage"]
    doctor = client_for(doctor_user)
    visit = _visit(second)  # the doctor may choose whom to see
    started = visit_step(doctor, visit, "start")
    assert started.status_code == 200, started.content
    assert started.json()["status"] == "in_progress"
    second.refresh_from_db()
    assert second.status == Appointment.Status.IN_CONSULTATION and second.called_at
    busy = visit_step(doctor, _visit(first), "start")
    assert busy.status_code == 409 and busy.json()["code"] == "DOCTOR_BUSY"
    assert visit_step(doctor, visit, "finish").json()["status"] == "finished"
    second.refresh_from_db()
    assert second.status == Appointment.Status.COMPLETED and second.seen_at
    again = visit_step(doctor, visit, "start")
    assert again.status_code == 409 and again.json()["code"] == "NOT_WAITING"
    # The front desk checks in but does not run visits.
    assert visit_step(front, _visit(first), "start").status_code == 403


@pytest.mark.django_db
def test_a_finished_visit_is_reopened_the_same_day_with_a_reason(
    client_for, desk, doctor_user, patient, ravi, department_a, sessions
):
    booked = book_today(ravi, department_a, patient(), 9)
    step(client_for(desk), booked, "check-in")
    doctor = client_for(doctor_user)
    visit = _visit(booked)
    visit_step(doctor, visit, "start")
    visit_step(doctor, visit, "finish")
    no_reason = visit_step(doctor, visit, "reopen", reason="  ")
    assert no_reason.status_code == 400 or no_reason.json()["code"] == "REASON_REQUIRED"
    reopened = visit_step(doctor, visit, "reopen", reason="Forgot to check the report")
    assert reopened.status_code == 200 and reopened.json()["status"] == "in_progress"
    booked.refresh_from_db()
    assert booked.status == Appointment.Status.IN_CONSULTATION and booked.seen_at is None
    event = AuditEvent.objects.get(action=AuditAction.ENCOUNTER_REOPENED)
    assert event.reason == "Forgot to check the report"


# --- Medical records -----------------------------------------------------------------------------


@pytest.mark.django_db
def test_medical_records_mark_a_visit_entered_in_error(
    client_for, desk, records, patient, ravi, department_a, sessions
):
    booked = book_today(ravi, department_a, patient(), 9)
    step(client_for(desk), booked, "check-in")
    visit = _visit(booked)
    assert visit_step(client_for(desk), visit, "entered-in-error", reason="x").status_code == 403
    answer = visit_step(client_for(records), visit, "entered-in-error", reason="Wrong patient")
    assert answer.status_code == 200, answer.content
    assert (answer.json()["status"], answer.json()["error_reason"]) == (
        "entered_in_error",
        "Wrong patient",
    )
    again = visit_step(client_for(records), visit, "entered-in-error", reason="Again")
    assert again.status_code == 409 and again.json()["code"] == "ALREADY_IN_ERROR"
    assert Encounter.objects.filter(pk=visit.pk).exists()  # never deleted


# --- The chart and the patient list --------------------------------------------------------------


@pytest.mark.django_db
def test_the_chart_lists_the_visits_and_search_shows_the_last_one(
    client_for, desk, patient, ravi, department_a, sessions
):
    asha = patient("Asha")
    booked = book_today(ravi, department_a, asha, 9)
    client = client_for(desk)
    step(client, booked, "check-in")
    visits = client.get(f"{API}/encounters/", {"patient_id": asha.pk}).json()
    assert [(v["number"], v["status"], v["department_name"]) for v in visits] == [
        (_visit(booked).number, "arrived", department_a.name)
    ]
    assert client.get(f"{API}/encounters/").status_code == 400  # a patient is required
    found = client.get(f"{API}/patients/", {"search": "Asha"}).json()["results"]
    mine = next(row for row in found if row["id"] == str(asha.pk))
    assert mine["last_visit"]["department_name"] == department_a.name


@pytest.mark.django_db
def test_legacy_appointments_without_a_visit_still_move_through_the_queue(
    client_for, desk, patient, ravi, department_a, sessions
):
    """Checked in before visits existed: the queue does not need a visit."""
    booked = book_today(ravi, department_a, patient(), 9)
    step(client_for(desk), booked, "check-in")
    Encounter.objects.filter(appointment=booked).delete()  # as if before this release
    booked.refresh_from_db()
    with clock(department_a, 9, 30):
        result = opd_queue.call_next(actor=None, staff=ravi, department=department_a)
        assert result["called"].pk == booked.pk
        opd_queue.mark_seen(actor=None, appointment_id=booked.pk, version=result["called"].version)
    booked.refresh_from_db()
    assert booked.status == Appointment.Status.COMPLETED
