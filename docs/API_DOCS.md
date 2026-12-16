# REST & WebSocket API Reference

Interactive OpenAPI/Swagger documentation is served live at `http://127.0.0.1:8000/docs`.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register a coordinator, responder, or viewer account.
- `POST /api/auth/login` — Authenticate with email/password and obtain JWT bearer token.
- `GET /api/auth/me` — Retrieve authenticated user profile.
- `GET /api/auth/users` — List users (admin/coordinator).
- `PATCH /api/auth/users/{user_id}/role` — Update user role (admin).

## Buildings & Floor Grid (`/api/buildings`)
- `GET /api/buildings` — List all buildings with occupant/hazard/exit counts.
- `POST /api/buildings` — Create multi-floor building (`5x5` to `100x100` grid).
- `GET /api/buildings/{id}` — Full spatial state (floors, grid cells, exits, people, hazards, sensors, active routes).
- `PUT /api/buildings/floors/{floor_id}/grid` — Edit cells (`wall`, `obstacle`, `walkable`, `exit`, `stairs`, `elevator`).
- `PATCH /api/buildings/exits/{exit_id}` — Toggle exit blocked/open state and capacity.

## People & Priority (`/api/people`)
- `GET /api/people?building_id=...` — Priority-sorted occupant manifest.
- `POST /api/people` — Place occupant on a walkable cell.
- `PUT /api/people/{id}` — Update location, status, assistance flag, or coordinator `priority_override`.
- `POST /api/people/checkin/{qr_token}` — QR-code evacuation assembly check-in.

## Hazards & Simulation (`/api/hazards`)
- `GET /api/hazards?building_id=...` — Active and historical hazards.
- `POST /api/hazards` — Inject hazard (`fire`, `flood`, `earthquake`, `gas_leakage`, `blackout`, `chemical_spill`) and trigger A* rerouting.
- `POST /api/hazards/simulate` — Advance spatial hazard propagation by N steps.

## Evacuation Engine (`/api/evacuation`)
- `POST /api/evacuation/start` — Start evacuation session using `bfs`, `dijkstra`, or `astar`.
- `POST /api/evacuation/calculate-routes` — Compute primary & alternative routes.
- `POST /api/evacuation/reroute` — Force dynamic route recalculation.
- `POST /api/evacuation/step` — Advance simulation ticks (propagates hazards, moves occupants, records replay snapshot).
- `GET /api/evacuation/replay/{building_id}` — Retrieve recorded simulation replay frames & event timeline.

## Sensors, Analytics, Reports & AI
- `GET /api/sensors?building_id=...`, `POST /api/sensors`, `POST /api/sensors/readings`, `POST /api/sensors/simulate/{building_id}`
- `GET /api/analytics/overview?building_id=...`, `GET /api/analytics/algorithms?building_id=...`
- `GET /api/analytics/reports/{building_id}/csv`, `GET /api/analytics/reports/{building_id}/pdf`
- `POST /api/ai/predict-risk`, `GET /api/ai/model-metrics`, `GET /api/ai/crowd-density/{building_id}`, `POST /api/ai/recommend-route`, `POST /api/ai/assistant`
- `WS /ws/{building_id}` — Real-time JSON event stream (`hazard_detected`, `simulation_step`, `sensor_reading`, `person_evacuated`).
