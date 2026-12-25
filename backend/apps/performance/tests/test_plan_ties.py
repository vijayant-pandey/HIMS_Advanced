"""The index check and two partial indexes over the same few rows (HIMS-DATA-005).

On Neon and a PC demo hospital weeks after it was filled, every booked appointment had ended, so
"booked only" indexes on the department and on the end time covered the same rows at the same
cost. With full reads ruled out PostgreSQL read the department one through a bitmap scan, and the
check reported the no-show job's query as failed although the job worked. Asked again without
bitmap scans, the job's own index (which also gives the order) wins. A query that no index
serves must still fail.
"""

from unittest.mock import patch

import pytest
from django.utils import timezone

from apps.performance import plans
from apps.performance.queries import QUERIES

NO_SHOWS = next(check for check in QUERIES if check.key == "opd_no_shows")
READ_WHOLE = {"indexes": [], "full_reads": ["appointments"], "ms": 0.1, "rows": 0}


def _forced(with_bitmaps: list[str], without: list[str]):
    def explain(sql, params, *, bitmaps=True):
        return {"indexes": with_bitmaps if bitmaps else without, "full_reads": [], "ms": 0.1}

    return explain


@pytest.mark.django_db
def test_a_tie_is_asked_again_without_bitmap_scans():
    tie = _forced(["appointment_booked_dept_idx"], ["appointment_booked_end_idx"])
    with (
        patch.object(plans, "_explain", return_value=READ_WHOLE),
        patch.object(plans, "_explain_without_full_reads", side_effect=tie) as asked,
    ):
        result = plans.check_query(NO_SHOWS, {"now": timezone.now()}, rows_in_table=39)
    assert result["passed"], result["detail"]
    assert [call.kwargs.get("bitmaps", True) for call in asked.call_args_list] == [True, False]


@pytest.mark.django_db
def test_a_query_no_index_serves_still_fails():
    nothing = _forced(["appointment_booked_dept_idx"], ["appointment_start_idx"])
    with (
        patch.object(plans, "_explain", return_value=READ_WHOLE),
        patch.object(plans, "_explain_without_full_reads", side_effect=nothing),
    ):
        result = plans.check_query(NO_SHOWS, {"now": timezone.now()}, rows_in_table=39)
    assert not result["passed"]
    assert "appointment_booked_dept_idx" in result["detail"]


@pytest.mark.django_db
def test_a_served_plan_is_not_asked_twice():
    served = _forced(["appointment_booked_end_idx"], ["appointment_start_idx"])
    with (
        patch.object(plans, "_explain", return_value=READ_WHOLE),
        patch.object(plans, "_explain_without_full_reads", side_effect=served) as asked,
    ):
        assert plans.check_query(NO_SHOWS, {"now": timezone.now()}, rows_in_table=39)["passed"]
    assert asked.call_count == 1
