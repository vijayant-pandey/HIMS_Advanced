"""Outpatient visits (encounters) with visit numbers (HIMS-CLIN-001; spec 4.7; P0 part 02
"encounters", part 03 "Encounter (outpatient)").

A visit is an episode of care, not the patient record: it is created when the patient arrives (a
booked patient checked in, or a walk-in) with a visit number from the hospital's ``encounter``
numbering scheme, in the same transaction, so a number is never issued without its visit or twice.
The doctor starts and finishes it; medical records mark one made for the wrong patient as entered in
error. Nothing is deleted: a cancelled visit (the patient left before being seen) and one entered in
error keep who, when and why. Clinical recording in the visit (vitals, diagnoses, notes) comes with
HIMS-CLIN-002 to -005.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from common.models import OrganizationOwnedModel, VersionedModel


class Encounter(OrganizationOwnedModel, VersionedModel):
    class Kind(models.TextChoices):
        OUTPATIENT = "outpatient", "Outpatient"

    class Status(models.TextChoices):
        ARRIVED = "arrived", "Arrived, waiting"
        IN_PROGRESS = "in_progress", "With the doctor"
        FINISHED = "finished", "Finished"
        CANCELLED = "cancelled", "Cancelled"
        ENTERED_IN_ERROR = "entered_in_error", "Entered in error"

    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="encounters", db_index=False
    )
    facility = models.ForeignKey(
        "facilities.Facility", on_delete=models.PROTECT, related_name="+", db_index=False
    )
    department = models.ForeignKey(
        "facilities.Department", on_delete=models.PROTECT, related_name="+", db_index=False
    )
    attending = models.ForeignKey(
        "staff.StaffMember",
        on_delete=models.PROTECT,
        related_name="encounters",
        db_index=False,
        help_text="The responsible doctor",
    )
    appointment = models.OneToOneField(
        "scheduling.Appointment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encounter",
        help_text="The appointment (booked or walk-in) the patient arrived for",
    )
    number = models.CharField(
        max_length=40, help_text="The visit number, from the hospital's encounter numbering scheme"
    )
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OUTPATIENT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ARRIVED)
    chief_complaint = models.CharField(
        max_length=300, blank=True, help_text="Why the patient came, short. No detailed history."
    )
    arrived_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    error_reason = models.TextField(blank=True, help_text="Why it was marked entered in error")
    error_at = models.DateTimeField(null=True, blank=True)
    error_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        db_index=False,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        db_index=False,
    )

    class Meta:
        db_table = "encounters"
        ordering = ["-arrived_at"]
        constraints = [
            # One visit number per hospital, never reused (issued by the numbering service).
            models.UniqueConstraint(
                fields=["organization", "number"], name="encounter_number_unique"
            ),
            models.CheckConstraint(condition=~Q(number=""), name="encounter_has_number"),
            # Each status has its own times: waiting has neither start nor end, with the doctor
            # a start and no end, finished both; cancelled and entered in error say when and why.
            models.CheckConstraint(
                condition=(
                    Q(status="arrived", started_at__isnull=True, finished_at__isnull=True)
                    | Q(status="in_progress", started_at__isnull=False, finished_at__isnull=True)
                    | Q(status="finished", started_at__isnull=False, finished_at__isnull=False)
                    | (Q(status="cancelled", cancelled_at__isnull=False) & ~Q(cancel_reason=""))
                    | (Q(status="entered_in_error", error_at__isnull=False) & ~Q(error_reason=""))
                ),
                name="encounter_status_times",
            ),
            models.CheckConstraint(
                condition=(Q(started_at__isnull=True) | Q(started_at__gte=F("arrived_at")))
                & (
                    Q(finished_at__isnull=True)
                    | Q(started_at__isnull=True)
                    | Q(finished_at__gte=F("started_at"))
                ),
                name="encounter_times_in_order",
            ),
        ]
        indexes = [
            # The chart's visits, newest first, and a patient's last visit (search results).
            models.Index(fields=["patient", "-arrived_at"], name="encounter_patient_idx"),
            # The console's list, newest first (appointments needed the same: 2.4 s without it).
            models.Index(fields=["-arrived_at"], name="encounter_arrived_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.number} ({self.get_status_display()})"
