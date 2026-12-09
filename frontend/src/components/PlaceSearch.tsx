import { useEffect, useState } from 'react';
import Autocomplete from '@mui/material/Autocomplete';
import TextField from '@mui/material/TextField';

import { useDebounce } from '@/hooks/useDebounce';
import { ApiError, searchPlaces } from '@/lib/api';
import type { PlaceSearchResponsePlaceDTO } from '@/types/dto/trips';

const MIN_QUERY_LENGTH = 2;
const TYPING_PAUSE_MILLISECONDS = 300;

const FREIGHT_HUBS: PlaceSearchResponsePlaceDTO[] = [
    { name: 'Chicago, IL', latitude: 41.8832, longitude: -87.6324 },
    { name: 'Dallas, TX', latitude: 32.778, longitude: -96.7962 },
    { name: 'Atlanta, GA', latitude: 33.749, longitude: -84.388 },
    { name: 'Los Angeles, CA', latitude: 34.0522, longitude: -118.2437 },
    { name: 'Memphis, TN', latitude: 35.1495, longitude: -90.049 },
    { name: 'Indianapolis, IN', latitude: 39.7684, longitude: -86.1581 },
    { name: 'Kansas City, MO', latitude: 39.0997, longitude: -94.5786 },
    { name: 'Denver, CO', latitude: 39.7392, longitude: -104.9903 },
];

type PlaceSearchProps = {
    label: string;
    value: PlaceSearchResponsePlaceDTO | null;
    onChange: (place: PlaceSearchResponsePlaceDTO | null) => void;
    error?: string;
};

export function PlaceSearch({
    label,
    value,
    onChange,
    error,
}: PlaceSearchProps) {
    const [text, setText] = useState('');
    const [places, setPlaces] = useState<PlaceSearchResponsePlaceDTO[]>([]);
    const [isLoading, setIsLoading] = useState(false);
    const [searchError, setSearchError] = useState<string | null>(null);
    const query = useDebounce(text.trim(), TYPING_PAUSE_MILLISECONDS);

    useEffect(() => {
        // A picked place's name needs no search.
        if (query.length < MIN_QUERY_LENGTH || query === value?.name) {
            return;
        }
        const controller = new AbortController();

        async function search() {
            setIsLoading(true);
            try {
                setPlaces(await searchPlaces(query, controller.signal));
                setSearchError(null);
            } catch (caught) {
                if (controller.signal.aborted) {
                    return;
                }
                if (caught instanceof ApiError) {
                    setSearchError(caught.message);
                } else {
                    throw caught;
                }
            } finally {
                if (!controller.signal.aborted) {
                    setIsLoading(false);
                }
            }
        }

        search();
        return () => controller.abort();
    }, [query, value?.name]);

    let options = places;
    if (text.trim().length < MIN_QUERY_LENGTH) {
        options = FREIGHT_HUBS;
    } else if (value && !places.includes(value)) {
        options = [value, ...places];
    }

    return (
        <Autocomplete
            options={options}
            value={value}
            onChange={(_event, place) => onChange(place)}
            inputValue={text}
            onInputChange={(_event, newText) => setText(newText)}
            // TomTom already filtered; MUI's filter would hide fuzzy matches.
            filterOptions={(unfiltered) => unfiltered}
            getOptionLabel={(place) => place.name}
            getOptionKey={(place) => `${place.latitude},${place.longitude}`}
            isOptionEqualToValue={(option, selected) =>
                option.latitude === selected.latitude &&
                option.longitude === selected.longitude
            }
            loading={isLoading}
            noOptionsText="No places found"
            renderInput={(params) => (
                <TextField
                    {...params}
                    label={label}
                    placeholder="City or address"
                    required
                    error={Boolean(error || searchError)}
                    helperText={error ?? searchError ?? ' '}
                />
            )}
        />
    );
}
