import type {
    HeatmapRequestDTO,
    HeatmapResponseDTO,
    PlaceSearchResponsePlaceDTO,
    PlaceSearchResponseDTO,
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

export type FieldErrors = Record<string, unknown>;

export class ApiError extends Error {
    status: number;
    fieldErrors: FieldErrors;
    retryAfterSeconds: number | null;

    constructor(
        status: number,
        message: string,
        fieldErrors: FieldErrors,
        retryAfterSeconds: number | null,
    ) {
        super(message);
        this.status = status;
        this.fieldErrors = fieldErrors;
        this.retryAfterSeconds = retryAfterSeconds;
    }
}

export async function searchPlaces(
    query: string,
    signal: AbortSignal,
): Promise<PlaceSearchResponsePlaceDTO[]> {
    const params = new URLSearchParams({ query });
    const body = await request(
        `places/?${params}`,
        { signal },
        isPlaceSearchResponse,
    );
    return body.places;
}

export function planTrip(
    trip: TripPlanRequestDTO,
    signal: AbortSignal,
): Promise<TripPlanResponseDTO> {
    return request('trip-plans/', postJson(trip, signal), isTripPlanResponse);
}

export function fetchHeatmap(
    corridor: HeatmapRequestDTO,
    signal: AbortSignal,
): Promise<HeatmapResponseDTO> {
    return request('heatmap/', postJson(corridor, signal), isHeatmapResponse);
}

export function firstFieldError(
    errors: FieldErrors | undefined,
    field: string,
): string | undefined {
    const messages = errors?.[field];
    if (Array.isArray(messages) && typeof messages[0] === 'string') {
        return messages[0];
    }
    return undefined;
}

function postJson(body: unknown, signal: AbortSignal): RequestInit {
    return {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal,
    };
}

async function request<T>(
    path: string,
    options: RequestInit,
    isExpected: (value: unknown) => value is T,
): Promise<T> {
    let response: Response;
    try {
        response = await fetch(`/api/v1/${path}`, options);
    } catch (error) {
        if (options.signal?.aborted) {
            throw error;
        }
        throw new ApiError(
            0,
            'Could not reach the server. Try again.',
            {},
            null,
        );
    }

    let body: unknown = null;
    try {
        body = await response.json();
    } catch {
        // An error page from a proxy is HTML, not JSON.
    }

    if (!response.ok) {
        throw readError(response, body);
    }
    if (!isExpected(body)) {
        throw new ApiError(
            response.status,
            'The server sent an answer this page cannot read. Try again.',
            {},
            null,
        );
    }
    return body;
}

function readError(response: Response, body: unknown): ApiError {
    const retryAfterSeconds = readRetryAfter(response);
    if (!isObject(body)) {
        return new ApiError(
            response.status,
            'Something went wrong. Try again.',
            {},
            retryAfterSeconds,
        );
    }
    if (typeof body.detail === 'string') {
        return new ApiError(
            response.status,
            body.detail,
            {},
            retryAfterSeconds,
        );
    }

    const message =
        firstFieldError(body, 'non_field_errors') ??
        'Please fix the highlighted fields.';
    return new ApiError(response.status, message, body, retryAfterSeconds);
}

function readRetryAfter(response: Response): number | null {
    const seconds = Number(response.headers.get('Retry-After'));
    if (Number.isInteger(seconds) && seconds > 0) {
        return seconds;
    }
    return null;
}

// Top-level shape only: the API and this page ship together.
function isObject(value: unknown): value is Record<string, unknown> {
    return typeof value === 'object' && value !== null;
}

function isPlaceSearchResponse(
    value: unknown,
): value is PlaceSearchResponseDTO {
    return isObject(value) && Array.isArray(value.places);
}

function isTripPlanResponse(value: unknown): value is TripPlanResponseDTO {
    if (!isObject(value) || !Array.isArray(value.routes)) {
        return false;
    }
    for (const route of value.routes) {
        if (
            !isObject(route) ||
            typeof route.distance_miles !== 'number' ||
            typeof route.average_risk !== 'number' ||
            !Array.isArray(route.path) ||
            !Array.isArray(route.checkpoints) ||
            !Array.isArray(route.stretches)
        ) {
            return false;
        }
    }
    return true;
}

function isHeatmapResponse(value: unknown): value is HeatmapResponseDTO {
    return (
        isObject(value) &&
        Array.isArray(value.hours) &&
        Array.isArray(value.cells) &&
        typeof value.latitude_step === 'number' &&
        typeof value.longitude_step === 'number'
    );
}
