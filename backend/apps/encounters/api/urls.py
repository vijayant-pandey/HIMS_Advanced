from rest_framework.routers import SimpleRouter

from .views import EncounterViewSet

router = SimpleRouter()
router.register("encounters", EncounterViewSet, basename="encounter")

urlpatterns = router.urls
