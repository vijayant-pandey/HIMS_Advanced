from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.organizations.dates import hospital_timezone

from ..availability import OFF_KINDS
from ..booking import CANCEL_REASONS
from ..models import (
    MAX_EXTRA_BOOKINGS,
    MAX_SLOT_MINUTES,
    MIN_SLOT_MINUTES,
    Appointment,
    DoctorSchedule,
    ScheduleException,
)

SESSION_STATUSES = (
    ("open", "Open"),
    ("partly_off", "Partly off"),
    ("off", "Off"),
)
SESSION_SOURCES = (
    ("weekly", "Weekly session"),
    ("extra", "Extra session"),
)


def _clock(value) -> str:
    return f"{value:%H:%M}" if value else ""


class DoctorScheduleSerializer(serializers.ModelSerializer):
    staff_id = serializers.UUIDField(read_only=True)
    staff_name = serializers.SerializerMethodField()
    department_id = serializers.UUIDField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    facility_id = serializers.UUIDField(read_only=True)
    weekday_label = serializers.CharField(source="get_weekday_display", read_only=True)
    hours = serializers.SerializerMethodField(help_text="e.g. 09:00-13:00, on the facility's clock")

    class Meta:
        model = DoctorSchedule
        fields = [
            "id",
            "staff_id",
            "staff_name",
            "department_id",
            "department_name",
            "facility_id",
            "weekday",
            "weekday_label",
            "start_time",
            "end_time",
            "hours",
            "slot_minutes",
            "extra_bookings_allowed",
            "valid_from",
            "valid_until",
            "is_active",
            "note",
            "end_reason",
            "version",
        ]
        read_only_fields = fields

    def get_staff_name(self, schedule) -> str:
        return f"{schedule.staff.given_name} {schedule.staff.family_name}"

    def get_hours(self, schedule) -> str:
        return f"{_clock(schedule.start_time)}-{_clock(schedule.end_time)}"


class AddSessionsSerializer(serializers.Serializer):
    staff = serializers.UUIDField(help_text="The doctor")
    department = serializers.UUIDField()
    weekdays = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6),
        min_length=1,
        help_text="0 = Monday … 6 = Sunday; one session is added per weekday",
    )
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    slot_minutes = serializers.IntegerField(
        min_value=MIN_SLOT_MINUTES, max_value=MAX_SLOT_MINUTES, default=10
    )
    extra_bookings_allowed = serializers.IntegerField(
        min_value=0, max_value=MAX_EXTRA_BOOKINGS, default=0
    )
    valid_from = serializers.DateField()
    valid_until = serializers.DateField(required=False, allow_null=True, default=None)
    note = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class ChangeSessionSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    slot_minutes = serializers.IntegerField(
        min_value=MIN_SLOT_MINUTES, max_value=MAX_SLOT_MINUTES, required=False
    )
    extra_bookings_allowed = serializers.IntegerField(
        min_value=0, max_value=MAX_EXTRA_BOOKINGS, required=False
    )
    note = serializers.CharField(max_length=120, required=False, allow_blank=True)


class EndSessionSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    last_day = serializers.DateField(
        help_text="The last day it runs; before its first day withdraws it"
    )
    reason = serializers.CharField(max_length=255)


class ScheduleExceptionSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    staff_id = serializers.UUIDField(read_only=True, allow_null=True)
    staff_name = serializers.SerializerMethodField()
    facility_id = serializers.UUIDField(read_only=True)
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    department_id = serializers.UUIDField(read_only=True, allow_null=True)
    department_name = serializers.SerializerMethodField()
    hours = serializers.SerializerMethodField(help_text="Empty = the whole day")
    reason = serializers.SerializerMethodField(
        help_text="Why. A doctor's away note is shown only to people who keep the schedules"
    )

    class Meta:
        model = ScheduleException
        fields = [
            "id",
            "kind",
            "kind_label",
            "staff_id",
            "staff_name",
            "facility_id",
            "facility_name",
            "department_id",
            "department_name",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
            "hours",
            "slot_minutes",
            "extra_bookings_allowed",
            "reason",
            "status",
            "cancel_reason",
            "version",
        ]
        read_only_fields = fields

    def get_staff_name(self, item) -> str:
        return f"{item.staff.given_name} {item.staff.family_name}" if item.staff_id else ""

    def get_department_name(self, item) -> str:
        return item.department.name if item.department_id else ""

    def get_hours(self, item) -> str:
        if item.start_time is None:
            return ""
        return f"{_clock(item.start_time)}-{_clock(item.end_time)}"

    def get_reason(self, item) -> str:
        scope = self.context.get("manage_scope")
        if item.kind != ScheduleException.Kind.LEAVE or scope is None:
            return item.reason
        if scope.covers(facility_id=item.facility_id, department_id=item.department_id):
            return item.reason
        return ""  # a doctor's away note is for the people keeping the schedules


class AddExceptionSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ScheduleException.Kind.choices)
    facility = serializers.UUIDField(
        required=False, help_text="Holiday: the facility (default: the department's)"
    )
    department = serializers.UUIDField(
        required=False,
        allow_null=True,
        help_text="Leave and extra session: required. Holiday: empty = the whole facility",
    )
    staff = serializers.UUIDField(
        required=False, allow_null=True, help_text="The doctor (leave, extra session)"
    )
    start_date = serializers.DateField()
    end_date = serializers.DateField(required=False, allow_null=True, help_text="Default: one day")
    start_time = serializers.TimeField(required=False, allow_null=True, help_text="Empty = all day")
    end_time = serializers.TimeField(required=False, allow_null=True)
    slot_minutes = serializers.IntegerField(
        min_value=MIN_SLOT_MINUTES, max_value=MAX_SLOT_MINUTES, required=False, allow_null=True
    )
    extra_bookings_allowed = serializers.IntegerField(
        min_value=0, max_value=MAX_EXTRA_BOOKINGS, required=False, allow_null=True
    )
    reason = serializers.CharField(max_length=255, help_text="No medical details.")


class CancelExceptionSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    reason = serializers.CharField(max_length=255)


class OffPartSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=OFF_KINDS)
    hours = serializers.CharField(help_text="The part taken off, e.g. 11:00-13:00")
    reason = serializers.CharField()
    exception_id = serializers.UUIDField(allow_null=True)


class SlotSerializer(serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    time = serializers.CharField(help_text="Start, on the facility's clock")
    is_past = serializers.BooleanField()
    is_booked = serializers.BooleanField(help_text="A patient is booked into it")


class SessionSerializer(serializers.Serializer):
    source = serializers.ChoiceField(choices=SESSION_SOURCES)
    schedule_id = serializers.UUIDField(allow_null=True)
    exception_id = serializers.UUIDField(allow_null=True)
    staff_id = serializers.UUIDField()
    department_id = serializers.UUIDField()
    department_name = serializers.CharField()
    facility_id = serializers.UUIDField()
    day = serializers.DateField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    hours = serializers.CharField()
    slot_minutes = serializers.IntegerField()
    extra_bookings_allowed = serializers.IntegerField()
    note = serializers.CharField(allow_blank=True)
    status = serializers.ChoiceField(choices=SESSION_STATUSES)
    open_slots = serializers.IntegerField(help_text="Slots not taken off")
    booked = serializers.IntegerField(help_text="Patients booked into its slots")
    extra_booked = serializers.IntegerField(help_text="Patients booked over its slots")
    free_slots = serializers.IntegerField(help_text="Open slots nobody is booked into")
    off = OffPartSerializer(many=True)
    slots = SlotSerializer(many=True, help_text="Open slots (only for one doctor's day)")


class SessionDaySerializer(serializers.Serializer):
    day = serializers.DateField()
    leave_asked = serializers.BooleanField(
        help_text="Leave is asked for on the Leave page and not decided yet"
    )
    sessions = SessionSerializer(many=True)


class WeekDoctorSerializer(serializers.Serializer):
    staff_id = serializers.UUIDField()
    name = serializers.CharField()
    designation = serializers.CharField(allow_null=True)
    weekly = DoctorScheduleSerializer(many=True)
    days = SessionDaySerializer(many=True)


class DepartmentWeekSerializer(serializers.Serializer):
    department_id = serializers.UUIDField()
    department_name = serializers.CharField()
    facility_id = serializers.UUIDField()
    facility_name = serializers.CharField()
    start = serializers.DateField()
    days = serializers.ListField(child=serializers.DateField())
    today = serializers.DateField(help_text="Today on the facility's clock (not the browser's)")
    doctors = WeekDoctorSerializer(many=True)
    exceptions = ScheduleExceptionSerializer(many=True)
    can_manage = serializers.BooleanField()
    can_close_facility = serializers.BooleanField(
        help_text="May record a holiday for the whole facility"
    )
    details = serializers.BooleanField(help_text="Doctors' away notes are shown")


class DoctorDaySerializer(serializers.Serializer):
    staff_id = serializers.UUIDField()
    name = serializers.CharField()
    day = serializers.DateField()
    leave_asked = serializers.BooleanField()
    sessions = SessionSerializer(many=True)


class AppointmentEmailSerializer(serializers.Serializer):
    """One email to the patient about the appointment (HIMS-OPD-004), from the message log."""

    message = serializers.CharField(help_text="e.g. scheduling.appointment_reminder")
    label = serializers.CharField(help_text="e.g. Reminder")
    status = serializers.CharField(help_text="pending, sent, failed, gave_up or skipped")
    status_label = serializers.CharField()
    to = serializers.CharField(help_text="The address, masked")
    not_sent = serializers.CharField(help_text="Why it was not sent (empty when it was)")
    at = serializers.DateTimeField(help_text="When it was sent, or recorded")


class AppointmentVisitSerializer(serializers.Serializer):
    """The appointment's visit, in short (HIMS-CLIN-001)."""

    id = serializers.UUIDField()
    number = serializers.CharField()
    status = serializers.CharField(
        help_text="arrived, in_progress, finished, cancelled, entered_in_error"
    )
    status_label = serializers.CharField(source="get_status_display")
    version = serializers.IntegerField()


class AppointmentSerializer(serializers.ModelSerializer):
    """An appointment. A restricted record's name and reason are shown only to people who may
    open restricted records (HIMS-PAT-006); its MRN is shown, as an exact MRN search does.
    ``emails`` (HIMS-OPD-004) is filled on the Appointments page, the To move list and the answer
    to one appointment; elsewhere it is empty."""

    patient_id = serializers.UUIDField(read_only=True)
    patient_name = serializers.SerializerMethodField()
    patient_mrn = serializers.CharField(source="patient.mrn", read_only=True)
    patient_restricted = serializers.BooleanField(source="patient.is_restricted", read_only=True)
    staff_id = serializers.UUIDField(read_only=True)
    staff_name = serializers.SerializerMethodField()
    department_id = serializers.UUIDField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    facility_id = serializers.UUIDField(read_only=True)
    time = serializers.SerializerMethodField(help_text="e.g. 09:10, on the facility's clock")
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    source_label = serializers.CharField(source="get_source_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    cancel_reason_label = serializers.CharField(source="get_cancel_reason_display", read_only=True)
    reason = serializers.SerializerMethodField(help_text="Short reason for the visit")
    rescheduled_from_id = serializers.UUIDField(read_only=True, allow_null=True)
    rescheduled_to_id = serializers.SerializerMethodField()
    booked_by_name = serializers.CharField(
        source="booked_by.display_name", read_only=True, default=None, allow_null=True
    )
    emails = serializers.SerializerMethodField()
    visit = serializers.SerializerMethodField(
        help_text="The visit opened at check-in (HIMS-CLIN-001): id, number, status, version"
    )

    class Meta:
        model = Appointment
        fields = [
            "id",
            "patient_id",
            "patient_name",
            "patient_mrn",
            "patient_restricted",
            "staff_id",
            "staff_name",
            "department_id",
            "department_name",
            "facility_id",
            "starts_at",
            "ends_at",
            "local_date",
            "time",
            "kind",
            "kind_label",
            "source",
            "source_label",
            "status",
            "status_label",
            "reason",
            "is_extra",
            "rescheduled_from_id",
            "rescheduled_to_id",
            "booked_by_name",
            "created_at",
            "cancel_reason",
            "cancel_reason_label",
            "cancel_note",
            "cancelled_at",
            "token_number",
            "checked_in_at",
            "called_at",
            "seen_at",
            "reminded_at",
            "emails",
            "visit",
            "version",
        ]
        read_only_fields = fields

    def _hidden(self, appointment) -> bool:
        return appointment.patient.is_restricted and not self.context.get("restricted", False)

    def get_patient_name(self, appointment) -> str:
        return "Restricted record" if self._hidden(appointment) else appointment.patient.full_name

    def get_reason(self, appointment) -> str:
        return "" if self._hidden(appointment) else appointment.reason

    def get_staff_name(self, appointment) -> str:
        return f"{appointment.staff.given_name} {appointment.staff.family_name}"

    def get_time(self, appointment) -> str:
        zone = hospital_timezone(appointment.facility)
        return f"{appointment.starts_at.astimezone(zone):%H:%M}"

    @extend_schema_field(serializers.UUIDField(allow_null=True))
    def get_rescheduled_to_id(self, appointment):
        moved = getattr(appointment, "rescheduled_to", None)
        return moved.pk if moved else None

    @extend_schema_field(AppointmentVisitSerializer(allow_null=True))
    def get_visit(self, appointment):
        visit = getattr(appointment, "encounter", None)
        return AppointmentVisitSerializer(visit).data if visit is not None else None

    @extend_schema_field(AppointmentEmailSerializer(many=True))
    def get_emails(self, appointment):
        emails = self.context.get("emails", {}).get(appointment.pk, [])
        return AppointmentEmailSerializer(emails, many=True).data


class AddedExceptionSerializer(serializers.Serializer):
    exception = ScheduleExceptionSerializer()
    affected = SessionSerializer(many=True, help_text="Sessions it takes off (all or part)")
    bookings = AppointmentSerializer(
        many=True, help_text="Patients booked in the time it takes off: move or cancel them"
    )


class MyOpdWeekSerializer(serializers.Serializer):
    has_staff_record = serializers.BooleanField()
    start = serializers.DateField()
    days = SessionDaySerializer(many=True)


class BookSerializer(serializers.Serializer):
    patient = serializers.UUIDField()
    staff = serializers.UUIDField(help_text="The doctor")
    department = serializers.UUIDField()
    starts_at = serializers.DateTimeField(help_text="The slot's start (from the free slots)")
    kind = serializers.ChoiceField(choices=Appointment.Kind.choices, default="new")
    source = serializers.ChoiceField(choices=Appointment.Source.choices, default="front_desk")
    reason = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default="", help_text="Short; no history"
    )
    extra = serializers.BooleanField(
        default=False, help_text="Over the slots, into a booked slot (when the session allows it)"
    )


class RescheduleSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    starts_at = serializers.DateTimeField()
    staff = serializers.UUIDField(required=False, help_text="Another doctor (default: the same)")
    department = serializers.UUIDField(required=False, help_text="Default: the same department")
    extra = serializers.BooleanField(default=False)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class CancelAppointmentSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    reason = serializers.ChoiceField(choices=CANCEL_REASONS)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class DayDoctorSerializer(serializers.Serializer):
    staff_id = serializers.UUIDField()
    name = serializers.CharField()
    designation = serializers.CharField(allow_null=True)
    leave_asked = serializers.BooleanField()
    sessions = SessionSerializer(many=True)


class DepartmentDaySerializer(serializers.Serializer):
    department_id = serializers.UUIDField()
    department_name = serializers.CharField()
    facility_id = serializers.UUIDField()
    facility_name = serializers.CharField()
    day = serializers.DateField()
    doctors = DayDoctorSerializer(many=True)
    appointments = AppointmentSerializer(many=True)
    can_book = serializers.BooleanField(help_text="May book, move and cancel here")


class ToRebookSerializer(serializers.Serializer):
    appointment = AppointmentSerializer()
    why = serializers.CharField(help_text="Why it cannot be seen at its time")


# --- The OPD queue (HIMS-OPD-003) --------------------------------------------------------------


class WalkInSerializer(serializers.Serializer):
    patient = serializers.UUIDField()
    staff = serializers.UUIDField(help_text="The doctor")
    department = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=Appointment.Kind.choices, default="new")
    reason = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default="", help_text="Short; no history"
    )


class QueueStepSerializer(serializers.Serializer):
    version = serializers.IntegerField()


class LeftUnseenSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class CallNextSerializer(serializers.Serializer):
    department = serializers.UUIDField()
    staff = serializers.UUIDField(help_text="The doctor")


class CalledSerializer(serializers.Serializer):
    called = AppointmentSerializer(allow_null=True, help_text="Now with the doctor")
    seen = AppointmentSerializer(many=True, help_text="Were with the doctor: now seen")


class QueueSerializer(serializers.Serializer):
    department_id = serializers.UUIDField()
    department_name = serializers.CharField()
    facility_id = serializers.UUIDField()
    facility_name = serializers.CharField()
    day = serializers.DateField()
    is_today = serializers.BooleanField(help_text="Patients are checked in only today")
    doctors = DayDoctorSerializer(many=True, help_text="Doctors with a session or a patient")
    appointments = AppointmentSerializer(many=True, help_text="Waiting first, by token")
    can_manage = serializers.BooleanField(help_text="May check in, walk in and move the queue")
    can_run_visits = serializers.BooleanField(
        help_text="May start and finish visits here, as the doctor (HIMS-CLIN-001)"
    )
