import { useState } from 'react';

import { ApiError, planTrip } from '@/lib/api';
import type {
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

export function useTripPlan() {
    const [plan, setPlan] = useState<TripPlanResponseDTO | null>(null);
    const [error, setError] = useState<ApiError | null>(null);
    const [isLoading, setIsLoading] = useState(false);

    async function submit(trip: TripPlanRequestDTO) {
        setIsLoading(true);
        setError(null);
        try {
            setPlan(await planTrip(trip));
        } catch (caught) {
            if (!(caught instanceof ApiError)) {
                throw caught;
            }
            setError(caught);
        } finally {
            setIsLoading(false);
        }
    }

    return { plan, error, isLoading, submit };
}
