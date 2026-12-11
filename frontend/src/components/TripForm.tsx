import { useState, type FormEvent } from 'react';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import MenuItem from '@mui/material/MenuItem';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';

import { PlaceSearch } from '@/components/PlaceSearch';
import { type ApiError, firstFieldError } from '@/lib/api';
import { daysFromNow, nextFullHour, toDateTimeInputValue } from '@/lib/dates';
import type {
    PlaceSearchResponsePlaceDTO,
    TripPlanRequestDTO,
} from '@/types/dto/trips';

// Must match the backend serializers.
const LATEST_DEPARTURE_DAYS = 13;
const MAX_LOAD_LBS = 45_000;
const CHECKPOINT_SPACINGS = [10, 25, 50];
const PICK_FROM_LIST = 'Pick a place from the list.';

type DepartureLimits = {
    earliest: string;
    latest: string;
};

type TripFormProps = {
    isLoading: boolean;
    error: ApiError | null;
    onSubmit: (trip: TripPlanRequestDTO, destinationName: string) => void;
};

export function TripForm({ isLoading, error, onSubmit }: TripFormProps) {
    const [origin, setOrigin] = useState<PlaceSearchResponsePlaceDTO | null>(
        null,
    );
    const [destination, setDestination] =
        useState<PlaceSearchResponsePlaceDTO | null>(null);
    const [departure, setDeparture] = useState(() =>
        toDateTimeInputValue(nextFullHour()),
    );
    const [loadLbs, setLoadLbs] = useState('30000');
    const [everyMiles, setEveryMiles] = useState(25);
    const [triedToSubmit, setTriedToSubmit] = useState(false);
    const [departureLimits, setDepartureLimits] = useState(
        departureLimitsFromNow,
    );

    function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setTriedToSubmit(true);
        const currentLimits = departureLimitsFromNow();
        setDepartureLimits(currentLimits);
        if (
            !origin ||
            !destination ||
            checkLoad(loadLbs) ||
            checkDeparture(departure, currentLimits)
        ) {
            return;
        }
        onSubmit(
            {
                origin: {
                    latitude: origin.latitude,
                    longitude: origin.longitude,
                },
                destination: {
                    latitude: destination.latitude,
                    longitude: destination.longitude,
                },
                departure: new Date(departure).toISOString(),
                load_lbs: Number(loadLbs),
                every_miles: everyMiles,
            },
            destination.name,
        );
    }

    const serverErrors = error?.fieldErrors;
    const errors = {
        origin: triedToSubmit && !origin ? PICK_FROM_LIST : undefined,
        destination: triedToSubmit && !destination ? PICK_FROM_LIST : undefined,
        departure:
            checkDeparture(departure, departureLimits) ??
            firstFieldError(serverErrors, 'departure'),
        load: checkLoad(loadLbs) ?? firstFieldError(serverErrors, 'load_lbs'),
    };

    return (
        <Stack component="form" spacing={1} onSubmit={handleSubmit}>
            <PlaceSearch
                label="From"
                value={origin}
                onChange={setOrigin}
                error={errors.origin}
            />
            <PlaceSearch
                label="To"
                value={destination}
                onChange={setDestination}
                error={errors.destination}
            />
            <TextField
                label="Departure"
                type="datetime-local"
                required
                value={departure}
                onChange={(event) => setDeparture(event.target.value)}
                error={Boolean(errors.departure)}
                helperText={errors.departure ?? ' '}
                slotProps={{
                    inputLabel: { shrink: true },
                    htmlInput: {
                        min: departureLimits.earliest,
                        max: departureLimits.latest,
                    },
                }}
            />
            <TextField
                label="Load weight (lb)"
                required
                value={loadLbs}
                onChange={(event) =>
                    setLoadLbs(event.target.value.replace(/[^0-9]/g, ''))
                }
                error={Boolean(errors.load)}
                helperText={errors.load ?? 'Cargo only, without the truck'}
                slotProps={{ htmlInput: { inputMode: 'numeric' } }}
            />
            <TextField
                select
                label="Check weather every"
                value={everyMiles}
                onChange={(event) => setEveryMiles(Number(event.target.value))}
                helperText=" "
            >
                {CHECKPOINT_SPACINGS.map((miles) => (
                    <MenuItem key={miles} value={miles}>
                        {miles} miles
                    </MenuItem>
                ))}
            </TextField>

            {error && <Alert severity="error">{error.message}</Alert>}

            <Button
                type="submit"
                variant="contained"
                size="large"
                loading={isLoading}
            >
                Plan routes
            </Button>
        </Stack>
    );
}

function departureLimitsFromNow(): DepartureLimits {
    return {
        earliest: toDateTimeInputValue(new Date()),
        latest: toDateTimeInputValue(daysFromNow(LATEST_DEPARTURE_DAYS)),
    };
}

function checkLoad(loadLbs: string): string | undefined {
    const pounds = Number(loadLbs);
    if (loadLbs === '' || pounds < 1 || pounds > MAX_LOAD_LBS) {
        return `Enter a load from 1 to ${MAX_LOAD_LBS.toLocaleString('en-US')} lb.`;
    }
    return undefined;
}

function checkDeparture(
    departure: string,
    limits: DepartureLimits,
): string | undefined {
    if (departure < limits.earliest || departure > limits.latest) {
        return `Pick a time from now to ${LATEST_DEPARTURE_DAYS} days ahead.`;
    }
    return undefined;
}
