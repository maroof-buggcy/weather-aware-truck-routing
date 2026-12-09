import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import LinearProgress from '@mui/material/LinearProgress';
import Paper from '@mui/material/Paper';
import Slider from '@mui/material/Slider';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { formatDateTime } from '@/lib/format';
import { RISK_COLORS, RISK_LABELS, RISK_LEVELS } from '@/lib/risk';
import type { HeatmapResponseDTO } from '@/types/dto/trips';

type ForecastPanelProps = {
    heatmap: HeatmapResponseDTO | null;
    isLoading: boolean;
    error: string | null;
    hour: number;
    onHourChange: (hour: number) => void;
};

export function ForecastPanel({
    heatmap,
    isLoading,
    error,
    hour,
    onHourChange,
}: ForecastPanelProps) {
    return (
        <Paper
            elevation={3}
            sx={{
                position: 'absolute',
                left: 16,
                right: 16,
                bottom: 32,
                maxWidth: 560,
                mx: 'auto',
                p: 2,
            }}
        >
            {isLoading && (
                <>
                    <Typography variant="body2" sx={{ mb: 1 }}>
                        Loading the 48-hour weather forecast…
                    </Typography>
                    <LinearProgress />
                </>
            )}
            {error && <Alert severity="warning">{error}</Alert>}
            {heatmap && (
                <>
                    <Typography variant="subtitle2">
                        Weather risk at {formatDateTime(heatmap.hours[hour])}
                        {hour > 0 && ` (${hour} h after departure)`}
                    </Typography>
                    <Slider
                        value={hour}
                        min={0}
                        max={heatmap.hours.length - 1}
                        step={1}
                        onChange={(_event, value) => onHourChange(value)}
                        aria-label="Hours after departure"
                        getAriaValueText={(value) =>
                            formatDateTime(heatmap.hours[value])
                        }
                    />
                    <Legend />
                </>
            )}
        </Paper>
    );
}

function Legend() {
    return (
        <Stack
            direction="row"
            spacing={1.5}
            useFlexGap
            sx={{ flexWrap: 'wrap' }}
        >
            {RISK_LEVELS.slice(1).map((level) => (
                <Stack
                    key={level}
                    direction="row"
                    spacing={0.5}
                    sx={{ alignItems: 'center' }}
                >
                    <Box
                        sx={{
                            width: 12,
                            height: 12,
                            borderRadius: 0.5,
                            bgcolor: RISK_COLORS[level],
                        }}
                    />
                    <Typography variant="caption">
                        {RISK_LABELS[level]}
                    </Typography>
                </Stack>
            ))}
            <Typography variant="caption" color="text.secondary">
                Clear areas are low risk
            </Typography>
        </Stack>
    );
}
