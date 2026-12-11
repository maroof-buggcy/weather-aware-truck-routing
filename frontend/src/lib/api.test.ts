import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError, fetchHeatmap, planTrip } from '@/lib/api';
import type { TripPlanRequestDTO } from '@/types/dto/trips';

const trip: TripPlanRequestDTO = {
    origin: { latitude: 39.74, longitude: -104.99 },
    destination: { latitude: 41.88, longitude: -87.63 },
    departure: '2026-12-10T12:00:00Z',
    load_lbs: 30_000,
    every_miles: 25,
};

function answer(status: number, body: unknown, headers = {}) {
    vi.stubGlobal(
        'fetch',
        vi.fn(async () => Response.json(body, { status, headers })),
    );
}

async function errorFrom(promise: Promise<unknown>): Promise<ApiError> {
    try {
        await promise;
    } catch (error) {
        if (error instanceof ApiError) {
            return error;
        }
        throw error;
    }
    throw new Error('Expected the request to fail');
}

afterEach(() => {
    vi.unstubAllGlobals();
});

describe('planTrip', () => {
    it('returns routes the page can read', async () => {
        const body = {
            routes: [
                {
                    distance_miles: 1006,
                    average_risk: 0.17,
                    path: [],
                    checkpoints: [],
                    stretches: [],
                },
            ],
        };
        answer(200, body);
        await expect(
            planTrip(trip, new AbortController().signal),
        ).resolves.toEqual(body);
    });

    it('refuses an answer in an unexpected shape', async () => {
        answer(200, { routes: [{ distance_miles: '1006' }] });
        const error = await errorFrom(
            planTrip(trip, new AbortController().signal),
        );
        expect(error.message).toMatch(/cannot read/);
    });

    it('keeps field errors so the form can mark each field', async () => {
        answer(400, { load_lbs: ['Ensure this value is less than 45000.'] });
        const error = await errorFrom(
            planTrip(trip, new AbortController().signal),
        );
        expect(error.status).toBe(400);
        expect(error.message).toBe('Please fix the highlighted fields.');
        expect(error.fieldErrors.load_lbs).toEqual([
            'Ensure this value is less than 45000.',
        ]);
    });

    it('reads the detail and Retry-After of a busy service', async () => {
        answer(
            503,
            { detail: 'The weather service is busy. Try again in a minute.' },
            { 'Retry-After': '60' },
        );
        const error = await errorFrom(
            planTrip(trip, new AbortController().signal),
        );
        expect(error.status).toBe(503);
        expect(error.message).toBe(
            'The weather service is busy. Try again in a minute.',
        );
        expect(error.retryAfterSeconds).toBe(60);
    });

    it('explains a server that cannot be reached', async () => {
        vi.stubGlobal(
            'fetch',
            vi.fn(async () => {
                throw new TypeError('Failed to fetch');
            }),
        );
        const error = await errorFrom(
            planTrip(trip, new AbortController().signal),
        );
        expect(error.status).toBe(0);
        expect(error.message).toMatch(/Could not reach the server/);
    });
});

describe('fetchHeatmap', () => {
    it('gives a plain message when a proxy answers with HTML', async () => {
        vi.stubGlobal(
            'fetch',
            vi.fn(
                async () =>
                    new Response('<h1>Bad gateway</h1>', { status: 502 }),
            ),
        );
        const error = await errorFrom(
            fetchHeatmap(
                { routes: [], departure: trip.departure, load_lbs: 30_000 },
                new AbortController().signal,
            ),
        );
        expect(error.message).toBe('Something went wrong. Try again.');
    });
});
