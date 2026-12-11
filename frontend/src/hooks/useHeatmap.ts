import { useRef, useState } from 'react';

import { ApiError, fetchHeatmap } from '@/lib/api';
import type {
    HeatmapRequestRouteDTO,
    HeatmapResponseDTO,
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

export function useHeatmap() {
    const [heatmap, setHeatmap] = useState<HeatmapResponseDTO | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const lastRequest = useRef<AbortController | null>(null);
    const retryTimer = useRef<number | undefined>(undefined);

    async function loadHeatmap(
        plan: TripPlanResponseDTO,
        trip: TripPlanRequestDTO,
        isRetry = false,
    ) {
        window.clearTimeout(retryTimer.current);
        lastRequest.current?.abort();
        const controller = new AbortController();
        lastRequest.current = controller;

        setHeatmap(null);
        setError(null);
        setIsLoading(true);
        try {
            const routes: HeatmapRequestRouteDTO[] = [];
            for (const route of plan.routes) {
                const checkpoints = [];
                for (const checkpoint of route.checkpoints) {
                    checkpoints.push({
                        latitude: checkpoint.latitude,
                        longitude: checkpoint.longitude,
                    });
                }
                routes.push({ checkpoints });
            }
            const result = await fetchHeatmap(
                { routes, departure: trip.departure, load_lbs: trip.load_lbs },
                controller.signal,
            );
            setHeatmap(result);
        } catch (caught) {
            if (controller.signal.aborted) {
                return;
            }
            if (!(caught instanceof ApiError)) {
                throw caught;
            }
            const seconds = caught.retryAfterSeconds;
            if (caught.status === 503 && seconds && !isRetry) {
                setError(
                    `The weather service is busy. Trying again in ${seconds} ${seconds === 1 ? 'second' : 'seconds'}…`,
                );
                retryTimer.current = window.setTimeout(
                    () => loadHeatmap(plan, trip, true),
                    seconds * 1000,
                );
                return;
            }
            setError(caught.message);
        } finally {
            if (!controller.signal.aborted) {
                setIsLoading(false);
            }
        }
    }

    return { heatmap, error, isLoading, loadHeatmap };
}
