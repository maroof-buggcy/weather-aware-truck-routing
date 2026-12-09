import { useEffect, useMemo, useRef, useState } from 'react';
import type { FeatureCollection, LineString } from 'geojson';
import Map, {
    Layer,
    Marker,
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
import { boundsOfRoutes, positionAt } from '@/lib/geo';
import { colors } from '@/theme';
import { RISK_COLORS, RISK_LABELS } from '@/lib/risk';
import type {
    HeatmapResponseDTO,
    TripPlanResponseCheckpointDTO,
    TripPlanResponseRouteDTO,
} from '@/types/dto/trips';

// Bundlers can't find MapLibre's worker on their own.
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
    const selectedLine = useMemo(
        () => routeLines(selectedRoute ? [selectedRoute] : []),
        [selectedRoute],
    );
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
        () => checkpointPoints(selectedRoute ? [selectedRoute] : []),
        [selectedRoute],
    );
    const otherPoints = useMemo(() => {
        const others = [];
        for (let index = 0; index < routes.length; index++) {
            if (index !== selectedIndex) {
                others.push(routes[index]);
            }
        }
        return checkpointPoints(others);
    }, [routes, selectedIndex]);

    const openCheckpoint =
        popup && popup.route === selectedRoute ? popup.checkpoint : null;

    let truck: [number, number] | null = null;
    if (selectedRoute && heatmap) {
        truck = positionAt(selectedRoute, new Date(heatmap.hours[hour]));
    }
    const start = selectedRoute?.path[0];
    const end = selectedRoute?.path[selectedRoute.path.length - 1];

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
                    filter={['!', isSelected]}
                    layout={{
                        'line-join': 'round',
                        'line-cap': 'round',
                        'line-sort-key': ['case', isPreviewed, 1, 0],
                    }}
                    paint={{
                        'line-color': [
                            'case',
                            isPreviewed,
                            colors.highwayGreen,
                            colors.shoulderGrey,
                        ],
                        'line-width': ['case', isPreviewed, 5, 3],
                    }}
                />
            </Source>
            {/* line-gradient needs its own source with lineMetrics. */}
            {selectedRoute && (
                <Source
                    id="selected-route"
                    type="geojson"
                    data={selectedLine}
                    lineMetrics
                >
                    <Layer
                        id="selected-route-risk"
                        type="line"
                        layout={{ 'line-join': 'round', 'line-cap': 'round' }}
                        paint={{
                            'line-width': 6,
                            'line-gradient': riskGradient(selectedRoute),
                        }}
                    />
                </Source>
            )}
            <Source id="other-checkpoints" type="geojson" data={otherPoints}>
                <Layer
                    id="other-checkpoints"
                    type="circle"
                    paint={{
                        'circle-radius': 3,
                        'circle-color': ['get', 'color'],
                        'circle-opacity': 0.6,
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
                        'circle-stroke-color': colors.signWhite,
                        'circle-stroke-width': 2,
                    }}
                />
            </Source>
            {start && (
                <Marker longitude={start[0]} latitude={start[1]}>
                    <Pin label="A" title="Start" />
                </Marker>
            )}
            {end && (
                <Marker longitude={end[0]} latitude={end[1]}>
                    <Pin label="B" title="Destination" />
                </Marker>
            )}
            {truck && (
                <Marker longitude={truck[0]} latitude={truck[1]}>
                    <Box
                        title="Truck at this hour"
                        sx={{
                            width: 18,
                            height: 18,
                            borderRadius: '50%',
                            bgcolor: colors.laneYellow,
                            border: 3,
                            borderColor: colors.asphalt,
                            boxShadow: 2,
                        }}
                    />
                </Marker>
            )}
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

function Pin({ label, title }: { label: string; title: string }) {
    return (
        <Box
            title={title}
            sx={{
                width: 26,
                height: 26,
                display: 'grid',
                placeItems: 'center',
                borderRadius: '50%',
                bgcolor: colors.highwayGreen,
                color: colors.signWhite,
                border: 2,
                borderColor: colors.signWhite,
                boxShadow: 2,
                fontSize: 13,
                fontWeight: 800,
            }}
        >
            {label}
        </Box>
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
                <dt>Gusts</dt>
                <dd>{Math.round(checkpoint.gust_mph)} mph</dd>
                <dt>Rain</dt>
                <dd>{checkpoint.rain_in_per_hour.toFixed(2)} in/hr</dd>
                <dt>Snow</dt>
                <dd>{checkpoint.snow_in_per_hour.toFixed(1)} in/hr</dd>
            </Box>
            {checkpoint.reasons.length > 0 && (
                <Typography variant="body2" sx={{ mt: 0.5 }}>
                    Set by: {checkpoint.reasons.join(', ')}
                </Typography>
            )}
        </>
    );
}

function riskGradient(
    route: TripPlanResponseRouteDTO,
): ExpressionSpecification {
    const stretches = route.stretches;
    if (stretches.length === 0 || route.distance_miles === 0) {
        return ['step', ['line-progress'], colors.asphalt, 1, colors.asphalt];
    }

    const stops: (number | string)[] = [];
    let lastStop = 0;
    for (const stretch of stretches.slice(1)) {
        const stop = stretch.from_mile / route.distance_miles;
        if (stop > lastStop && stop < 1) {
            stops.push(stop, RISK_COLORS[stretch.level]);
            lastStop = stop;
        }
    }
    return [
        'step',
        ['line-progress'],
        RISK_COLORS[stretches[0].level],
        ...stops,
        1,
        RISK_COLORS[stretches[stretches.length - 1].level],
    ];
}

function routeLines(
    routes: TripPlanResponseRouteDTO[],
): FeatureCollection<LineString> {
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
    routes: TripPlanResponseRouteDTO[],
): FeatureCollection {
    const features = [];
    for (const route of routes) {
        for (let index = 0; index < route.checkpoints.length; index++) {
            const checkpoint = route.checkpoints[index];
            features.push({
                type: 'Feature' as const,
                properties: { index, color: RISK_COLORS[checkpoint.level] },
                geometry: {
                    type: 'Point' as const,
                    coordinates: [checkpoint.longitude, checkpoint.latitude],
                },
            });
        }
    }
    return { type: 'FeatureCollection', features };
}
