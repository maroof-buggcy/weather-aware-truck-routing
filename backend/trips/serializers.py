from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from trips.risk import RiskLevel
from trips.routes import simplify_path
from trips.tomtom import EMPTY_TRUCK_LBS, ROUTE_OPTIONS

# Forecasts reach ~15 days; two are kept for the drive and the heatmap.
LATEST_DEPARTURE_DAYS = 13
LEGAL_GROSS_LBS = 80_000
MAX_LOAD_LBS = LEGAL_GROSS_LBS - EMPTY_TRUCK_LBS
MAX_CHECKPOINTS_PER_ROUTE = 400
PATH_TOLERANCE_MILES = 0.0125


class LocationRequestSerializer(serializers.Serializer):
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)


class TripPlanRequestSerializer(serializers.Serializer):
    origin = LocationRequestSerializer()
    destination = LocationRequestSerializer()
    departure = serializers.DateTimeField()
    load_lbs = serializers.IntegerField(min_value=1, max_value=MAX_LOAD_LBS)
    every_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure(self, departure):
        return check_departure(departure)

    def validate(self, data):
        if data["origin"] == data["destination"]:
            raise serializers.ValidationError("Origin and destination must be different places.")
        return data


class HeatmapRequestRouteSerializer(serializers.Serializer):
    checkpoints = LocationRequestSerializer(
        many=True, min_length=2, max_length=MAX_CHECKPOINTS_PER_ROUTE
    )


class HeatmapRequestSerializer(serializers.Serializer):
    routes = HeatmapRequestRouteSerializer(many=True, min_length=1, max_length=ROUTE_OPTIONS)
    departure = serializers.DateTimeField()
    load_lbs = serializers.IntegerField(min_value=1, max_value=MAX_LOAD_LBS)

    def validate_departure(self, departure):
        return check_departure(departure)


class PlaceSearchRequestSerializer(serializers.Serializer):
    query = serializers.CharField(min_length=2, max_length=100)


class PlaceSearchResponsePlaceSerializer(serializers.Serializer):
    name = serializers.CharField()
    latitude = serializers.FloatField(source="location.latitude")
    longitude = serializers.FloatField(source="location.longitude")


class PlaceSearchResponseSerializer(serializers.Serializer):
    places = PlaceSearchResponsePlaceSerializer(many=True)


class TripPlanResponseCheckpointSerializer(serializers.Serializer):
    latitude = serializers.SerializerMethodField()
    longitude = serializers.SerializerMethodField()
    miles_from_start = serializers.SerializerMethodField()
    arrival = serializers.DateTimeField()
    level = serializers.SerializerMethodField()
    reasons = serializers.ListField(source="risk.reasons", child=serializers.CharField())
    wind_mph = serializers.FloatField(source="weather.wind_mph")
    gust_mph = serializers.FloatField(source="weather.gust_mph")
    rain_in_per_hour = serializers.FloatField(source="weather.rain_in_per_hour")
    snow_in_per_hour = serializers.FloatField(source="weather.snow_in_per_hour")

    def get_latitude(self, checkpoint):
        return round(checkpoint.location.latitude, 5)

    def get_longitude(self, checkpoint):
        return round(checkpoint.location.longitude, 5)

    def get_miles_from_start(self, checkpoint):
        return round(checkpoint.miles_from_start, 1)

    def get_level(self, checkpoint):
        return level_name(checkpoint.risk.level)


class TripPlanResponseStretchSerializer(serializers.Serializer):
    from_mile = serializers.SerializerMethodField()
    to_mile = serializers.SerializerMethodField()
    level = serializers.SerializerMethodField()

    def get_from_mile(self, stretch):
        return round(stretch.from_mile, 1)

    def get_to_mile(self, stretch):
        return round(stretch.to_mile, 1)

    def get_level(self, stretch):
        return level_name(stretch.level)


class TripPlanResponseRouteSerializer(serializers.Serializer):
    recommended = serializers.BooleanField()
    recommendation_reason = serializers.CharField(allow_null=True)
    travel_advised = serializers.BooleanField(source="risk.travel_advised")
    distance_miles = serializers.SerializerMethodField()
    duration_seconds = serializers.IntegerField(source="risk.duration_seconds")
    arrival = serializers.DateTimeField()
    miles_by_level = serializers.SerializerMethodField()
    average_risk = serializers.SerializerMethodField()
    path = serializers.SerializerMethodField()
    checkpoints = TripPlanResponseCheckpointSerializer(many=True)
    stretches = TripPlanResponseStretchSerializer(many=True)

    def get_distance_miles(self, route):
        return round(route.risk.total_miles, 1)

    def get_miles_by_level(self, route):
        miles_by_level = {}
        for level in RiskLevel:
            miles_by_level[level_name(level)] = round(route.risk.miles_at(level), 1)
        return miles_by_level

    def get_average_risk(self, route):
        return round(route.risk.average_risk, 2)

    def get_path(self, route):
        # Map libraries expect longitude first.
        path = []
        for point in simplify_path(route.points, PATH_TOLERANCE_MILES):
            path.append([round(point.longitude, 5), round(point.latitude, 5)])
        return path


class TripPlanResponseSerializer(serializers.Serializer):
    routes = TripPlanResponseRouteSerializer(many=True)


class HeatmapResponseCellSerializer(serializers.Serializer):
    latitude = serializers.FloatField(source="location.latitude")
    longitude = serializers.FloatField(source="location.longitude")
    risk_by_hour = serializers.ListField(child=serializers.IntegerField())


class HeatmapResponseSerializer(serializers.Serializer):
    hours = serializers.ListField(child=serializers.DateTimeField())
    latitude_step = serializers.FloatField()
    longitude_step = serializers.FloatField()
    cells = HeatmapResponseCellSerializer(many=True)


def check_departure(departure):
    now = timezone.now()
    if departure < now - timedelta(minutes=5):
        raise serializers.ValidationError("Departure can't be in the past.")
    if departure > now + timedelta(days=LATEST_DEPARTURE_DAYS):
        raise serializers.ValidationError(
            f"Departure must be within {LATEST_DEPARTURE_DAYS} days, "
            "while a weather forecast is available."
        )
    return departure


def level_name(level: RiskLevel) -> str:
    return level.name.lower()
