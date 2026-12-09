from django.urls import path, re_path

from trips.views import HeatmapView, PlaceSearchView, TripPlanView, unknown_endpoint

urlpatterns = [
    path("api/v1/places/", PlaceSearchView.as_view()),
    path("api/v1/trip-plans/", TripPlanView.as_view()),
    path("api/v1/heatmap/", HeatmapView.as_view()),
    re_path(r"^api/", unknown_endpoint),
]
