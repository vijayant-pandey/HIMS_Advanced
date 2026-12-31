"""Outpatient visits API (HIMS-CLIN-001; P0 part 06 "/encounters/").

Seeing visits needs ``encounters.view`` for the visit's department (the chart's Visits tab);
starting, finishing and reopening them ``encounters.manage`` (doctors); marking one entered in error
``patients.records_correct`` (medical records). A restricted record (HIMS-PAT-006) is shown only to
people who may open it. Visits are opened by the OPD queue's check-in and walk-in, not here.
"""

from uuid import UUID

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.access_control.catalog import P
from apps.features.catalog import F
from apps.features.services import disabled_facility_ids
from apps.patients import restricted
from apps.patients.models import Patient
from apps.rosters.selectors import scope_filter
from common.permissions import FACILITY

from .. import services
from ..models import Encounter
from .serializers import EncounterSerializer, VisitReasonSerializer, VisitStepSerializer

LIST_LIMIT = 200


def encounter_queryset():
    return Encounter.objects.select_related(
        "patient", "facility", "department", "attending", "appointment", "error_by"
    )


class EncounterViewSet(viewsets.GenericViewSet):
    """A patient's outpatient visits, and the doctor's and medical records' steps on one."""

    serializer_class = EncounterSerializer
    pagination_class = None
    permission_scope = FACILITY
    required_permissions = {
        "list": P.ENCOUNTERS_VIEW,
        "retrieve": P.ENCOUNTERS_VIEW,
        "start": P.ENCOUNTERS_MANAGE,
        "finish": P.ENCOUNTERS_MANAGE,
        "reopen": P.ENCOUNTERS_MANAGE,
        "entered_in_error": P.PATIENTS_RECORDS_CORRECT,
    }

    def get_queryset(self):
        rows = encounter_queryset()
        if getattr(self, "swagger_fake_view", False):  # generating the API file: no database
            return rows.none()
        codename = self.required_permissions.get(self.action, P.ENCOUNTERS_VIEW)
        visible = scope_filter(self.request.user, codename)
        if visible is not None:
            rows = rows.filter(visible)
        off = disabled_facility_ids(F.OUTPATIENT, request=self.request)
        return rows.exclude(facility_id__in=off) if off else rows

    def get_permission_context(self, obj):
        return obj.facility_id, obj.department_id

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if getattr(self, "swagger_fake_view", False):
            return context
        return {**context, "restricted": restricted.may_see_restricted(self.request.user)}

    def _out(self, encounter) -> dict:
        fresh = encounter_queryset().get(pk=encounter.pk)
        return EncounterSerializer(fresh, context=self.get_serializer_context()).data

    @extend_schema(
        parameters=[OpenApiParameter("patient_id", str, required=True, description="The patient")]
    )
    def list(self, request):
        """One patient's visits, newest first (at most 200), in the departments the grant covers."""
        value = request.query_params.get("patient_id", "")
        try:
            patient = Patient.objects.filter(pk=UUID(value)).first()
        except ValueError:
            patient = None
        if patient is None:
            raise serializers.ValidationError({"patient_id": "Give the patient."})
        restricted.opening(request.user, patient)
        rows = self.get_queryset().filter(patient=patient).order_by("-arrived_at")[:LIST_LIMIT]
        return Response(
            EncounterSerializer(rows, many=True, context=self.get_serializer_context()).data
        )

    def retrieve(self, request, pk=None):
        """One visit."""
        encounter = self.get_object()
        restricted.opening(request.user, encounter.patient)
        return Response(self._out(encounter))

    def _step(self, request, service, serializer_class=VisitStepSerializer):
        encounter = self.get_object()
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        service(
            actor=request.user,
            encounter_id=encounter.pk,
            request=request,
            **serializer.validated_data,
        )
        return Response(self._out(encounter))

    @extend_schema(request=VisitStepSerializer, responses=EncounterSerializer)
    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        """The doctor starts a waiting patient's visit (the patient is now with the doctor). One
        patient at a time: refused while another visit of this doctor is in progress."""
        return self._step(request, services.start)

    @extend_schema(request=VisitStepSerializer, responses=EncounterSerializer)
    @action(detail=True, methods=["post"])
    def finish(self, request, pk=None):
        """The doctor finishes the visit (the OPD queue shows the patient seen)."""
        return self._step(request, services.finish)

    @extend_schema(request=VisitReasonSerializer, responses=EncounterSerializer)
    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        """A finished visit opened again, the same day, with a reason."""
        return self._step(request, services.reopen, VisitReasonSerializer)

    @extend_schema(request=VisitReasonSerializer, responses=EncounterSerializer)
    @action(detail=True, methods=["post"], url_path="entered-in-error")
    def entered_in_error(self, request, pk=None):
        """Medical records mark a visit made for the wrong patient, or by mistake, with the reason.
        It stays on record, struck through."""
        encounter = self.get_object()
        restricted.opening(request.user, encounter.patient)
        return self._step(request, services.mark_entered_in_error, VisitReasonSerializer)
