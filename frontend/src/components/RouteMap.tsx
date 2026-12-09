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
import { setWorkerUrl } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import Typography from '@mui/material/Typography';

import { formatDateTime } from '@/lib/format';
import { RISK_COLORS, RISK_LABELS } from '@/lib/risk';
import type {
    TripPlanResponseCheckpointDTO,
    TripPlanResponseRouteDTO,
} from '@/types/dto/trips';

// Bundlers can't find MapLibre's worker on their own (MapLibre 6 docs).
setWorkerUrl(workerUrl);

// Free vector tiles, no API key.
const MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron';
const UNITED_STATES = { longitude: -96, latitude: 39, zoom: 3.5 };

type RouteMapProps = {
    routes: TripPlanResponseRouteDTO[];
    selectedIndex: number;
};

export function RouteMap({ routes, selectedIndex }: RouteMapProps) {
    const mapRef = useRef<MapRef>(null);
    const [popup, setPopup] = useState<{
        route: TripPlanResponseRouteDTO;
        checkpoint: TripPlanResponseCheckpointDTO;
    } | null>(null);

    const selectedRoute = routes[selectedIndex];
    const lines = useMemo(
        () => routeLines(routes, selectedIndex),
        [routes, selectedIndex],
    );
    const points = useMemo(
        () => checkpointPoints(selectedRoute),
        [selectedRoute],
    );

    // A popup from another route stays hidden.
    const openCheckpoint =
        popup && popup.route === selectedRoute ? popup.checkpoint : null;

    useEffect(() => {
        if (selectedRoute) {
            mapRef.current?.fitBounds(boundsOf(selectedRoute), {
                padding: 60,
                duration: 600,
            });
        }
    }, [selectedRoute]);

    function handleClick(event: MapLayerMouseEvent) {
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
                          bounds: boundsOf(selectedRoute),
                          fitBoundsOptions: { padding: 60 },
                      }
                    : UNITED_STATES
            }
            mapStyle={MAP_STYLE}
            interactiveLayerIds={['checkpoints']}
            onClick={handleClick}
        >
            <NavigationControl position="top-right" />
            <Source id="routes" type="geojson" data={lines}>
                <Layer
                    id="route-lines"
                    type="line"
                    layout={{
                        'line-join': 'round',
                        'line-cap': 'round',
                        'line-sort-key': ['get', 'order'],
                    }}
                    paint={{
                        'line-color': [
                            'case',
                            ['get', 'selected'],
                            '#1d4ed8',
                            '#94a3b8',
                        ],
                        'line-width': ['case', ['get', 'selected'], 5, 3],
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
            <Typography variant="body2">
                Mile {Math.round(checkpoint.miles_from_start)} ·{' '}
                {formatDateTime(checkpoint.arrival)}
            </Typography>
            <Typography variant="body2">
                Wind {Math.round(checkpoint.wind_mph)} mph · rain{' '}
                {checkpoint.rain_in_per_hour} in/h · snow{' '}
                {checkpoint.snow_in_per_hour} in/h
            </Typography>
            {checkpoint.reasons.map((reason) => (
                <Typography key={reason} variant="body2">
                    {reason}
                </Typography>
            ))}
        </>
    );
}

function routeLines(
    routes: TripPlanResponseRouteDTO[],
    selectedIndex: number,
): FeatureCollection {
    const features = [];
    for (let index = 0; index < routes.length; index++) {
        const isSelected = index === selectedIndex;
        features.push({
            type: 'Feature' as const,
            // The selected route is drawn last, on top of the others.
            properties: { selected: isSelected, order: isSelected ? 1 : 0 },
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

function boundsOf(
    route: TripPlanResponseRouteDTO,
): [[number, number], [number, number]] {
    let west = Infinity;
    let south = Infinity;
    let east = -Infinity;
    let north = -Infinity;
    for (const [longitude, latitude] of route.path) {
        west = Math.min(west, longitude);
        east = Math.max(east, longitude);
        south = Math.min(south, latitude);
        north = Math.max(north, latitude);
    }
    return [
        [west, south],
        [east, north],
    ];
}
