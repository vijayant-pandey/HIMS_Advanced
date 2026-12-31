"""The visit tests use the OPD's doctors, sessions, front desk and patients (HIMS-OPD-001 to -003).
All data is synthetic."""

import pytest

from apps.scheduling.tests.conftest import (  # noqa: F401 - fixtures shared with the OPD tests
    client_for,
    desk,
    doctor,
    mohan,
    patient,
    ravi,
    sessions,
)


@pytest.fixture
def doctor_user(request, system_roles, department_a):
    """Ravi's own account with the Doctor role in his department."""
    from apps.access_control.services import assign_role

    user = request.getfixturevalue("ravi").user

    assign_role(
        actor=None,
        user=user,
        role=system_roles["doctor"],
        facility=department_a.facility,
        department=department_a,
        reason="Synthetic: the department's doctor",
    )
    return user


@pytest.fixture
def records(make_user, system_roles):
    return make_user(role=system_roles["medical-records-officer"], display_name="Synthetic Records")
