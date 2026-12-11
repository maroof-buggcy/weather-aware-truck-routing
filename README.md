# Weather Aware Truck Routing

A web app that helps a truck driver pick the safest route. It compares up to three truck routes by the weather the truck will drive into, its load and the travel time, and recommends one. The backend is Django with Django REST Framework and the frontend is React with TypeScript and Material UI.

![Truck routes from Denver to Chicago with arrival times, the truck 17 hours in and the weather heatmap](docs/screenshot.jpg)

## How to run it

You only need Docker and a free TomTom API key from https://developer.tomtom.com.

```bash
cp .env.example .env
```

Put your key in `TOMTOM_API_KEY` and any long random text in `DJANGO_SECRET_KEY`. Then start the app:

```bash
docker compose up
```

Website: http://localhost:5173
API: http://localhost:8000/api/v1

To run the tests and code checks:

```bash
docker compose run --rm backend sh -c "pip install -r requirements-dev.txt && pytest"
docker compose run --rm frontend sh -c "npm ci && npm run check && npm test"
```

GitHub Actions runs the same checks, plus Ruff on the backend, on every push and pull request.

### Without Docker

You need Python 3.15 and Node 26. Run these from the project folder in two separate terminals, one for the API and one for the website. The API reads the same `.env` values, so export them in its terminal first.

```bash
cd backend && pip install -r requirements.txt && python manage.py runserver 8000
```

```bash
cd frontend && npm ci && API_URL=http://localhost:8000 npm run dev
```

## How it works

1. The driver picks where from and where to, the departure time, the load and how often to check the weather (every 10, 25 or 50 miles).
2. TomTom returns up to three truck routes. The truck weight and a top speed of 65 mph are sent with the request, so the routes and times are made for a truck. When the search for the fastest route finds fewer than three, the app asks again for eco and then short routes and adds any that take different roads.
3. Checkpoints are placed along each road at the chosen spacing, plus the start and the end. Each checkpoint gets the time the truck reaches it, taken from TomTom's travel times.
4. Open-Meteo gives the hourly forecast for every checkpoint at that time: the wind at the nearest hour, and the rain, snow and gusts for the hour the truck is driving into. All checkpoints of all routes go in one lookup, sent as batches of 100 locations in parallel over one connection that stays open. A dropped connection is retried once.
5. Each checkpoint gets a risk level from the wind, rain and snow rules and the load rules in the brief. The worst one counts.
6. The road between two checkpoints takes the worse level of its two ends. This gives the miles at each level for every route.
7. Routes are ranked in the brief's order: fewest severe miles, then fewest high miles, then lowest average risk, then shortest travel time. The recommended card says which step decided it and shows both numbers. Clicking a route on the map selects it and shows its summary. The selected route shows the arrival time at a few checkpoints and at the end; hovering a checkpoint shows its time and risk, and clicking it shows the weather.
8. After the routes are shown, the app loads a weather heatmap for the next 48 hours around the roads. The slider and the Play button move through the hours in steps of six minutes, the colours fade from one forecast hour into the next, and a marker shows where the truck is at that time.

## Design decisions

* **The ranking is the brief's, with one rule in front.** A route with a No Travel stretch is never recommended over a route without one. When every route has one, the page says so and suggests a later departure.
* **Close averages are a tie.** Average risk is per mile, so calm extra miles lower it. Without a tie band a long detour wins: from Denver to Chicago it picked a 1,339 mile route over a 1,006 mile one with less moderate weather. Averages within 0.05 of a level count as equal, so the drive time decides. The band is narrow on purpose: 99 moderate miles in 1,000 average 0.099, which is enough to lose to a route that is low the whole way.
* **Average risk is per mile.** Each mile counts its level from 0 (low) to 4 (no travel), and the total is divided by the route's miles.
* **The heatmap follows the roads.** Only the squares the roads pass through, plus one ring around them, get a forecast. The app uses the smallest squares that keep this to 150, so a plan and its heatmap fit Open-Meteo's minute limit. Squares sit on a 0.25 degree grid, so nearby trips share the cache, and are widened east to west so they look square on the map.
* **The selected route is coloured stretch by stretch.** The checkpoints are part of the drawn line, so each colour starts and stops exactly at a checkpoint, and the truck marker moves along the road.
* **The map does as little work as it can.** The map code loads after the form. Route shapes are simplified on the server to about 20 m and sent gzipped, so LA to New York is about 100 KB instead of 2.5 MB. Shapes and heatmap squares are sent to the map once per trip. Hovering a card or moving the slider changes only colour rules and the truck marker.
* **No database.** Nothing needs to be saved, so the API only keeps a cache in memory. Forecasts are cached for 30 minutes and place searches for a day. TomTom's routes are cached for 10 minutes, so changing only the checkpoint spacing plans LA to New York again in about 1 second instead of 15. Only 20 trips are kept, since the roads of a trip across the country take about 6 MB.

## Assumptions

* **Load weight is cargo only.** Routing adds 35,000 lb for an empty truck. The cargo limit is 45,000 lb, so the whole truck stays within the 80,000 lb US limit.
* **A value on a shared boundary takes the higher level.** Rain of exactly 0.25 in/hr is High. The brief's top rain and snow bands are strict, so 1.00 in/hr of rain is Severe and anything above is No Travel.
* **Severe miles include No Travel miles** when routes are compared.
* **Tiny differences don't decide.** Gaps under 0.1 mile, or under 0.05 in average risk, count as a tie.
* **Wind means sustained wind**, as the brief gives one wind value. Gusts are shown in the checkpoint popup but don't change the risk.
* **Times are shown in the browser's time zone**, with its short name.
* **Rain is rain plus showers** from Open-Meteo.
* **Arrival times assume the truck drives without stopping.** They come from TomTom's truck travel times. Rest breaks and driving hour limits are not modelled, as the brief doesn't ask for them.
* **The heatmap hours start at the departure hour**, not at the current time.
* **Departure can be from now to 13 days ahead**, so the 48-hour heatmap always fits in the forecast.
* **Places are in the United States.**
* **The map shows the checkpoints of the selected route.** Picking another card shows its checkpoints, which keeps three routes readable on one map.

## API

Base URL: `http://localhost:8000/api/v1`

| Method | Endpoint | Payload | Response |
| --- | --- | --- | --- |
| GET | `/places/?query=chicago` | None | `places` with `name`, `latitude` and `longitude` |
| POST | `/trip-plans/` | `{"origin": {"latitude": 34.05, "longitude": -118.24}, "destination": {"latitude": 41.88, "longitude": -87.63}, "departure": "2026-12-10T09:00:00Z", "load_lbs": 30000, "every_miles": 25}` | `routes`, each with `recommended`, `recommendation_reason`, `travel_advised`, `distance_miles`, `duration_seconds`, `arrival`, `miles_by_level`, `average_risk`, `path`, `checkpoints` and `stretches` (the level between two checkpoints and where that piece of `path` starts and ends) |
| POST | `/heatmap/` | `{"routes": [{"checkpoints": [{"latitude": 34.05, "longitude": -118.24}, ...]}], "departure": "2026-12-10T09:00:00Z", "load_lbs": 30000}` | `hours`, `latitude_step`, `longitude_step` and `cells`, each with a `risk_by_hour` list from 0 (low) to 4 (no travel) |

Invalid input returns 400 with the message under each field, for example `{"load_lbs": ["..."]}`. Other errors return `{"detail": "..."}`: 404 for an unknown endpoint, 422 when no truck route connects the places or the trip ends after the last forecast day, 429 when there are too many requests (with `Retry-After`), 502 when TomTom or Open-Meteo fails, 503 when Open-Meteo has reached its limit, with `Retry-After` when the wait is one minute, and 500 for anything unexpected.

## Security

* The TomTom key stays on the server. The browser only talks to this API.
* Every request is checked: coordinates in range, origin and destination different, load from 1 to 45,000 lb, spacing of 10, 25 or 50 miles, departure from now to 13 days ahead, at most 3 routes and 400 checkpoints per route for the heatmap.
* When TomTom or Open-Meteo fails, or anything else goes wrong, the client gets a short JSON message and the log gets the details.
* The page checks the top level shape of every API answer before using it.
* Each visitor can plan 60 trips an hour, load 60 heatmaps an hour and run 600 place searches an hour. Trip plans and heatmaps rejected for bad input don't count. The limits can be changed with `PLANNING_RATE`, `HEATMAP_RATE` and `PLACE_SEARCH_RATE`.
* API answers are sent with `Cache-Control: no-store`.
* Behind a proxy, `NUM_PROXIES` tells the rate limit which address is the client's, so a made up `X-Forwarded-For` header can't get around it.
* Nothing about the user is stored.
* The font is served from the app itself, not from Google Fonts.

## Project layout

* `backend/trips/risk.py`: risk levels, the brief's rules and the route ranking
* `backend/trips/routes.py`: checkpoints along a road and distances
* `backend/trips/services.py`: the trip planner that ties routing, weather and risk together
* `backend/trips/heatmap.py`: the squares around the roads and their hourly risk
* `backend/trips/tomtom.py`, `backend/trips/open_meteo.py`: the outside services
* `backend/trips/serializers.py`, `backend/trips/views.py`: request checks, response shapes and endpoints
* `frontend/src/components`: the form, route cards, map, heatmap layer and forecast slider
* `frontend/src/hooks`: loading the trip plan and the heatmap, cancelling old requests
* `frontend/src/lib/api.ts`: every API call
* `frontend/src/types/dto/trips.ts`: response and request types, named after the backend serializers
* `Dockerfile`: the production image

The form copies three limits from the backend by hand: 13 days ahead, 45,000 lb and three routes. The serializers still check them.

## Limitations

These come from the outside services and from the brief itself.

* **Open-Meteo's free plan allows 600 location lookups a minute, 5,000 an hour and 10,000 a day.** Normal trips use a fine weather grid of about 1 km. Very long trips switch to a coarser grid, which keeps a plan across the country inside the minute limit. If Open-Meteo still asks to wait, the heatmap tries again by itself after the wait it gives.
* **TomTom can return fewer than three truck routes** when the roads offer no real alternative, even after the eco and short searches. The page then says how many it found.
* **Open-Meteo forecasts 16 days, counted from midnight GMT today**, so a departure can be at most 13 days away. A very long drive leaving near that limit can end past the forecast; the app then asks for an earlier departure. Forecasts further out are also less certain.

## Production

`compose.yaml` is for development: Django's development server and the Vite dev server, with the code mounted from your disk.

The `Dockerfile` builds the production image. It builds the frontend, runs Django with Gunicorn as a user without root rights, and serves the page and its files through WhiteNoise from the same address as the API, so no CORS setup is needed. To try it:

```bash
docker build -t truck-routing .
docker run -p 8000:8000 -e DJANGO_SECRET_KEY=... -e DJANGO_ALLOWED_HOSTS=localhost -e TOMTOM_API_KEY=... truck-routing
```

Then open http://localhost:8000. On a host, set the same values plus `NUM_PROXIES=1` behind its proxy. The host's `PORT` is used when it sets one.

One Gunicorn process with four threads keeps the cache and rate limits shared. To run several processes, move both to Redis.
