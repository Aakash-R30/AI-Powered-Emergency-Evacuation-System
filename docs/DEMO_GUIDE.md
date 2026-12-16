# Project Demonstration Guide

Follow this 5-minute walkthrough to demonstrate every capability end-to-end:

1. **Landing & Authentication (`/`, `/auth`)**:
   - Open `http://localhost:5173`, click **Launch Command Center** or **Sign In**.
   - Click the **Coordinator** demo card (`coordinator@evacuation.ai` / `Coord@123`) and sign in.

2. **Dashboard Overview (`/dashboard`)**:
   - Inspect live metrics for **Metro General Hospital** (12 occupants across 2 floors, 1 simulated fire hazard on Floor 2, 3 open exits, live IoT smoke/temperature sensor alerts).
   - Switch to **Floor 2** on the spatial grid to observe the simulated fire footprint and active A* routes descending via stairs/elevator.

3. **Live Evacuation Map & Algorithm Comparison (`/map`)**:
   - Toggle between **BFS**, **Dijkstra**, and **A\*** to show how BFS ignores risk while Dijkstra/A* route safely around the fire zone.
   - Click any Tier 1 occupant (pink pin, e.g. Eleanor Vance - Wheelchair) to inspect primary and alternative routes, then click **Animate Crowd** to watch real-time movement.
   - Click **Replay** to scrub through recorded simulation ticks.

4. **Multi-Hazard Disaster Simulation (`/simulation`)**:
   - Click a cell near the West stairwell and inject a **Gas Leakage** or **Blackout** hazard.
   - Observe the critical alert banner, automatic WebSocket refresh, and immediate dynamic rerouting (with elevators disabled during blackout).

5. **Priority Queue & QR Check-In (`/evacuation`)**:
   - Filter occupants by priority tier, override an occupant's priority tier, or click **QR Pass** to view and confirm a QR check-in.

6. **Analytics, ML Models & Reports (`/analytics`)**:
   - Review the side-by-side BFS vs. Dijkstra vs. A* comparison charts, Random Forest vs. Gradient Boosting confusion matrices, run a live experimental risk prediction, and export **PDF** or **CSV** reports.

7. **AI Emergency Assistant (`/assistant`)**:
   - Click *"Which exit is safest?"* or *"Which people need assistance?"* to verify live database-grounded answers.
