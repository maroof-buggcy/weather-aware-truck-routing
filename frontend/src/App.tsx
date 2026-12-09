import { lazy, Suspense } from 'react';
import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { RouteList } from '@/components/RouteList';
import { TripForm } from '@/components/TripForm';
import { useTripPlan } from '@/hooks/useTripPlan';

// The map library is large, so it loads in its own file after the form.
const RouteMap = lazy(async () => {
    const module = await import('@/components/RouteMap');
    return { default: module.RouteMap };
});

export function App() {
    const { plan, error, isLoading, submit, selectedIndex, selectRoute } =
        useTripPlan();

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
                    <Typography variant="h5" component="h1">
                        Weather-aware truck routing
                    </Typography>
                    <TripForm
                        isLoading={isLoading}
                        error={error}
                        onSubmit={submit}
                    />
                    {plan && (
                        <RouteList
                            routes={plan.routes}
                            selectedIndex={selectedIndex}
                            onSelect={selectRoute}
                        />
                    )}
                </Stack>
            </Box>
            <Box
                component="main"
                sx={{
                    flex: 1,
                    position: 'relative',
                    height: { xs: '60vh', md: 'auto' },
                }}
            >
                <Suspense fallback={<MapLoading />}>
                    <RouteMap
                        routes={plan?.routes ?? []}
                        selectedIndex={selectedIndex}
                    />
                </Suspense>
            </Box>
        </Box>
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
