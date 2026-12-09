import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';

import { TripForm } from '@/components/TripForm';
import { useTripPlan } from '@/hooks/useTripPlan';

export function App() {
    const { plan, error, isLoading, submit } = useTripPlan();

    return (
        <Box
            component="aside"
            sx={{
                width: { xs: '100%', md: 400 },
                minHeight: '100vh',
                p: 3,
                bgcolor: 'background.paper',
                borderRight: 1,
                borderColor: 'divider',
            }}
        >
            <Typography variant="h5" component="h1" sx={{ mb: 3 }}>
                Weather-aware truck routing
            </Typography>
            <TripForm isLoading={isLoading} error={error} onSubmit={submit} />
            {plan && (
                <Typography sx={{ mt: 2 }}>
                    {plan.routes.length} routes found
                </Typography>
            )}
        </Box>
    );
}
