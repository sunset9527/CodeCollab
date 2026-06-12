from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'departments', views.DepartmentViewSet)
router.register(r'majors', views.MajorViewSet)
router.register(r'classes', views.ClassViewSet)
router.register(r'students', views.StudentViewSet)

urlpatterns = router.urls