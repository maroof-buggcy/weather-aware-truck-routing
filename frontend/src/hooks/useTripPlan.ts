import { useState } from 'react';

import { ApiError, planTrip } from '@/lib/api';
import type {
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

export function useTripPlan() {
    const [plan, setPlan] = useState<TripPlanResponseDTO | null>(null);
    const [plannedTrip, setPlannedTrip] = useState<TripPlanRequestDTO | null>(
        null,
    );
    const [error, setError] = useState<ApiError | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [chosenIndex, setChosenIndex] = useState<number | null>(null);

    async function submit(trip: TripPlanRequestDTO) {
        setIsLoading(true);
        setError(null);
        try {
            setPlan(await planTrip(trip));
            setPlannedTrip(trip);
            setChosenIndex(null);
        } catch (caught) {
            if (!(caught instanceof ApiError)) {
                throw caught;
            }
            setError(caught);
        } finally {
            setIsLoading(false);
        }
    }

    // Until the driver picks a route, the recommended one is shown.
    let selectedIndex = 0;
    if (chosenIndex !== null) {
        selectedIndex = chosenIndex;
    } else if (plan) {
        selectedIndex = Math.max(
            0,
            plan.routes.findIndex((route) => route.recommended),
        );
    }

    return {
        plan,
        plannedTrip,
        error,
        isLoading,
        submit,
        selectedIndex,
        selectRoute: setChosenIndex,
    };
}
