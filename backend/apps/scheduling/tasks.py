from celery import shared_task

from .opd_queue import mark_no_shows as _mark_no_shows
from .patient_emails import send_reminders as _send_reminders


@shared_task(name="scheduling.mark_no_shows")
def mark_no_shows() -> int:
    """Every 15 minutes: booked patients not checked in when their session ended are marked "did
    not come" (D12; HIMS-OPD-003)."""
    return _mark_no_shows()


@shared_task(name="scheduling.send_reminders")
def send_reminders() -> int:
    """Every 15 minutes: from 10:00 on each facility's clock, tomorrow's booked patients who
    agreed to email get a reminder, once (HIMS-OPD-004)."""
    return _send_reminders()
