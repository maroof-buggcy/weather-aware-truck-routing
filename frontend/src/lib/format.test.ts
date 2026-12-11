import { describe, expect, it } from 'vitest';

import { formatDuration, formatMiles, formatWind } from '@/lib/format';

describe('formatDuration', () => {
    it('shows minutes alone under an hour', () => {
        expect(formatDuration(45 * 60)).toBe('45 min');
    });

    it('shows hours and minutes, rounded to the minute', () => {
        expect(formatDuration(90 * 60 + 29)).toBe('1 h 30 min');
    });
});

describe('formatWind', () => {
    it('keeps one decimal so 54.6 mph does not read as the 55 mph No Travel line', () => {
        expect(formatWind(54.64)).toBe('54.6 mph');
    });
});

describe('formatMiles', () => {
    it('rounds to whole miles with thousands separators', () => {
        expect(formatMiles(1338.6)).toBe(`${(1339).toLocaleString()} mi`);
    });
});
