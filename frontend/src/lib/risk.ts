import type { RiskLevelDTO } from '@/types/dto/trips';

export const RISK_LEVELS: RiskLevelDTO[] = [
    'low',
    'moderate',
    'high',
    'severe',
    'no_travel',
];

export const RISK_LABELS: Record<RiskLevelDTO, string> = {
    low: 'Low',
    moderate: 'Moderate',
    high: 'High',
    severe: 'Severe',
    no_travel: 'No Travel',
};

export const RISK_COLORS: Record<RiskLevelDTO, string> = {
    low: '#16a34a',
    moderate: '#eab308',
    high: '#f97316',
    severe: '#dc2626',
    no_travel: '#7e22ce',
};

export function riskRank(level: RiskLevelDTO): number {
    return RISK_LEVELS.indexOf(level);
}
