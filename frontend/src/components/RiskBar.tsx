import Box from '@mui/material/Box';

import { RISK_COLORS, RISK_LABELS, RISK_LEVELS } from '@/lib/risk';
import type { RiskLevelDTO } from '@/types/dto/trips';

type RiskBarProps = {
    milesByLevel: Record<RiskLevelDTO, number>;
};

export function RiskBar({ milesByLevel }: RiskBarProps) {
    let totalMiles = 0;
    for (const level of RISK_LEVELS) {
        totalMiles += milesByLevel[level];
    }

    const parts = [];
    const description = [];
    for (const level of RISK_LEVELS) {
        const miles = milesByLevel[level];
        if (miles === 0 || totalMiles === 0) {
            continue;
        }
        const share = (miles / totalMiles) * 100;
        parts.push(
            <Box
                key={level}
                title={`${RISK_LABELS[level]}: ${Math.round(miles)} mi`}
                sx={{ width: `${share}%`, bgcolor: RISK_COLORS[level] }}
            />,
        );
        description.push(`${RISK_LABELS[level]} ${Math.round(miles)} miles`);
    }

    return (
        <Box
            role="img"
            aria-label={`Risk along the route: ${description.join(', ')}`}
            sx={{
                display: 'flex',
                height: 8,
                borderRadius: 4,
                overflow: 'hidden',
                bgcolor: 'grey.200',
            }}
        >
            {parts}
        </Box>
    );
}
