import { useEffect, useState } from 'react';
import Autocomplete from '@mui/material/Autocomplete';
import TextField from '@mui/material/TextField';

import { useDebounce } from '@/hooks/useDebounce';
import { ApiError, searchPlaces } from '@/lib/api';
import type { PlaceSearchResponsePlaceDTO } from '@/types/dto/trips';

const MIN_QUERY_LENGTH = 2;
const TYPING_PAUSE_MILLISECONDS = 300;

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
        // Picking a place puts its name in the box; no need to search for it.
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
    if (value && !places.includes(value)) {
        options = [value, ...places];
    }

    return (
        <Autocomplete
            options={options}
            value={value}
            onChange={(_event, place) => onChange(place)}
            inputValue={text}
            onInputChange={(_event, newText) => setText(newText)}
            filterOptions={(unfiltered) => unfiltered}
            getOptionLabel={(place) => place.name}
            getOptionKey={(place) => `${place.latitude},${place.longitude}`}
            isOptionEqualToValue={(option, selected) =>
                option.latitude === selected.latitude &&
                option.longitude === selected.longitude
            }
            loading={isLoading}
            noOptionsText={
                text.trim().length < MIN_QUERY_LENGTH
                    ? 'Type a city or address'
                    : 'No places found'
            }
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
