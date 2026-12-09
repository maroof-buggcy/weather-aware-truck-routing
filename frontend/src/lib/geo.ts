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

export function positionAt(
    route: TripPlanResponseRouteDTO,
    time: Date,
): [number, number] | null {
    const target = time.getTime();
    const checkpoints = route.checkpoints;
    for (let index = 1; index < checkpoints.length; index++) {
        const before = checkpoints[index - 1];
        const after = checkpoints[index];
        const start = new Date(before.arrival).getTime();
        const end = new Date(after.arrival).getTime();
        if (target < start || target > end) {
            continue;
        }

        let share = 0;
        if (end > start) {
            share = (target - start) / (end - start);
        }
        return [
            before.longitude + (after.longitude - before.longitude) * share,
            before.latitude + (after.latitude - before.latitude) * share,
        ];
    }
    return null;
}
