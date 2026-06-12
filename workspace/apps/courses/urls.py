from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'semesters', views.SemesterViewSet)
router.register(r'courses', views.CourseViewSet)
router.register(r'assignments', views.TeachingAssignmentViewSet)

urlpatterns = router.urls