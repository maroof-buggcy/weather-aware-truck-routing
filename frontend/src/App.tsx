import { lazy, Suspense, useDeferredValue, useState } from 'react';
import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { ForecastPanel } from '@/components/ForecastPanel';
import { RouteList } from '@/components/RouteList';
import { TripForm } from '@/components/TripForm';
import { useHeatmap } from '@/hooks/useHeatmap';
import { useTripPlan } from '@/hooks/useTripPlan';
import type { TripPlanRequestDTO } from '@/types/dto/trips';

// The map library is large; load it after the form.
const RouteMap = lazy(async () => {
    const module = await import('@/components/RouteMap');
    return { default: module.RouteMap };
});

export function App() {
    const {
        plan,
        destinationName,
        error,
        isLoading,
        planRoutes,
        selectedIndex,
        selectRoute,
    } = useTripPlan();
    const forecast = useHeatmap();
    const [hour, setHour] = useState(0);
    const [previewIndex, setPreviewIndex] = useState<number | null>(null);

    async function handleSubmit(trip: TripPlanRequestDTO, destination: string) {
        const newPlan = await planRoutes(trip, destination);
        if (newPlan) {
            setHour(0);
            forecast.loadHeatmap(newPlan, trip);
        }
    }
    const shownHour = useDeferredValue(hour);
    const shownPlan = isLoading ? null : plan;

    return (
        <Box
            sx={{
                display: 'flex',
                flexDirection: { xs: 'column', md: 'row' },
                height: { md: '100vh' },
            }}
        >
            <Box
                component="aside"
                sx={{
                    width: { xs: '100%', md: 420 },
                    flexShrink: 0,
                    overflowY: 'auto',
                    p: 3,
                    bgcolor: 'background.paper',
                    borderRight: { md: 1 },
                    borderColor: { md: 'divider' },
                }}
            >
                <Stack spacing={3}>
                    <Box>
                        <Typography variant="h1">
                            Weather-aware truck routing
                        </Typography>
                        <Typography variant="body2" color="text.secondary">
                            Compare truck routes by the weather you will drive
                            into, not just the miles.
                        </Typography>
                    </Box>
                    <TripForm
                        isLoading={isLoading}
                        error={error}
                        onSubmit={handleSubmit}
                    />
                    {isLoading && <Planning />}
                    {shownPlan && (
                        <RouteList
                            routes={shownPlan.routes}
                            destinationName={destinationName}
                            selectedIndex={selectedIndex}
                            onSelect={selectRoute}
                            onPreview={setPreviewIndex}
                        />
                    )}
                </Stack>
            </Box>
            <Box
                component="main"
                sx={{
                    flex: { xs: 'none', md: 1 },
                    position: 'relative',
                    height: { xs: '60vh', md: 'auto' },
                }}
            >
                <Suspense fallback={<MapLoading />}>
                    <RouteMap
                        routes={shownPlan?.routes ?? []}
                        selectedIndex={selectedIndex}
                        previewIndex={previewIndex}
                        heatmap={shownPlan ? forecast.heatmap : null}
                        hour={shownHour}
                        onSelect={selectRoute}
                    />
                </Suspense>
                {shownPlan && (
                    <ForecastPanel
                        heatmap={forecast.heatmap}
                        isLoading={forecast.isLoading}
                        error={forecast.error}
                        hour={hour}
                        onHourChange={setHour}
                    />
                )}
            </Box>
        </Box>
    );
}

function Planning() {
    return (
        <Stack spacing={1.5} aria-busy="true">
            <Typography variant="body2" role="status">
                Finding truck routes and checking the weather at every
                checkpoint.
            </Typography>
            <Skeleton variant="rounded" height={150} />
            <Skeleton variant="rounded" height={150} />
            <Skeleton variant="rounded" height={150} />
        </Stack>
    );
}

function MapLoading() {
    return (
        <Box
            sx={{
                height: '100%',
                display: 'grid',
                placeItems: 'center',
            }}
        >
            <CircularProgress aria-label="Loading map" />
        </Box>
    );
}
