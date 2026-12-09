import { useEffect, useMemo, useRef, useState } from 'react';
import type { FeatureCollection } from 'geojson';
import Map, {
    Layer,
    NavigationControl,
    Popup,
    Source,
    type MapLayerMouseEvent,
    type MapRef,
} from 'react-map-gl/maplibre';
import { setWorkerUrl, type ExpressionSpecification } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';

import { WeatherLayer } from '@/components/WeatherLayer';
import { formatDateTime } from '@/lib/format';
import { boundsOfRoutes } from '@/lib/geo';
import { colors } from '@/theme';
import { RISK_COLORS, RISK_LABELS } from '@/lib/risk';
import type {
    HeatmapResponseDTO,
    TripPlanResponseCheckpointDTO,
    TripPlanResponseRouteDTO,
} from '@/types/dto/trips';

// Bundlers can't find MapLibre's worker on their own (MapLibre 6 docs).
setWorkerUrl(workerUrl);

const MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron';
const UNITED_STATES = { longitude: -96, latitude: 39, zoom: 3.5 };

type RouteMapProps = {
    routes: TripPlanResponseRouteDTO[];
    selectedIndex: number;
    previewIndex: number | null;
    heatmap: HeatmapResponseDTO | null;
    hour: number;
};

export function RouteMap({
    routes,
    selectedIndex,
    previewIndex,
    heatmap,
    hour,
}: RouteMapProps) {
    const mapRef = useRef<MapRef>(null);
    const [popup, setPopup] = useState<{
        route: TripPlanResponseRouteDTO;
        checkpoint: TripPlanResponseCheckpointDTO;
    } | null>(null);

    const selectedRoute = routes[selectedIndex];
    // Shapes are sent once; selection only changes colour rules.
    const lines = useMemo(() => routeLines(routes), [routes]);
    const isSelected: ExpressionSpecification = [
        '==',
        ['get', 'index'],
        selectedIndex,
    ];
    const isPreviewed: ExpressionSpecification = [
        '==',
        ['get', 'index'],
        previewIndex ?? -1,
    ];
    const points = useMemo(
        () => checkpointPoints(selectedRoute),
        [selectedRoute],
    );

    const openCheckpoint =
        popup && popup.route === selectedRoute ? popup.checkpoint : null;

    useEffect(() => {
        if (selectedRoute) {
            mapRef.current?.fitBounds(boundsOfRoutes([selectedRoute]), {
                padding: 60,
                duration: 600,
            });
        }
    }, [selectedRoute]);

    function handleMapClick(event: MapLayerMouseEvent) {
        const feature = event.features?.[0];
        if (!feature || !selectedRoute) {
            setPopup(null);
            return;
        }
        const index = Number(feature.properties.index);
        setPopup({
            route: selectedRoute,
            checkpoint: selectedRoute.checkpoints[index],
        });
    }

    return (
        <Map
            ref={mapRef}
            initialViewState={
                selectedRoute
                    ? {
                          bounds: boundsOfRoutes([selectedRoute]),
                          fitBoundsOptions: { padding: 60 },
                      }
                    : UNITED_STATES
            }
            mapStyle={MAP_STYLE}
            interactiveLayerIds={['checkpoints']}
            onClick={handleMapClick}
        >
            <NavigationControl position="top-right" />
            {heatmap && <WeatherLayer heatmap={heatmap} hour={hour} />}
            <Source id="routes" type="geojson" data={lines}>
                <Layer
                    id="route-edges"
                    type="line"
                    filter={isSelected}
                    layout={{ 'line-join': 'round', 'line-cap': 'round' }}
                    paint={{
                        'line-color': colors.signWhite,
                        'line-width': 10,
                    }}
                />
                <Layer
                    id="route-lines"
                    type="line"
                    layout={{
                        'line-join': 'round',
                        'line-cap': 'round',
                        'line-sort-key': [
                            'case',
                            isSelected,
                            2,
                            isPreviewed,
                            1,
                            0,
                        ],
                    }}
                    paint={{
                        'line-color': [
                            'case',
                            isSelected,
                            colors.asphalt,
                            isPreviewed,
                            colors.highwayGreen,
                            colors.shoulderGrey,
                        ],
                        'line-width': [
                            'case',
                            isSelected,
                            6,
                            isPreviewed,
                            5,
                            3,
                        ],
                    }}
                />
            </Source>
            <Source id="checkpoints" type="geojson" data={points}>
                <Layer
                    id="checkpoints"
                    type="circle"
                    paint={{
                        'circle-radius': 6,
                        'circle-color': ['get', 'color'],
                        'circle-stroke-color': '#ffffff',
                        'circle-stroke-width': 2,
                    }}
                />
            </Source>
            {openCheckpoint && (
                <Popup
                    longitude={openCheckpoint.longitude}
                    latitude={openCheckpoint.latitude}
                    onClose={() => setPopup(null)}
                    closeOnClick={false}
                >
                    <CheckpointDetails checkpoint={openCheckpoint} />
                </Popup>
            )}
        </Map>
    );
}

function CheckpointDetails({
    checkpoint,
}: {
    checkpoint: TripPlanResponseCheckpointDTO;
}) {
    return (
        <>
            <Typography
                variant="subtitle2"
                sx={{ color: RISK_COLORS[checkpoint.level] }}
            >
                {RISK_LABELS[checkpoint.level]} risk
            </Typography>
            <Typography variant="body2" sx={{ mb: 0.5 }}>
                Mile {Math.round(checkpoint.miles_from_start)}, reached{' '}
                {formatDateTime(checkpoint.arrival)}
            </Typography>
            <Box
                component="dl"
                sx={{
                    display: 'grid',
                    gridTemplateColumns: 'auto auto',
                    columnGap: 2,
                    m: 0,
                    '& dd': { m: 0, textAlign: 'right' },
                }}
            >
                <dt>Wind</dt>
                <dd>{Math.round(checkpoint.wind_mph)} mph</dd>
                <dt>Rain</dt>
                <dd>{checkpoint.rain_in_per_hour.toFixed(2)} in/hr</dd>
                <dt>Snow</dt>
                <dd>{checkpoint.snow_in_per_hour.toFixed(1)} in/hr</dd>
            </Box>
            {checkpoint.reasons.map((reason) => (
                <Typography key={reason} variant="body2">
                    {reason}
                </Typography>
            ))}
        </>
    );
}

function routeLines(routes: TripPlanResponseRouteDTO[]): FeatureCollection {
    const features = [];
    for (let index = 0; index < routes.length; index++) {
        features.push({
            type: 'Feature' as const,
            properties: { index },
            geometry: {
                type: 'LineString' as const,
                coordinates: routes[index].path,
            },
        });
    }
    return { type: 'FeatureCollection', features };
}

function checkpointPoints(
    route: TripPlanResponseRouteDTO | undefined,
): FeatureCollection {
    const features = [];
    const checkpoints = route?.checkpoints ?? [];
    for (let index = 0; index < checkpoints.length; index++) {
        const checkpoint = checkpoints[index];
        features.push({
            type: 'Feature' as const,
            properties: { index, color: RISK_COLORS[checkpoint.level] },
            geometry: {
                type: 'Point' as const,
                coordinates: [checkpoint.longitude, checkpoint.latitude],
            },
        });
    }
    return { type: 'FeatureCollection', features };
}
