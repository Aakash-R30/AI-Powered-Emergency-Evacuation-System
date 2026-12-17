# AI-Powered Emergency Evacuation System

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)
![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-1.5-F7931E?logo=scikitlearn&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-Pytest%20%26%20Vitest-22c55e)
![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel%20%2B%20Render-000000?logo=vercel)

---

## Live Demo

- **Live Web App:** https://frontend-three-lime-metkrsuglq.vercel.app
- **Live Backend API (Swagger UI):** https://ai-emergency-evacuation-api.onrender.com/docs
- **Demo Admin:** `admin@evacuation.ai` / `Admin@123`
- **Demo Coordinator:** `coordinator@evacuation.ai` / `Coord@123`

> *(Note: The backend is hosted on Render's free tier and sleeps after 15 minutes of inactivity; the first request after idle may take 30–50 seconds to wake up.)*

---

## 1. Project Overview

The **AI-Powered Emergency Evacuation System** is a full-stack emergency management and disaster response platform designed to compute the **safest** evacuation paths—not merely the shortest—for multi-floor buildings under dynamic, evolving disaster conditions.

It integrates a React + TypeScript real-time command dashboard, a FastAPI + WebSocket backend, a normalized relational database (SQLite for zero-config local development / PostgreSQL for production), graph-based pathfinding (BFS, Dijkstra, A*), dynamic hazard propagation, priority-based occupant scheduling, and scikit-learn experimental risk prediction models.

---

## 2. Problem Statement

Traditional static floor-plan signage and shortest-path algorithms ignore rapidly changing hazards, smoke propagation, exit saturation, structural blockages, and mobility differences among occupants. During emergencies such as fires, gas leaks, floods, or blackouts, sending everyone down the geometrically shortest route can lead occupants into dangerous bottlenecks or hazardous zones.

---

## 3. Project Objectives

- Represent multi-floor buildings (`5×5` up to `100×100` cells per floor) as dynamic weighted grid graphs with walls, obstacles, stairs, elevators, exits, and assembly points.
- Implement and benchmark **BFS**, **Dijkstra**, and **A\*** for safety-weighted route calculation and real-time rerouting.
- Model single and simultaneous dynamic hazards (`fire`, `flood`, `earthquake`, `gas_leakage`, `chemical_spill`, `blackout`) with configurable weights and propagation rates.
- Prioritize vulnerable occupants (`disabled`, `wheelchair`, `injured`, `elderly`, `child`, `women`, `standard`) with transparent, overrideable scoring.
- Provide experimental ML hazard risk modeling, crowd bottleneck analysis, a live-context AI Emergency Assistant, IoT sensor ingestion, QR check-in, and exportable PDF/CSV reports.

---

## 4. Key Features

- **Multi-Floor Interactive Evacuation Map:** Real-time 2D grid visualization with hazard heatmaps, primary & alternative route overlays, crowd density counters, sensor status indicators, and simulation replay scrubbing.
- **Graph Pathfinding & Comparison Dashboard:** Live side-by-side comparison of BFS, Dijkstra, and A* across distance, risk score, estimated time, nodes explored, and execution latency.
- **Dynamic Hazard Simulation Engine:** Configurable hazard injection, adjustable simulation speeds (`0.5x`–`4x`), elevator lockout during blackouts, and clear separation between simulated predictions and physical sensor readings.
- **Priority-Based Evacuation Queue:** Congestion-aware exit assignment, assisted evacuation flagging, coordinator priority tier overrides, and scannable QR-code assembly point check-in.
- **IoT Sensor Gateway & Real-Time WebSockets:** Supports smoke, temperature, gas, water-level, and motion sensors with automatic threshold alerts pushed over `/ws/{building_id}`.
- **Analytics, Reporting & Voice Alerts:** Recharts dashboards, downloadable CSV and ReportLab PDF reports, printable views, audit logs, offline map caching, and optional browser voice alerts.

---

## 5. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Recharts, Lucide React, `qrcode.react`, Vitest |
| **Backend** | Python 3.11, FastAPI, Uvicorn, WebSockets, SQLAlchemy ORM, Pydantic v2, PyJWT, bcrypt, ReportLab |
| **Database** | SQLite (default local development), PostgreSQL (production/Docker), Alembic migrations |
| **AI / ML** | Scikit-learn (Random Forest & Gradient Boosting), Pandas, NumPy, Joblib, NetworkX |
| **DevOps & QA** | Docker, Docker Compose, Pytest, Vitest, Git |

---

## 6. System Architecture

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

Further architectural diagrams and flowcharts are available in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 7. Frontend Architecture

Organized cleanly inside `frontend/src/`:
- `pages/`: 10 operational views (`LandingPage`, `AuthPage`, `DashboardPage`, `BuildingManagementPage`, `LiveEvacuationMapPage`, `DisasterSimulationPage`, `EvacuationManagementPage`, `AnalyticsReportsPage`, `AIAssistantPage`, `SettingsPage`).
- `components/`: Reusable `Layout` (command header, critical alert banner, voice toggle, WS indicator), `GridMap` (interactive spatial renderer + SVG routes), and `QRCheckInModal`.
- `context/`: `AuthContext` (JWT session management) and `AppContext` (WebSocket telemetry listener + offline `localStorage` fallback).
- `services/api.ts`: Typed REST client communicating directly with FastAPI endpoints.

---

## 8. Backend Architecture

Organized cleanly inside `backend/app/`:
- `api/`: Modular FastAPI routers (`auth`, `buildings`, `people`, `hazards`, `evacuation`, `sensors`, `analytics`, `ai_routes`, `settings_routes`).
- `algorithms/`: `BuildingGridGraph`, `run_bfs`, `run_dijkstra`, `run_astar`, and `find_route_with_alternative`.
- `simulations/`: `hazard_engine.py` for spatial hazard spread and `GridCell` risk synchronization.
- `services/`: `evacuation_service.py`, `priority_service.py`, and `report_service.py` (CSV & PDF generation).
- `ai/`: `risk_predictor.py`, `crowd_predictor.py`, `route_recommender.py`, and `assistant.py`.
- `core/`: Settings, JWT/bcrypt security, RBAC guards, and structured JSON logging.

---

## 9. Database Design

Normalized 20-table relational schema defined in [backend/app/models/domain.py](backend/app/models/domain.py):
- **Auth & Audit:** `roles`, `users`, `audit_logs`, `system_configs`
- **Spatial Layout:** `buildings`, `floors`, `grid_cells`, `exits`, `assembly_points`, `obstacles`
- **Evacuation & Simulation:** `people`, `evacuation_sessions`, `evacuation_routes`, `simulation_history`, `analytics_records`
- **Hazards & Sensors:** `hazards`, `hazard_events`, `sensors`, `sensor_readings`, `notifications`

---

## 10. AI / ML Implementation

- **Experimental Risk Prediction:** Trained in [ml/training/train_risk_models.py](ml/training/train_risk_models.py) on 3,600 synthetic emergency samples using hazard type, intensity, distance from source, elapsed time, ventilation index, temperature delta, and local crowd density. Evaluates `RandomForestClassifier` vs. `GradientBoostingClassifier` across accuracy, precision, recall, F1-score, and 4×4 confusion matrices.
  > **Disclaimer:** Models are trained on synthetic simulation data for experimental estimation only and are not validated physical disaster models.
- **Crowd Congestion Analysis:** Computes per-cell density, 3×3 neighborhood bottlenecks, and exit wait-time estimates.
- **Grounded AI Assistant:** Answers operational queries (`Which exit is safest?`, `Which floor is most dangerous?`, `Which people need assistance?`) strictly from live database state without inventing routes. Optional OpenAI synthesis can be configured via `OPENAI_API_KEY`.

---

## 11. BFS, Dijkstra, and A* Explanations

1. **Breadth-First Search (BFS):** Unweighted shortest-hop baseline ($O(V + E)$). Useful for comparing pure geometric distance, but does not penalize hazard risk or crowd congestion.
2. **Dijkstra's Algorithm:** Weighted shortest-path search ($O((V + E)\log V)$) minimizing cumulative traversal cost, hazard risk score, cell crowd density, and exit saturation.
3. **A\* Search:** Informed weighted search using an admissible Manhattan + vertical connector lower-bound heuristic ($h(n)$ never overestimates actual minimum step cost), finding minimum-risk routes while exploring fewer nodes for fast dynamic rerouting.

---

## 12. Hazard Simulation & Priority-Based Evacuation

- **Hazard Simulation:** Supports configurable weights (`fire: 5`, `flood: 4`, `earthquake: 3`, `gas_leakage: 6`, `blackout: 2`, `chemical_spill: 5`), dynamic radius expansion, intensity escalation, and automatic route recalculation.
- **Priority Scheduling:** Combines mobility tier (`disabled > wheelchair > injured > elderly > child > women > standard`), medical assistance flags, hazard proximity, exit distance, and crowd density—with full transparency and coordinator override support.

---

## 13. Installation & Environment Setup

### Prerequisites
- Python 3.11+
- Node.js 20+ (with `npm`)

### Environment Variables
Copy `.env.example` to `backend/.env` and customize secrets before production use:
```powershell
copy .env.example backend\.env
```

### Backend & ML Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ..\ml\training\train_risk_models.py
```

### Frontend Setup
```powershell
cd frontend
npm install
```
*(On Windows PowerShell with restricted script policies, use `npm.cmd install`.)*

---

## 14. How to Run the Application

### Option A — One-Command Launcher (Windows)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1
```
Or double-click `scripts\start_dev.bat`.

### Option B — Manual Terminals
**Backend:**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
**Frontend:**
```powershell
cd frontend
npm.cmd run dev
```

### Option C — Docker Compose
```powershell
docker compose up --build
```

### Access URLs & Demo Credentials
- **Frontend:** `http://localhost:5173`
- **API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- **Demo Admin:** `admin@evacuation.ai` / `Admin@123`
- **Demo Coordinator:** `coordinator@evacuation.ai` / `Coord@123`

---

## 15. API Documentation & Screenshots

- Complete endpoint reference: [docs/API_DOCS.md](docs/API_DOCS.md)
- Live interactive OpenAPI UI: `http://127.0.0.1:8000/docs`
- Walkthrough guide: [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md)

*Screenshots:* Launch the application locally and navigate to `/dashboard`, `/map`, `/simulation`, `/analytics`, and `/assistant` to capture live command-center views for your portfolio.

---

## 16. Testing Instructions

```powershell
# Backend unit, algorithm, WebSocket & E2E API tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend component tests & TypeScript production build
cd frontend
npm.cmd test
npm.cmd run build
```

---

## 17. Future Enhancements

- CAD DXF and BIM/IFC floor-plan import pipelines.
- Live MQTT / BACnet physical IoT hardware sensor connectors.
- Multi-building campus-wide outdoor assembly routing.

---

## 18. Author & Project Information

- **Author:** Aakash Rai
- **Project:** AI-Powered Emergency Evacuation System
- **Note:** Hazard propagation and synthetic-trained ML risk predictions are simulation tools for planning and demonstration purposes and are not validated life-safety hardware systems.
