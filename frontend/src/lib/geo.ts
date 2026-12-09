import type { TripPlanResponseRouteDTO } from '@/types/dto/trips';

export function boundsOfRoutes(
    routes: TripPlanResponseRouteDTO[],
): [[number, number], [number, number]] {
    let south = Infinity;
    let west = Infinity;
    let north = -Infinity;
    let east = -Infinity;
    for (const route of routes) {
        for (const [longitude, latitude] of route.path) {
            west = Math.min(west, longitude);
            east = Math.max(east, longitude);
            south = Math.min(south, latitude);
            north = Math.max(north, latitude);
        }
    }
    return [
        [west, south],
        [east, north],
    ];
}
