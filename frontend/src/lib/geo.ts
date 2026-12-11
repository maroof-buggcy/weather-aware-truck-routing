import type {
    TripPlanResponseCheckpointDTO,
    TripPlanResponseRouteDTO,
} from '@/types/dto/trips';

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
    const checkpoints = route.checkpoints;
    const target = Math.min(
        Math.max(time.getTime(), new Date(checkpoints[0].arrival).getTime()),
        new Date(checkpoints[checkpoints.length - 1].arrival).getTime(),
    );
    for (let index = 0; index < route.stretches.length; index++) {
        const start = new Date(checkpoints[index].arrival).getTime();
        const end = new Date(checkpoints[index + 1].arrival).getTime();
        if (target < start || target > end) {
            continue;
        }

        const stretch = route.stretches[index];
        const road = route.path.slice(
            stretch.first_point,
            stretch.last_point + 1,
        );
        let share = 0;
        if (end > start) {
            share = (target - start) / (end - start);
        }
        return pointAlong(road, share);
    }
    return null;
}

// Speed is taken as steady within a stretch; flat maths is fine over its few miles.
function pointAlong(road: [number, number][], share: number): [number, number] {
    const lengths = [0];
    for (let index = 1; index < road.length; index++) {
        const [x1, y1] = road[index - 1];
        const [x2, y2] = road[index];
        lengths.push(lengths[index - 1] + Math.hypot(x2 - x1, y2 - y1));
    }

    const target = lengths[lengths.length - 1] * share;
    for (let index = 1; index < road.length; index++) {
        if (lengths[index] >= target && lengths[index] > lengths[index - 1]) {
            const part =
                (target - lengths[index - 1]) /
                (lengths[index] - lengths[index - 1]);
            const [x1, y1] = road[index - 1];
            const [x2, y2] = road[index];
            return [x1 + (x2 - x1) * part, y1 + (y2 - y1) * part];
        }
    }
    return road[road.length - 1];
}

export function labelledCheckpoints(
    route: TripPlanResponseRouteDTO,
    count: number,
): TripPlanResponseCheckpointDTO[] {
    const checkpoints = route.checkpoints;
    const last = checkpoints.length - 1;
    const step = Math.max(1, Math.ceil(last / count));

    const labelled = [];
    for (let index = step; index < last; index += step) {
        labelled.push(checkpoints[index]);
    }
    labelled.push(checkpoints[last]);
    return labelled;
}
