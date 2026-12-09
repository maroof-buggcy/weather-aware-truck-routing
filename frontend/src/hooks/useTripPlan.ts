import { useRef, useState } from 'react';

import { ApiError, planTrip } from '@/lib/api';
import type {
    TripPlanRequestDTO,
    TripPlanResponseDTO,
} from '@/types/dto/trips';

export function useTripPlan() {
    const [plan, setPlan] = useState<TripPlanResponseDTO | null>(null);
    const [error, setError] = useState<ApiError | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [chosenIndex, setChosenIndex] = useState<number | null>(null);
    const [destinationName, setDestinationName] = useState('');
    const lastRequest = useRef<AbortController | null>(null);

    async function planRoutes(
        trip: TripPlanRequestDTO,
        destination: string,
    ): Promise<TripPlanResponseDTO | null> {
        lastRequest.current?.abort();
        const controller = new AbortController();
        lastRequest.current = controller;

        setIsLoading(true);
        setError(null);
        try {
            const newPlan = await planTrip(trip, controller.signal);
            setPlan(newPlan);
            setDestinationName(destination);
            setChosenIndex(null);
            return newPlan;
        } catch (caught) {
            if (controller.signal.aborted) {
                return null;
            }
            if (!(caught instanceof ApiError)) {
                throw caught;
            }
            setError(caught);
            return null;
        } finally {
            if (!controller.signal.aborted) {
                setIsLoading(false);
            }
        }
    }

    let selectedIndex = 0;
    if (chosenIndex !== null) {
        selectedIndex = chosenIndex;
    } else if (plan) {
        for (let index = 0; index < plan.routes.length; index++) {
            if (plan.routes[index].recommended) {
                selectedIndex = index;
                break;
            }
        }
    }

    return {
        plan,
        destinationName,
        error,
        isLoading,
        planRoutes,
        selectedIndex,
        selectRoute: setChosenIndex,
    };
}
