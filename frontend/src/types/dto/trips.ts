export type RiskLevelDTO = 'low' | 'moderate' | 'high' | 'severe' | 'no_travel';

export type PlaceSearchResponsePlaceDTO = {
    name: string;
    latitude: number;
    longitude: number;
};

export type PlaceSearchResponseDTO = {
    places: PlaceSearchResponsePlaceDTO[];
};

export type LocationRequestDTO = {
    latitude: number;
    longitude: number;
};

export type TripPlanRequestDTO = {
    origin: LocationRequestDTO;
    destination: LocationRequestDTO;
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
    gust_mph: number;
    rain_in_per_hour: number;
    snow_in_per_hour: number;
};

// A stretch runs from path[first_point] to path[last_point].
export type TripPlanResponseStretchDTO = {
    level: RiskLevelDTO;
    first_point: number;
    last_point: number;
};

export type TripPlanResponseRouteDTO = {
    recommended: boolean;
    recommendation_reason: string | null;
    travel_advised: boolean;
    distance_miles: number;
    duration_seconds: number;
    arrival: string;
    miles_by_level: Record<RiskLevelDTO, number>;
    // Per mile, from 0 (low) to 4 (no travel).
    average_risk: number;
    path: [number, number][];
    checkpoints: TripPlanResponseCheckpointDTO[];
    stretches: TripPlanResponseStretchDTO[];
};

export type TripPlanResponseDTO = {
    routes: TripPlanResponseRouteDTO[];
};

export type HeatmapRequestRouteDTO = {
    checkpoints: LocationRequestDTO[];
};

export type HeatmapRequestDTO = {
    routes: HeatmapRequestRouteDTO[];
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
    latitude_step: number;
    longitude_step: number;
    cells: HeatmapResponseCellDTO[];
};
