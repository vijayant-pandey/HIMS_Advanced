from rest_framework import serializers

from apps.organizations.dates import hospital_time

from ..models import Encounter


class EncounterSerializer(serializers.ModelSerializer):
    """A visit. A restricted record's name and reason are shown only to people who may open
    restricted records (HIMS-PAT-006), as on the appointments."""

    patient_id = serializers.UUIDField(read_only=True)
    patient_name = serializers.SerializerMethodField()
    patient_mrn = serializers.CharField(source="patient.mrn", read_only=True)
    facility_id = serializers.UUIDField(read_only=True)
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    attending_id = serializers.UUIDField(read_only=True)
    attending_name = serializers.SerializerMethodField()
    appointment_id = serializers.UUIDField(read_only=True, allow_null=True)
    token_number = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    chief_complaint = serializers.SerializerMethodField(help_text="Short; no detailed history")
    day = serializers.SerializerMethodField(help_text="The visit's day on the facility's clock")
    time = serializers.SerializerMethodField(help_text="When the patient arrived, e.g. 09:10")
    error_by_name = serializers.CharField(
        source="error_by.display_name", read_only=True, default=None, allow_null=True
    )

    class Meta:
        model = Encounter
        fields = [
            "id",
            "number",
            "kind",
            "kind_label",
            "status",
            "status_label",
            "patient_id",
            "patient_name",
            "patient_mrn",
            "facility_id",
            "facility_name",
            "department_id",
            "department_name",
            "attending_id",
            "attending_name",
            "appointment_id",
            "token_number",
            "chief_complaint",
            "day",
            "time",
            "arrived_at",
            "started_at",
            "finished_at",
            "cancelled_at",
            "cancel_reason",
            "error_reason",
            "error_at",
            "error_by_name",
            "version",
        ]
        read_only_fields = fields

    def _hidden(self, encounter) -> bool:
        return encounter.patient.is_restricted and not self.context.get("restricted", False)

    def get_patient_name(self, encounter) -> str:
        return "Restricted record" if self._hidden(encounter) else encounter.patient.full_name

    def get_chief_complaint(self, encounter) -> str:
        return "" if self._hidden(encounter) else encounter.chief_complaint

    def get_attending_name(self, encounter) -> str:
        return f"{encounter.attending.given_name} {encounter.attending.family_name}"

    def get_token_number(self, encounter) -> int | None:
        appointment = encounter.appointment
        return appointment.token_number if appointment else None

    def get_day(self, encounter) -> str:
        return hospital_time(encounter.arrived_at, encounter.facility).date().isoformat()

    def get_time(self, encounter) -> str:
        return f"{hospital_time(encounter.arrived_at, encounter.facility):%H:%M}"


class VisitStepSerializer(serializers.Serializer):
    version = serializers.IntegerField()


class VisitReasonSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    reason = serializers.CharField(max_length=255, help_text="Why (kept in the audit log)")
