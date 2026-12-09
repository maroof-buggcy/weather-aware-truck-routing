import type {
    HeatmapRequestDTO,
    HeatmapResponseDTO,
    PlaceSearchResponsePlaceDTO,
    PlaceSearchResponseDTO,
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

// Django REST framework sends field errors as { field: ["message"] }.
export type FieldErrors = Record<string, unknown>;

export class ApiError extends Error {
    status: number;
    fieldErrors: FieldErrors;

    constructor(status: number, message: string, fieldErrors: FieldErrors) {
        super(message);
        this.status = status;
        this.fieldErrors = fieldErrors;
    }
}

export async function searchPlaces(
    query: string,
    signal: AbortSignal,
): Promise<PlaceSearchResponsePlaceDTO[]> {
    const params = new URLSearchParams({ query });
    const body = await request<PlaceSearchResponseDTO>(`places/?${params}`, {
        signal,
    });
    return body.places;
}

export function planTrip(
    trip: TripPlanRequestDTO,
): Promise<TripPlanResponseDTO> {
    return request<TripPlanResponseDTO>('trip-plans/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(trip),
    });
}

export function fetchHeatmap(
    area: HeatmapRequestDTO,
    signal: AbortSignal,
): Promise<HeatmapResponseDTO> {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(area)) {
        params.set(key, String(value));
    }
    return request<HeatmapResponseDTO>(`heatmap/?${params}`, { signal });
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

async function request<T>(path: string, options: RequestInit): Promise<T> {
    let response: Response;
    try {
        response = await fetch(`/api/v1/${path}`, options);
    } catch (error) {
        if (options.signal?.aborted) {
            throw error;
        }
        throw new ApiError(0, 'Could not reach the server. Try again.', {});
    }

    let body = null;
    try {
        body = await response.json();
    } catch {
        // An error page from a proxy is HTML, not JSON.
    }

    if (!response.ok) {
        throw readError(response.status, body);
    }
    return body as T;
}

function readError(status: number, body: unknown): ApiError {
    if (body === null || typeof body !== 'object') {
        return new ApiError(status, 'Something went wrong. Try again.', {});
    }

    const fields = body as FieldErrors;
    if (typeof fields.detail === 'string') {
        return new ApiError(status, fields.detail, {});
    }

    const message =
        firstFieldError(fields, 'non_field_errors') ??
        'Please fix the highlighted fields.';
    return new ApiError(status, message, fields);
}
