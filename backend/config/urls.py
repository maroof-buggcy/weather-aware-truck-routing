from django.urls import path

from trips.views import TripPlanView

urlpatterns = [
    path("api/v1/trip-plans/", TripPlanView.as_view()),
]
