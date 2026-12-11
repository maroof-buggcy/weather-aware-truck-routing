import { describe, expect, it } from 'vitest';

import { timeAtHour } from '@/lib/dates';
import { boundsOfRoutes, labelledCheckpoints, positionAt } from '@/lib/geo';
import type {
    TripPlanResponseCheckpointDTO,
    TripPlanResponseRouteDTO,
} from '@/types/dto/trips';

function checkpoint(
    longitude: number,
    arrival: string,
): TripPlanResponseCheckpointDTO {
    return {
        latitude: 40,
        longitude,
        miles_from_start: 0,
        arrival,
        level: 'low',
        reasons: [],
        wind_mph: 0,
        gust_mph: 0,
        rain_in_per_hour: 0,
        snow_in_per_hour: 0,
    };
}

const route: TripPlanResponseRouteDTO = {
    recommended: true,
    recommendation_reason: null,
    travel_advised: true,
    distance_miles: 0,
    duration_seconds: 7200,
    arrival: '2026-12-10T14:00:00Z',
    miles_by_level: { low: 0, moderate: 0, high: 0, severe: 0, no_travel: 0 },
    average_risk: 0,
    path: [
        [-90, 40],
        [-89, 40],
        [-88.5, 40.5],
        [-88, 40],
    ],
    checkpoints: [
        checkpoint(-90, '2026-12-10T12:00:00Z'),
        checkpoint(-89, '2026-12-10T13:00:00Z'),
        checkpoint(-88, '2026-12-10T14:00:00Z'),
    ],
    stretches: [
        { level: 'low', first_point: 0, last_point: 1 },
        { level: 'low', first_point: 1, last_point: 3 },
    ],
};

describe('positionAt', () => {
    it('waits at the start before departure', () => {
        const before = new Date('2026-12-10T11:00:00Z');
        expect(positionAt(route, before)).toEqual([-90, 40]);
    });

    it('stays at the destination after arrival', () => {
        const after = new Date('2026-12-10T18:00:00Z');
        expect(positionAt(route, after)).toEqual([-88, 40]);
    });

    it('moves along the road between checkpoints', () => {
        const halfway = new Date('2026-12-10T12:30:00Z');
        expect(positionAt(route, halfway)).toEqual([
            expect.closeTo(-89.5),
            expect.closeTo(40),
        ]);
    });

    it('follows a bend instead of cutting across it', () => {
        const halfway = new Date('2026-12-10T13:30:00Z');
        expect(positionAt(route, halfway)).toEqual([
            expect.closeTo(-88.5),
            expect.closeTo(40.5),
        ]);
    });
});

describe('boundsOfRoutes', () => {
    it('spans every point as [west, south] and [east, north]', () => {
        expect(boundsOfRoutes([route])).toEqual([
            [-90, 40],
            [-88, 40.5],
        ]);
    });
});

describe('labelledCheckpoints', () => {
    function routeWith(count: number): TripPlanResponseRouteDTO {
        const checkpoints = [];
        for (let index = 0; index < count; index++) {
            checkpoints.push(
                checkpoint(-90 + index, `2026-12-10T${10 + index}:00:00Z`),
            );
        }
        return { ...route, checkpoints };
    }

    it('spreads the labels and always ends at the arrival', () => {
        const labelled = labelledCheckpoints(routeWith(11), 5);
        expect(labelled.map((point) => point.longitude)).toEqual([
            -88, -86, -84, -82, -80,
        ]);
    });

    it('labels only the arrival on a short trip', () => {
        const labelled = labelledCheckpoints(routeWith(2), 5);
        expect(labelled.map((point) => point.longitude)).toEqual([-89]);
    });
});

describe('timeAtHour', () => {
    it('reads fractions of an hour from the first forecast hour', () => {
        const hours = ['2026-12-10T12:00:00Z', '2026-12-10T13:00:00Z'];
        expect(timeAtHour(hours, 1.5).toISOString()).toBe(
            '2026-12-10T13:30:00.000Z',
        );
    });
});
