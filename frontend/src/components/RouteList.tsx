import Alert from '@mui/material/Alert';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { RouteCard } from '@/components/RouteCard';
import type { TripPlanResponseRouteDTO } from '@/types/dto/trips';

const ROUTE_OPTIONS = 3;

type RouteListProps = {
    routes: TripPlanResponseRouteDTO[];
    destinationName: string;
    selectedIndex: number;
    onSelect: (index: number) => void;
    onPreview: (index: number | null) => void;
};

export function RouteList({
    routes,
    destinationName,
    selectedIndex,
    onSelect,
    onPreview,
}: RouteListProps) {
    let anyRouteAdvised = false;
    for (const route of routes) {
        if (route.travel_advised) {
            anyRouteAdvised = true;
            break;
        }
    }

    return (
        <Stack spacing={1.5} component="section" aria-label="Routes">
            <Typography variant="h2">Routes</Typography>
            {!anyRouteAdvised && (
                <Alert severity="warning">
                    Every route has a stretch where trucks shouldn't travel. Try
                    a later departure.
                </Alert>
            )}
            {routes.length < ROUTE_OPTIONS && (
                <Typography variant="body2" color="text.secondary">
                    Only {routes.length} truck{' '}
                    {routes.length === 1 ? 'route' : 'routes'} found for this
                    trip.
                </Typography>
            )}
            {routes.map((route, index) => (
                <RouteCard
                    key={index}
                    route={route}
                    name={`Route ${index + 1}`}
                    destinationName={destinationName}
                    isSelected={index === selectedIndex}
                    onSelect={() => onSelect(index)}
                    onPreview={(isPreviewing) =>
                        onPreview(isPreviewing ? index : null)
                    }
                />
            ))}
        </Stack>
    );
}
