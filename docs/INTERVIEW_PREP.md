# Technical Interview Preparation Guide

## 1. Elevator Pitch
*"I built the AI-Powered Emergency Evacuation System, a full-stack emergency evacuation and disaster response platform using React, TypeScript, FastAPI, WebSockets, SQLAlchemy, and Scikit-learn. Instead of computing naive shortest paths, it models multi-floor buildings as weighted 2D grid graphs and dynamically reroutes vulnerable occupants around spreading hazards using A* and Dijkstra while streaming telemetry over WebSockets."*

## 2. Key Architectural Decisions & Trade-offs
- **Safety-Weighted Graph Search (A\* vs. Dijkstra vs. BFS):**
  - *Why not BFS alone?* BFS minimizes hops (`O(V+E)`) and sends evacuees straight through smoke or toxic zones.
  - *Why A\* with Manhattan + vertical lower-bound heuristic?* Since minimum edge traversal cost is `1.0` per cell and `2.5` per floor transition, Manhattan distance is strictly **admissible** (never overestimates), guaranteeing optimal minimum-cost paths while exploring significantly fewer nodes than Dijkstra during real-time rerouting.
- **Congestion-Aware Exit Assignment:**
  - During route calculation, occupants are processed in **priority order** (`disabled/wheelchair/injured > elderly/child > women > standard`, plus hazard proximity). Each assigned route increments `exit.current_load`, increasing the exit penalty for subsequent occupants so exits don't bottleneck.
- **Simulation vs. Real Sensor Separation:**
  - All simulated hazards carry `is_simulated=True`, and ML risk classifiers (Random Forest vs. Gradient Boosting trained on synthetic data) carry explicit experimental notices so operators never confuse simulated projections with validated CFD fire physics or physical hardware alerts.
- **Relational Schema & Scalability:**
  - Normalized 20-table schema (`buildings`, `floors`, `grid_cells`, `exits`, `assembly_points`, `people`, `evacuation_sessions`, `evacuation_routes`, `hazards`, `hazard_events`, `sensors`, `sensor_readings`, `simulation_history`, `analytics_records`, `audit_logs`, etc.) runs on SQLite locally and switches to PostgreSQL via `DATABASE_URL`.
