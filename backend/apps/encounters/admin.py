"""Outpatient visits in the admin console (HIMS-CLIN-001; ADR-016).

Visits go through the same services as the app, so every rule applies and each step is in the
audit log. They are opened by the OPD queue (check-in, walk-in), never added here, and never
edited: start and finish are actions on the list; reopening and marking one entered in error have
their own page, which asks for the reason.
"""

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import F, Q, Value
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse

from apps.organizations.dates import hospital_time
from apps.patients import restricted
from common.admin.options import DepartmentListFilter, HimsModelAdmin, LargeTableAdminMixin
from common.exceptions import DomainError

from . import services
from .models import Encounter


class VisitReasonForm(forms.Form):
    reason = forms.CharField(max_length=255, help_text="Why. Kept in the audit log.")


@admin.register(Encounter)
class EncounterAdmin(LargeTableAdminMixin, HimsModelAdmin):
    """Visits: a large table, so counts stop at 10,000 and dates use quick filters."""

    list_display = ("arrived", "number", "patient_shown", "department", "attending", "status")
    list_select_related = ("patient", "department__facility", "attending", "facility")
    list_filter = (
        "status",
        "facility",
        ("department", DepartmentListFilter),
        ("arrived_at", admin.DateFieldListFilter),
    )
    search_fields = ("=number",)  # the search itself: get_search_results
    search_help_text = "The exact visit number or the patient's exact MRN."
    ordering = ("-arrived_at",)
    actions = ["start_selected", "finish_selected"]
    change_form_template = "admin/encounters/encounter/change_form.html"
    READ_ONLY = (
        "number",
        "patient_shown",
        "facility",
        "department",
        "attending",
        "appointment",
        "kind",
        "status",
        "complaint_shown",
        "arrived_at",
        "started_at",
        "finished_at",
        "cancelled_at",
        "cancel_reason",
        "error_reason",
        "error_at",
        "error_by",
        "created_by",
        "created_at",
        "version",
    )

    def get_queryset(self, request):
        """Whether each row's patient name is hidden from this person (a restricted record)."""
        rows = super().get_queryset(request)
        if restricted.may_see_restricted(request.user):
            return rows.annotate(hide_patient=Value(False))
        return rows.annotate(hide_patient=F("patient__is_restricted"))

    @staticmethod
    def _hidden(obj) -> bool:
        return getattr(obj, "hide_patient", obj.patient.is_restricted)

    @admin.display(description="Patient", ordering="patient__mrn")
    def patient_shown(self, obj):
        if self._hidden(obj):
            return f"{obj.patient.mrn} (restricted record)"
        return f"{obj.patient} ({obj.patient.mrn})"

    @admin.display(description="Reason for the visit")
    def complaint_shown(self, obj):
        return "" if self._hidden(obj) else obj.chief_complaint

    @admin.display(description="Arrived", ordering="arrived_at")
    def arrived(self, obj):
        return f"{hospital_time(obj.arrived_at, obj.facility):%d %b %Y %H:%M}"

    def get_search_results(self, request, queryset, search_term):
        """The exact visit number or MRN, naming the hospital: both unique indexes start with it,
        and without it PostgreSQL 17 (CI, hosting) cannot use them (HIMS-DATA-003's lesson)."""
        term = search_term.strip()
        if not term:
            return queryset, False
        from apps.organizations.selectors import get_deployment_organization
        from apps.patients.models import Patient

        organization = get_deployment_organization()
        patients = Patient.objects.filter(organization=organization, mrn=term).values("pk")
        found = queryset.filter(
            Q(organization=organization, number=term) | Q(patient_id__in=patients)
        )
        return found, False

    def has_add_permission(self, request, *args):
        return False  # opened by the OPD queue's check-in and walk-in

    def get_fields(self, request, obj=None):
        return list(self.READ_ONLY)

    def get_readonly_fields(self, request, obj=None):
        return list(self.READ_ONLY)

    def save_model(self, request, obj, form, change):
        return  # never edited: the steps are actions and pages

    def _step(self, request, queryset, service, done: str):
        for encounter in queryset:
            try:
                service(
                    actor=request.user,
                    encounter_id=encounter.pk,
                    version=encounter.version,
                    request=request,
                )
                self.message_user(request, f"{encounter.number}: {done}.")
            except DomainError as exc:
                self.message_user(request, f"{encounter.number}: {exc.detail}", messages.ERROR)

    @admin.action(description="Start selected visits (the patient is with the doctor)")
    def start_selected(self, request, queryset):
        if not self.has_change_permission(request):
            raise PermissionDenied
        self._step(request, queryset, services.start, "started")

    @admin.action(description="Finish selected visits")
    def finish_selected(self, request, queryset):
        if not self.has_change_permission(request):
            raise PermissionDenied
        self._step(request, queryset, services.finish, "finished")

    def get_urls(self):
        return [
            path(
                "<uuid:object_id>/reopen/",
                self.admin_site.admin_view(self.reopen_view),
                name="encounters_encounter_reopen",
            ),
            path(
                "<uuid:object_id>/entered-in-error/",
                self.admin_site.admin_view(self.error_view),
                name="encounters_encounter_error",
            ),
            *super().get_urls(),
        ]

    def _reason_page(self, request, object_id, *, title, service, done, help_text, opening):
        encounter = get_object_or_404(self.get_queryset(request), pk=object_id)
        if not self.has_change_permission(request, encounter):
            raise PermissionDenied
        if opening:
            try:
                restricted.opening(request.user, encounter.patient)
            except DomainError as exc:
                raise PermissionDenied(str(exc.detail)) from exc
        form = VisitReasonForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                service(
                    actor=request.user,
                    encounter_id=encounter.pk,
                    version=encounter.version,
                    reason=form.cleaned_data["reason"],
                    request=request,
                )
            except DomainError as exc:
                form.add_error(None, str(exc.detail))
            else:
                self.message_user(request, f"{encounter.number}: {done}.")
                return HttpResponseRedirect(
                    reverse("admin:encounters_encounter_change", args=[encounter.pk])
                )
        context = {
            **self.admin_site.each_context(request),
            "title": title,
            "encounter": encounter,
            "patient": self.patient_shown(encounter),
            "help_text": help_text,
            "form": form,
            "opts": self.model._meta,
        }
        return TemplateResponse(request, "admin/encounters/encounter/reason.html", context)

    def reopen_view(self, request, object_id):
        """A finished visit opened again by the doctor, the same day, with a reason."""
        return self._reason_page(
            request,
            object_id,
            title="Reopen a visit",
            service=services.reopen,
            done="reopened",
            help_text="Only a finished visit, on its day. The patient is with the doctor again.",
            opening=False,
        )

    def error_view(self, request, object_id):
        """Medical records mark a visit made for the wrong patient, or by mistake."""
        return self._reason_page(
            request,
            object_id,
            title="Mark a visit entered in error",
            service=services.mark_entered_in_error,
            done="marked entered in error",
            help_text="For a visit made for the wrong patient, or by mistake. It stays on record, "
            "struck through; nothing is deleted.",
            opening=True,
        )
