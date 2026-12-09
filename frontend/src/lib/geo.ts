import type { TripPlanResponseRouteDTO } from '@/types/dto/trips';

export type Bounds = {
    south: number;
    west: number;
    north: number;
    east: number;
};

export function boundsOfRoutes(
    routes: TripPlanResponseRouteDTO[],
): [[number, number], [number, number]] {
    const bounds = areaOfRoutes(routes);
    return [
        [bounds.west, bounds.south],
        [bounds.east, bounds.north],
    ];
}

export function areaOfRoutes(routes: TripPlanResponseRouteDTO[]): Bounds {
    const bounds = {
        south: Infinity,
        west: Infinity,
        north: -Infinity,
        east: -Infinity,
    };
    for (const route of routes) {
        for (const [longitude, latitude] of route.path) {
            bounds.west = Math.min(bounds.west, longitude);
            bounds.east = Math.max(bounds.east, longitude);
            bounds.south = Math.min(bounds.south, latitude);
            bounds.north = Math.max(bounds.north, latitude);
        }
    }
    return bounds;
}
