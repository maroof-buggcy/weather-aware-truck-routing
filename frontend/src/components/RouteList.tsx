import Alert from '@mui/material/Alert';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { RouteCard } from '@/components/RouteCard';
import type { TripPlanResponseRouteDTO } from '@/types/dto/trips';

type RouteListProps = {
    routes: TripPlanResponseRouteDTO[];
    selectedIndex: number;
    onSelect: (index: number) => void;
};

export function RouteList({ routes, selectedIndex, onSelect }: RouteListProps) {
    let anyRouteAdvised = false;
    for (const route of routes) {
        if (route.travel_advised) {
            anyRouteAdvised = true;
        }
    }

    return (
        <Stack spacing={1.5} component="section" aria-label="Routes">
            <Typography variant="h6" component="h2">
                Routes
            </Typography>
            {!anyRouteAdvised && (
                <Alert severity="warning">
                    Every route crosses severe weather. Consider a later
                    departure.
                </Alert>
            )}
            {routes.map((route, index) => (
                <RouteCard
                    key={index}
                    route={route}
                    name={`Route ${index + 1}`}
                    isSelected={index === selectedIndex}
                    onSelect={() => onSelect(index)}
                />
            ))}
        </Stack>
    );
}
