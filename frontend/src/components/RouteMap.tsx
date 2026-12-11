import { useEffect, useMemo, useRef, useState } from 'react';
import type { Feature, FeatureCollection, LineString, Point } from 'geojson';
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
import {
    formatDateTime,
    formatDuration,
    formatMiles,
    formatWind,
} from '@/lib/format';
import { timeAtHour } from '@/lib/dates';
import { boundsOfRoutes, labelledCheckpoints, positionAt } from '@/lib/geo';
import { colors } from '@/theme';
import { RISK_COLORS, RISK_LABELS, riskSummary } from '@/lib/risk';
import type {
    HeatmapResponseDTO,
    TripPlanResponseCheckpointDTO,
    TripPlanResponseRouteDTO,
} from '@/types/dto/trips';

// Bundlers can't find MapLibre's worker on their own.
setWorkerUrl(workerUrl);

const MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron';
const UNITED_STATES = { longitude: -96, latitude: 39, zoom: 3.5 };
const ETA_LABELS = 5;
// Room for the time labels, which are wider than the route's end points.
const ROUTE_PADDING = 100;

type RouteMapProps = {
    routes: TripPlanResponseRouteDTO[];
    selectedIndex: number;
    previewIndex: number | null;
    heatmap: HeatmapResponseDTO | null;
    hour: number;
    onSelect: (index: number) => void;
};

type MapPopup = {
    route: TripPlanResponseRouteDTO;
    checkpoint: TripPlanResponseCheckpointDTO | null;
    at: [number, number];
};

export function RouteMap({
    routes,
    selectedIndex,
    previewIndex,
    heatmap,
    hour,
    onSelect,
}: RouteMapProps) {
    const mapRef = useRef<MapRef>(null);
    const [popup, setPopup] = useState<MapPopup | null>(null);
    const [cursor, setCursor] = useState('');
    const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

    const selectedRoute = routes[selectedIndex];
    // Shapes are sent once; selection only changes colour rules.
    const lines = useMemo(() => routeLines(routes), [routes]);
    const riskLines = useMemo(
        () => stretchLines(selectedRoute),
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

    const openPopup = popup && popup.route === selectedRoute ? popup : null;
    const hovered =
        hoveredIndex === null
            ? undefined
            : selectedRoute?.checkpoints[hoveredIndex];
    const etaLabels = useMemo(
        () =>
            selectedRoute ? labelledCheckpoints(selectedRoute, ETA_LABELS) : [],
        [selectedRoute],
    );

    let truck: [number, number] | null = null;
    if (selectedRoute && heatmap) {
        truck = positionAt(selectedRoute, timeAtHour(heatmap.hours, hour));
    }
    const start = selectedRoute?.path[0];
    const end = selectedRoute?.path[selectedRoute.path.length - 1];

    useEffect(() => {
        if (selectedRoute) {
            mapRef.current?.fitBounds(boundsOfRoutes([selectedRoute]), {
                padding: ROUTE_PADDING,
                duration: 600,
            });
        }
    }, [selectedRoute]);

    function handleMouseMove(event: MapLayerMouseEvent) {
        const feature = event.features?.[0];
        if (feature?.layer.id === 'checkpoints') {
            setHoveredIndex(Number(feature.properties.index));
        } else {
            setHoveredIndex(null);
        }
    }

    function handleMouseLeave() {
        setCursor('');
        setHoveredIndex(null);
    }

    function handleMapClick(event: MapLayerMouseEvent) {
        const feature = event.features?.[0];
        if (!feature || !selectedRoute) {
            setPopup(null);
            return;
        }
        const index = Number(feature.properties.index);
        if (feature.layer.id === 'checkpoints') {
            const checkpoint = selectedRoute.checkpoints[index];
            setPopup({
                route: selectedRoute,
                checkpoint,
                at: [checkpoint.longitude, checkpoint.latitude],
            });
            return;
        }
        onSelect(index);
        setPopup({
            route: routes[index],
            checkpoint: null,
            at: [event.lngLat.lng, event.lngLat.lat],
        });
    }

    return (
        <Map
            ref={mapRef}
            initialViewState={
                selectedRoute
                    ? {
                          bounds: boundsOfRoutes([selectedRoute]),
                          fitBoundsOptions: { padding: ROUTE_PADDING },
                      }
                    : UNITED_STATES
            }
            mapStyle={MAP_STYLE}
            interactiveLayerIds={['checkpoints', 'route-targets']}
            onClick={handleMapClick}
            onMouseEnter={() => setCursor('pointer')}
            onMouseLeave={handleMouseLeave}
            onMouseMove={handleMouseMove}
            cursor={cursor}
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
                {/* Thin lines are hard to click; this wide one is invisible. */}
                <Layer
                    id="route-targets"
                    type="line"
                    paint={{ 'line-width': 16, 'line-opacity': 0 }}
                />
            </Source>
            <Source id="selected-route" type="geojson" data={riskLines}>
                <Layer
                    id="selected-route-risk"
                    type="line"
                    layout={{ 'line-join': 'round', 'line-cap': 'round' }}
                    paint={{ 'line-width': 6, 'line-color': ['get', 'color'] }}
                />
            </Source>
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
            {etaLabels.map((checkpoint) => (
                <Marker
                    key={checkpoint.miles_from_start}
                    longitude={checkpoint.longitude}
                    latitude={checkpoint.latitude}
                    anchor="bottom"
                    offset={[0, -14]}
                    style={{ pointerEvents: 'none' }}
                >
                    <Box
                        sx={{
                            px: 0.75,
                            borderRadius: 1,
                            bgcolor: colors.signWhite,
                            border: 1,
                            borderColor: 'divider',
                            fontSize: 12,
                            fontWeight: 600,
                            whiteSpace: 'nowrap',
                        }}
                    >
                        {formatDateTime(checkpoint.arrival)}
                    </Box>
                </Marker>
            ))}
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
            {hovered && hovered !== openPopup?.checkpoint && (
                <Popup
                    longitude={hovered.longitude}
                    latitude={hovered.latitude}
                    closeButton={false}
                    closeOnClick={false}
                    offset={10}
                >
                    <Typography variant="body2">
                        {RISK_LABELS[hovered.level]} at mile{' '}
                        {Math.round(hovered.miles_from_start)},{' '}
                        {formatDateTime(hovered.arrival)}
                    </Typography>
                </Popup>
            )}
            {openPopup && (
                <Popup
                    longitude={openPopup.at[0]}
                    latitude={openPopup.at[1]}
                    onClose={() => setPopup(null)}
                    closeOnClick={false}
                >
                    {openPopup.checkpoint ? (
                        <CheckpointDetails checkpoint={openPopup.checkpoint} />
                    ) : (
                        <RouteDetails
                            route={openPopup.route}
                            name={`Route ${routes.indexOf(openPopup.route) + 1}`}
                        />
                    )}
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

function RouteDetails({
    route,
    name,
}: {
    route: TripPlanResponseRouteDTO;
    name: string;
}) {
    return (
        <>
            <Typography variant="subtitle2">
                {route.recommended ? `${name}, recommended` : name}
            </Typography>
            <Typography variant="body2">
                {formatMiles(route.distance_miles)},{' '}
                {formatDuration(route.duration_seconds)}, arrives{' '}
                {formatDateTime(route.arrival)}
            </Typography>
            <Typography variant="body2">{riskSummary(route)}</Typography>
        </>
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
                <dd>{formatWind(checkpoint.wind_mph)}</dd>
                <dt>Gusts</dt>
                <dd>{formatWind(checkpoint.gust_mph)}</dd>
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

function stretchLines(
    route: TripPlanResponseRouteDTO | undefined,
): FeatureCollection<LineString> {
    if (!route) {
        return { type: 'FeatureCollection', features: [] };
    }
    const features: Feature<LineString>[] = [];
    for (const stretch of route.stretches) {
        features.push({
            type: 'Feature',
            properties: { color: RISK_COLORS[stretch.level] },
            geometry: {
                type: 'LineString',
                coordinates: route.path.slice(
                    stretch.first_point,
                    stretch.last_point + 1,
                ),
            },
        });
    }
    return { type: 'FeatureCollection', features };
}

function routeLines(
    routes: TripPlanResponseRouteDTO[],
): FeatureCollection<LineString> {
    const features: Feature<LineString>[] = [];
    for (let index = 0; index < routes.length; index++) {
        features.push({
            type: 'Feature',
            properties: { index },
            geometry: {
                type: 'LineString',
                coordinates: routes[index].path,
            },
        });
    }
    return { type: 'FeatureCollection', features };
}

function checkpointPoints(
    routes: TripPlanResponseRouteDTO[],
): FeatureCollection<Point> {
    const features: Feature<Point>[] = [];
    for (const route of routes) {
        for (let index = 0; index < route.checkpoints.length; index++) {
            const checkpoint = route.checkpoints[index];
            features.push({
                type: 'Feature',
                properties: { index, color: RISK_COLORS[checkpoint.level] },
                geometry: {
                    type: 'Point',
                    coordinates: [checkpoint.longitude, checkpoint.latitude],
                },
            });
        }
    }
    return { type: 'FeatureCollection', features };
}
