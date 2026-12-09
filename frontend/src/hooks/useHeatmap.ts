import { useEffect, useState } from 'react';

import { ApiError, fetchHeatmap } from '@/lib/api';
import { areaOfRoutes } from '@/lib/geo';
import type {
    HeatmapResponseDTO,
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

// The heatmap loads after the routes, so the routes show up without waiting.
export function useHeatmap(
    plan: TripPlanResponseDTO | null,
    trip: TripPlanRequestDTO | null,
) {
    const [heatmap, setHeatmap] = useState<HeatmapResponseDTO | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [isLoading, setIsLoading] = useState(false);

    useEffect(() => {
        if (!plan || !trip) {
            return;
        }
        const controller = new AbortController();

        async function load(
            loadedPlan: TripPlanResponseDTO,
            loadedTrip: TripPlanRequestDTO,
        ) {
            setIsLoading(true);
            setHeatmap(null);
            setError(null);
            try {
                const area = areaOfRoutes(loadedPlan.routes);
                setHeatmap(
                    await fetchHeatmap(
                        {
                            ...area,
                            departure: loadedTrip.departure,
                            load_lbs: loadedTrip.load_lbs,
                        },
                        controller.signal,
                    ),
                );
            } catch (caught) {
                if (controller.signal.aborted) {
                    return;
                }
                if (!(caught instanceof ApiError)) {
                    throw caught;
                }
                setError(caught.message);
            } finally {
                if (!controller.signal.aborted) {
                    setIsLoading(false);
                }
            }
        }

        load(plan, trip);
        return () => controller.abort();
    }, [plan, trip]);

    return { heatmap, error, isLoading };
}
