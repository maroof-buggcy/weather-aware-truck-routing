// Hand-written copies of the backend serializers in backend/trips/serializers.py.
// Keys match the JSON exactly.

export type RiskLevelDTO = 'low' | 'moderate' | 'high' | 'severe' | 'no_travel';

export type PlaceSearchResponsePlaceDTO = {
    name: string;
    latitude: number;
    longitude: number;
};

export type PlaceSearchResponseDTO = {
    places: PlaceSearchResponsePlaceDTO[];
};

export type TripPlanRequestLocationDTO = {
    latitude: number;
    longitude: number;
};

export type TripPlanRequestDTO = {
    origin: TripPlanRequestLocationDTO;
    destination: TripPlanRequestLocationDTO;
    departure: string;
    load_lbs: number;
    every_miles: number;
};

export type TripPlanResponseCheckpointDTO = {
    latitude: number;
    longitude: number;
    miles_from_start: number;
    arrival: string;
    level: RiskLevelDTO;
    reasons: string[];
    wind_mph: number;
    rain_in_per_hour: number;
    snow_in_per_hour: number;
};

export type TripPlanResponseRouteDTO = {
    recommended: boolean;
    travel_advised: boolean;
    distance_miles: number;
    duration_seconds: number;
    arrival: string;
    average_risk: number;
    miles_by_level: Record<RiskLevelDTO, number>;
    path: [number, number][];
    checkpoints: TripPlanResponseCheckpointDTO[];
};

export type TripPlanResponseDTO = {
    routes: TripPlanResponseRouteDTO[];
};

export type HeatmapRequestDTO = {
    south: number;
    west: number;
    north: number;
    east: number;
    departure: string;
    load_lbs: number;
};

export type HeatmapResponseCellDTO = {
    latitude: number;
    longitude: number;
    // One risk level per hour as a number: 0 is low, 4 is no travel.
    risk_by_hour: number[];
};

export type HeatmapResponseDTO = {
    hours: string[];
    cells: HeatmapResponseCellDTO[];
};
