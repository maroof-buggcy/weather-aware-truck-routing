import { useEffect, useState } from 'react';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Box from '@mui/material/Box';
import LinearProgress from '@mui/material/LinearProgress';
import Paper from '@mui/material/Paper';
import Slider from '@mui/material/Slider';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

import { timeAtHour } from '@/lib/dates';
import { formatDateTime, formatDuration } from '@/lib/format';
import { RISK_COLORS, RISK_LABELS, RISK_LEVELS } from '@/lib/risk';
import { colors } from '@/theme';
import type { HeatmapResponseDTO } from '@/types/dto/trips';

type ForecastPanelProps = {
    heatmap: HeatmapResponseDTO | null;
    isLoading: boolean;
    error: string | null;
    hour: number;
    onHourChange: (hour: number) => void;
};

const PLAY_STEP_HOURS = 0.1;
const PLAY_STEP_MILLISECONDS = 50;

export function ForecastPanel({
    heatmap,
    isLoading,
    error,
    hour,
    onHourChange,
}: ForecastPanelProps) {
    const [isPlaying, setIsPlaying] = useState(false);
    const lastHour = heatmap ? heatmap.hours.length - 1 : 0;

    useEffect(() => {
        if (!isPlaying) {
            return;
        }
        const timer = setTimeout(() => {
            if (hour >= lastHour) {
                setIsPlaying(false);
            } else {
                const next = Math.round((hour + PLAY_STEP_HOURS) * 10) / 10;
                onHourChange(Math.min(next, lastHour));
            }
        }, PLAY_STEP_MILLISECONDS);
        return () => clearTimeout(timer);
    }, [isPlaying, hour, lastHour, onHourChange]);

    function handlePlayClick() {
        if (!isPlaying && hour >= lastHour) {
            onHourChange(0);
        }
        setIsPlaying(!isPlaying);
    }

    function handleSliderChange(_event: Event, value: number) {
        setIsPlaying(false);
        onHourChange(value);
    }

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
                    <Stack
                        direction="row"
                        spacing={2}
                        sx={{ alignItems: 'center' }}
                    >
                        <Button
                            variant="contained"
                            size="small"
                            onClick={handlePlayClick}
                            sx={{ minWidth: 72 }}
                        >
                            {isPlaying ? 'Pause' : 'Play'}
                        </Button>
                        <Typography variant="subtitle2">
                            Weather risk at {shownTime(heatmap, hour)}
                            {hour > 0 &&
                                `, ${formatDuration(hour * 3600)} after departure`}
                        </Typography>
                    </Stack>
                    <Slider
                        value={hour}
                        min={0}
                        max={lastHour}
                        step={PLAY_STEP_HOURS}
                        shiftStep={1}
                        onChange={handleSliderChange}
                        aria-label="Hours after departure"
                        getAriaValueText={(value) => shownTime(heatmap, value)}
                    />
                    <Legend />
                </>
            )}
        </Paper>
    );
}

function shownTime(heatmap: HeatmapResponseDTO, hour: number): string {
    return formatDateTime(timeAtHour(heatmap.hours, hour).toISOString());
}

function Legend() {
    return (
        <Stack
            direction="row"
            spacing={1.5}
            useFlexGap
            sx={{ flexWrap: 'wrap' }}
        >
            {RISK_LEVELS.map((level) => (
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
            <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center' }}>
                <Box
                    sx={{
                        width: 12,
                        height: 12,
                        borderRadius: '50%',
                        bgcolor: colors.laneYellow,
                        border: 2,
                        borderColor: colors.asphalt,
                    }}
                />
                <Typography variant="caption">Truck at this hour</Typography>
            </Stack>
        </Stack>
    );
}
