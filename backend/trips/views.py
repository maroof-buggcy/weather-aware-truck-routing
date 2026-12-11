import logging
import math

from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from trips.exceptions import BeyondForecast, NoRouteFound, ProviderError, WeatherServiceBusy
from trips.heatmap import build_heatmap
from trips.routes import Location
from trips.serializers import (
    HeatmapRequestSerializer,
    HeatmapResponseSerializer,
    PlaceSearchRequestSerializer,
    PlaceSearchResponseSerializer,
    TripPlanRequestSerializer,
    TripPlanResponseSerializer,
)
from trips.services import place_search, trip_planner, weather_provider

logger = logging.getLogger(__name__)


@method_decorator(never_cache, name="dispatch")
class PlaceSearchView(APIView):
    throttle_scope = "places"

    def get(self, request):
        serializer = PlaceSearchRequestSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        places = place_search().search(serializer.validated_data["query"])
        return Response(PlaceSearchResponseSerializer({"places": places}).data)


class CountsValidRequestsOnly(APIView):
    # Rejected input shouldn't use up the hour, so these views throttle after validating.
    def check_throttles(self, request):
        pass

    def throttle(self, request):
        super().check_throttles(request)


@method_decorator(never_cache, name="dispatch")
class TripPlanView(CountsValidRequestsOnly):
    throttle_scope = "planning"

    def post(self, request):
        serializer = TripPlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.throttle(request)
        data = serializer.validated_data

        routes = trip_planner().plan(
            origin=Location(**data["origin"]),
            destination=Location(**data["destination"]),
            departure=data["departure"],
            load_lbs=data["load_lbs"],
            every_miles=data["every_miles"],
        )
        return Response(TripPlanResponseSerializer({"routes": routes}).data)


@method_decorator(never_cache, name="dispatch")
class HeatmapView(CountsValidRequestsOnly):
    throttle_scope = "heatmap"

    def post(self, request):
        serializer = HeatmapRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.throttle(request)
        data = serializer.validated_data

        routes = []
        for route in data["routes"]:
            checkpoints = []
            for checkpoint in route["checkpoints"]:
                checkpoints.append(Location(**checkpoint))
            routes.append(checkpoints)

        heatmap = build_heatmap(
            weather_provider(),
            routes=routes,
            departure=data["departure"],
            load_lbs=data["load_lbs"],
        )
        return Response(HeatmapResponseSerializer(heatmap).data)


def api_exception_handler(error, context):
    if isinstance(error, WeatherServiceBusy):
        headers = {}
        if error.retry_after_seconds:
            headers["Retry-After"] = str(error.retry_after_seconds)
        return Response({"detail": str(error)}, status=503, headers=headers)
    if isinstance(error, (NoRouteFound, BeyondForecast)):
        return Response({"detail": str(error)}, status=422)
    if isinstance(error, ProviderError):
        return Response({"detail": str(error)}, status=502)

    response = exception_handler(error, context)
    if isinstance(error, Throttled) and error.wait:
        minutes = math.ceil(error.wait / 60)
        unit = "minute" if minutes == 1 else "minutes"
        response.data = {
            "detail": f"Too many requests from this address. Try again in {minutes} {unit}."
        }
    if response is None:
        logger.exception("Unexpected error in %s", context["view"].__class__.__name__)
        return Response({"detail": "Something went wrong on our side. Try again."}, status=500)
    return response


@never_cache
def unknown_endpoint(request):
    return JsonResponse({"detail": "Not found."}, status=404)
