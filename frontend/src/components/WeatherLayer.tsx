import { useMemo } from 'react';
import type { ExpressionSpecification } from 'maplibre-gl';
import type { Feature, FeatureCollection, Polygon } from 'geojson';
import { Layer, Source } from 'react-map-gl/maplibre';

import { RISK_COLORS } from '@/lib/risk';
import type { HeatmapResponseDTO } from '@/types/dto/trips';

type WeatherLayerProps = {
    heatmap: HeatmapResponseDTO;
    hour: number;
};

export function WeatherLayer({ heatmap, hour }: WeatherLayerProps) {
    // The squares are built once; moving the slider only swaps the colour rule.
    const squares = useMemo(() => gridSquares(heatmap), [heatmap]);

    return (
        <Source id="weather" type="geojson" data={squares}>
            <Layer
                id="weather-squares"
                type="fill"
                beforeId="route-lines"
                paint={{
                    'fill-color': colorForHour(hour),
                    'fill-opacity': 0.4,
                }}
            />
        </Source>
    );
}

function colorForHour(hour: number): ExpressionSpecification {
    // Low risk stays clear so only weather worth noticing is painted.
    return [
        'match',
        ['get', `hour_${hour}`],
        1,
        RISK_COLORS.moderate,
        2,
        RISK_COLORS.high,
        3,
        RISK_COLORS.severe,
        4,
        RISK_COLORS.no_travel,
        'rgba(0, 0, 0, 0)',
    ];
}

// MapLibre turns array properties into text, so each hour is its own property.
function gridSquares(heatmap: HeatmapResponseDTO): FeatureCollection<Polygon> {
    const cells = heatmap.cells;
    const first = cells[0];
    let latitudeStep = 0;
    let longitudeStep = 0;
    for (const cell of cells) {
        if (!latitudeStep && cell.latitude !== first.latitude) {
            latitudeStep = Math.abs(cell.latitude - first.latitude);
        }
        if (!longitudeStep && cell.longitude !== first.longitude) {
            longitudeStep = Math.abs(cell.longitude - first.longitude);
        }
    }

    const features: Feature<Polygon>[] = [];
    for (const cell of cells) {
        const properties: Record<string, number> = {};
        for (let hour = 0; hour < cell.risk_by_hour.length; hour++) {
            properties[`hour_${hour}`] = cell.risk_by_hour[hour];
        }

        const south = cell.latitude - latitudeStep / 2;
        const north = cell.latitude + latitudeStep / 2;
        const west = cell.longitude - longitudeStep / 2;
        const east = cell.longitude + longitudeStep / 2;
        features.push({
            type: 'Feature',
            properties,
            geometry: {
                type: 'Polygon',
                coordinates: [
                    [
                        [west, south],
                        [east, south],
                        [east, north],
                        [west, north],
                        [west, south],
                    ],
                ],
            },
        });
    }
    return { type: 'FeatureCollection', features };
}
