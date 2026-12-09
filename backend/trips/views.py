from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from trips.exceptions import NoRouteFound, ProviderError, WeatherServiceBusy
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


class PlaceSearchView(APIView):
    throttle_scope = "places"

    def get(self, request):
        serializer = PlaceSearchRequestSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        places = place_search().search(serializer.validated_data["query"])
        return Response(PlaceSearchResponseSerializer({"places": places}).data)


class TripPlanView(APIView):
    throttle_scope = "planning"

    def post(self, request):
        serializer = TripPlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        routes = trip_planner().plan(
            origin=Location(**data["origin"]),
            destination=Location(**data["destination"]),
            departure=data["departure"],
            load_lbs=data["load_lbs"],
            every_miles=data["every_miles"],
        )
        return Response(TripPlanResponseSerializer({"routes": routes}).data)


class HeatmapView(APIView):
    throttle_scope = "planning"

    def post(self, request):
        serializer = HeatmapRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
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
        return Response({"detail": str(error)}, status=503, headers={"Retry-After": "60"})
    if isinstance(error, NoRouteFound):
        return Response({"detail": str(error)}, status=422)
    if isinstance(error, ProviderError):
        return Response({"detail": str(error)}, status=502)
    return exception_handler(error, context)


@api_view(["GET", "POST"])
def unknown_endpoint(request):
    return Response({"detail": "Not found."}, status=404)
