from django.urls import re_path

from trips.views import HeatmapView, PlaceSearchView, TripPlanView, unknown_endpoint

urlpatterns = [
    re_path(r"^api/v1/places/?$", PlaceSearchView.as_view()),
    re_path(r"^api/v1/trip-plans/?$", TripPlanView.as_view()),
    re_path(r"^api/v1/heatmap/?$", HeatmapView.as_view()),
    re_path(r"^api/", unknown_endpoint),
]
