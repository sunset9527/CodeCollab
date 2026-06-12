from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'notices', views.NotificationViewSet)

urlpatterns = router.urls