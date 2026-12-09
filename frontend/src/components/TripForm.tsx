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
const MAX_LOAD_LBS = 80_000;
const CHECKPOINT_SPACINGS = [10, 25, 50];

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
    const [placeNotPicked, setPlaceNotPicked] = useState(false);
    const [departureLimits] = useState(() => ({
        earliest: toDateTimeInputValue(new Date()),
        latest: toDateTimeInputValue(daysFromNow(LATEST_DEPARTURE_DAYS)),
    }));

    function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!origin || !destination) {
            setPlaceNotPicked(true);
            return;
        }
        setPlaceNotPicked(false);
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

    const fieldErrors = error?.fieldErrors;
    const pickFromList = 'Pick a place from the list.';

    return (
        <Stack component="form" spacing={1} onSubmit={handleSubmit}>
            <PlaceSearch
                label="From"
                value={origin}
                onChange={setOrigin}
                error={placeNotPicked && !origin ? pickFromList : undefined}
            />
            <PlaceSearch
                label="To"
                value={destination}
                onChange={setDestination}
                error={
                    placeNotPicked && !destination ? pickFromList : undefined
                }
            />
            <TextField
                label="Departure"
                type="datetime-local"
                required
                value={departure}
                onChange={(event) => setDeparture(event.target.value)}
                error={Boolean(firstFieldError(fieldErrors, 'departure'))}
                helperText={firstFieldError(fieldErrors, 'departure') ?? ' '}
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
                type="number"
                required
                value={loadLbs}
                onChange={(event) => setLoadLbs(event.target.value)}
                error={Boolean(firstFieldError(fieldErrors, 'load_lbs'))}
                helperText={
                    firstFieldError(fieldErrors, 'load_lbs') ??
                    'Cargo only, without the truck'
                }
                slotProps={{
                    htmlInput: { min: 1, max: MAX_LOAD_LBS, step: 1 },
                }}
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
