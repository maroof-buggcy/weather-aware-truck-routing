from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from trips.exceptions import NoRouteFound, ProviderError
from trips.routes import Location
from trips.serializers import TripPlanRequestSerializer, TripPlanResponseSerializer
from trips.services import trip_planner


class TripPlanView(APIView):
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


def api_exception_handler(error, context):
    if isinstance(error, NoRouteFound):
        return Response({"detail": str(error)}, status=422)
    if isinstance(error, ProviderError):
        return Response({"detail": str(error)}, status=502)
    return exception_handler(error, context)
