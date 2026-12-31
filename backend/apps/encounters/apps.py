from django.apps import AppConfig


class EncountersConfig(AppConfig):
    name = "apps.encounters"
    label = "encounters"
    verbose_name = "Outpatient visits"
    default_auto_field = "django.db.models.BigAutoField"
