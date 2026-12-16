# System Architecture, ER Diagram & Algorithm Flowcharts

## 1. High-Level System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind UI"] -->|REST + JWT| API["FastAPI Backend"]
    UI <-->|Real-Time Telemetry| WS["WebSocket Hub (/ws/{building_id})"]
    IOT["IoT Sensors / Simulator"] -->|POST /api/sensors/readings| API
    API --> ENG["Evacuation Engine (BFS / Dijkstra / A*)"]
    API --> HAZ["Dynamic Hazard Propagation Engine"]
    API --> PRI["Priority Scheduler"]
    API --> AI["ML Risk Predictor & AI Assistant"]
    ENG --> DB[(SQLite / PostgreSQL via SQLAlchemy)]
    HAZ --> DB
    PRI --> DB
    AI --> ML["Joblib RF & GB Models"]
```

## 2. Database Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o{ BUILDINGS : creates
    USERS ||--o{ AUDIT_LOGS : records
    BUILDINGS ||--o{ FLOORS : contains
    BUILDINGS ||--o{ ASSEMBLY_POINTS : has
    BUILDINGS ||--o{ EXITS : provides
    BUILDINGS ||--o{ PEOPLE : houses
    BUILDINGS ||--o{ HAZARDS : experiences
    BUILDINGS ||--o{ SENSORS : monitors
    BUILDINGS ||--o{ EVACUATION_SESSIONS : runs
    FLOORS ||--o{ GRID_CELLS : composed_of
    FLOORS ||--o{ OBSTACLES : contains
    PEOPLE ||--o{ EVACUATION_ROUTES : assigned
    EVACUATION_SESSIONS ||--o{ EVACUATION_ROUTES : tracks
    EVACUATION_SESSIONS ||--o{ SIMULATION_HISTORY : snapshots
    EVACUATION_SESSIONS ||--o{ ANALYTICS_RECORDS : benchmarks
    HAZARDS ||--o{ HAZARD_EVENTS : logs
    SENSORS ||--o{ SENSOR_READINGS : emits
```

## 3. Evacuation Pathfinding Flowchart (A* Safety-Weighted Rerouting)

```mermaid
flowchart TD
    A["Start: Hazard / Sensor / Grid Event"] --> B["Sync GridCell Risk & Blocked Status"]
    B --> C["Recalculate Occupant Priority Queue"]
    C --> D{"Next Un-evacuated Occupant"}
    D -->|Wheelchair/Disabled| E["Filter Accessible Exits & Avoid Stairs (unless blackout fallback)"]
    D -->|Standard/Other| F["Allow All Unblocked Exits & Stairs"]
    E --> G["Run Weighted A* with Admissible Heuristic h(n)"]
    F --> G
    G --> H{"Path Found?"}
    H -->|Yes| I["Assign Primary + Alternative Route & Increment Exit Load"]
    H -->|No| J["Mark Occupant Trapped & Emit Critical Alert"]
    I --> K{"More Occupants?"}
    J --> K
    K -->|Yes| D
    K -->|No| L["Persist Routes, Analytics & Broadcast WebSocket Update"]
```
