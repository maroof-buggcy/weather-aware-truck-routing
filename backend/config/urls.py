from django.urls import path

from trips.views import HeatmapView, PlaceSearchView, TripPlanView

urlpatterns = [
    path("api/v1/places/", PlaceSearchView.as_view()),
    path("api/v1/trip-plans/", TripPlanView.as_view()),
    path("api/v1/heatmap/", HeatmapView.as_view()),
]
