"""Reading visits (HIMS-CLIN-001)."""

import uuid

from .models import Encounter

NOBODY = uuid.UUID(int=0)

# A visit that took place (or is taking place): not cancelled, not entered in error.
HELD = (Encounter.Status.ARRIVED, Encounter.Status.IN_PROGRESS, Encounter.Status.FINISHED)


def last_visits(patient_ids) -> dict:
    """Each patient's last visit (day and department), for the patient list and search results
    (P0 part 01 section 2). One query for the whole page, through ``encounter_patient_idx``."""
    # Always one query, even for an empty page, so a screen's query count never depends on its rows.
    ids = list(patient_ids) or [NOBODY]
    rows = (
        Encounter.objects.filter(patient_id__in=ids, status__in=HELD)
        .order_by("patient_id", "-arrived_at")
        .distinct("patient_id")
        .select_related("department", "facility")
    )
    return {row.patient_id: row for row in rows}
