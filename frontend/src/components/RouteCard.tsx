import Card from '@mui/material/Card';
import CardActionArea from '@mui/material/CardActionArea';
import CardContent from '@mui/material/CardContent';
import Chip from '@mui/material/Chip';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { RiskBar } from '@/components/RiskBar';
import { formatDateTime, formatDuration, formatMiles } from '@/lib/format';
import type { TripPlanResponseRouteDTO } from '@/types/dto/trips';

const MOST_REASONS_SHOWN = 3;

type RouteCardProps = {
    route: TripPlanResponseRouteDTO;
    name: string;
    isSelected: boolean;
    onSelect: () => void;
};

export function RouteCard({
    route,
    name,
    isSelected,
    onSelect,
}: RouteCardProps) {
    return (
        <Card
            variant="outlined"
            sx={{
                borderColor: isSelected ? 'primary.main' : 'divider',
                borderWidth: isSelected ? 2 : 1,
            }}
        >
            <CardActionArea onClick={onSelect} aria-pressed={isSelected}>
                <CardContent>
                    <Stack direction="row" spacing={1} sx={{ mb: 1 }}>
                        <Typography variant="subtitle1" sx={{ flex: 1 }}>
                            {name}
                        </Typography>
                        {route.recommended && (
                            <Chip
                                label="Recommended"
                                color="primary"
                                size="small"
                            />
                        )}
                        {!route.travel_advised && (
                            <Chip
                                label="Not advised"
                                color="error"
                                size="small"
                            />
                        )}
                    </Stack>
                    <Typography variant="body2" color="text.secondary">
                        {formatMiles(route.distance_miles)} ·{' '}
                        {formatDuration(route.duration_seconds)} · arrives{' '}
                        {formatDateTime(route.arrival)}
                    </Typography>
                    <Stack sx={{ my: 1.5 }}>
                        <RiskBar milesByLevel={route.miles_by_level} />
                    </Stack>
                    <RouteReasons route={route} />
                </CardContent>
            </CardActionArea>
        </Card>
    );
}

function RouteReasons({ route }: { route: TripPlanResponseRouteDTO }) {
    const reasons: string[] = [];
    for (const checkpoint of route.checkpoints) {
        for (const reason of checkpoint.reasons) {
            if (!reasons.includes(reason)) {
                reasons.push(reason);
            }
        }
    }

    if (reasons.length === 0) {
        return (
            <Typography variant="body2" color="success.main">
                No weather concerns on this route
            </Typography>
        );
    }
    return (
        <Typography variant="body2">
            {reasons.slice(0, MOST_REASONS_SHOWN).join(' · ')}
        </Typography>
    );
}
