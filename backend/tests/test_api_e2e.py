def _login(client, email, password):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_and_rbac_flow(client):
    # Register new coordinator
    reg = client.post(
        "/api/auth/register",
        json={"email": "testcoord@evacuation.ai", "full_name": "Test Coord", "password": "Password123", "role": "coordinator"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "testcoord@evacuation.ai"

    # Admin login
    admin_hdr = _login(client, "admin@evacuation.ai", "Admin@123")
    users = client.get("/api/auth/users", headers=admin_hdr)
    assert users.status_code == 200
    assert len(users.json()) >= 2


def test_full_end_to_end_evacuation_workflow(client):
    coord_hdr = _login(client, "coordinator@evacuation.ai", "Coord@123")

    # 1. Create a new building
    b_resp = client.post(
        "/api/buildings",
        headers=coord_hdr,
        json={"name": "Test Research Lab", "building_type": "university", "grid_rows": 10, "grid_cols": 12, "num_floors": 1},
    )
    assert b_resp.status_code == 201
    bid = b_resp.json()["id"]

    detail = client.get(f"/api/buildings/{bid}").json()
    floor_id = detail["floors"][0]["id"]

    # 2. Add two people with different priorities
    p1 = client.post(
        "/api/people",
        headers=coord_hdr,
        json={"building_id": bid, "floor_id": floor_id, "name": "Alice Wheelchair", "mobility_category": "wheelchair", "assistance_required": True, "row": 7, "col": 3},
    )
    assert p1.status_code == 200
    p2 = client.post(
        "/api/people",
        headers=coord_hdr,
        json={"building_id": bid, "floor_id": floor_id, "name": "Bob Standard", "mobility_category": "standard", "assistance_required": False, "row": 5, "col": 8},
    )
    assert p2.status_code == 200

    # 3. Trigger a simulated fire hazard near Bob
    haz = client.post(
        "/api/hazards",
        headers=coord_hdr,
        json={"building_id": bid, "floor_id": floor_id, "hazard_type": "fire", "severity": "high", "intensity": 0.85, "spread_radius": 2.0, "origin_row": 3, "origin_col": 6, "is_simulated": True},
    )
    assert haz.status_code == 200
    assert haz.json()["rerouted"] == 2

    # 4. Compare BFS, Dijkstra, A*
    comp = client.get(f"/api/analytics/algorithms?building_id={bid}")
    assert comp.status_code == 200
    algos = comp.json()["algorithms"]
    assert set(algos.keys()) == {"bfs", "dijkstra", "astar"}
    assert algos["astar"]["routes_found"] == 2

    # 5. Start evacuation & step simulation
    start = client.post("/api/evacuation/start", headers=coord_hdr, json={"building_id": bid, "algorithm": "astar"})
    assert start.status_code == 200

    step = client.post(
        "/api/evacuation/step",
        headers=coord_hdr,
        json={"building_id": bid, "steps": 2, "speed_multiplier": 1.0, "advance_hazards": True},
    )
    assert step.status_code == 200
    assert step.json()["tick"] >= 2

    # 6. Complete evacuation and export CSV & PDF
    comp_evac = client.post("/api/evacuation/complete", headers=coord_hdr, json={"building_id": bid})
    assert comp_evac.status_code == 200
    assert comp_evac.json()["total_evacuated"] == 2

    csv_resp = client.get(f"/api/analytics/reports/{bid}/csv")
    assert csv_resp.status_code == 200
    assert "Alice Wheelchair" in csv_resp.text

    pdf_resp = client.get(f"/api/analytics/reports/{bid}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"


def test_ai_ml_sensors_and_assistant(client):
    # Test ML risk prediction & metrics
    metrics = client.get("/api/ai/model-metrics")
    assert metrics.status_code == 200
    assert "random_forest" in metrics.json()["models"]
    assert "gradient_boosting" in metrics.json()["models"]

    pred = client.post(
        "/api/ai/predict-risk",
        json={"hazard_type": "gas_leakage", "intensity": 0.9, "distance_from_source": 1.5, "time_since_detection_min": 5.0},
    )
    assert pred.status_code == 200
    assert pred.json()["predicted_level"] in ("low", "medium", "high", "critical")
    assert pred.json()["is_experimental_synthetic"] is True

    # Test AI Assistant on seeded building 1
    ai_resp = client.post("/api/ai/assistant", json={"building_id": 1, "question": "Which exit is safest?"})
    assert ai_resp.status_code == 200
    assert "safest exit" in ai_resp.json()["answer"].lower() or "exit" in ai_resp.json()["answer"].lower()

    # Test sensor reading alert
    sensors = client.get("/api/sensors?building_id=1").json()
    assert len(sensors) >= 1
    sid = sensors[0]["id"]
    reading = client.post("/api/sensors/readings", json={"sensor_id": sid, "value": 99.5, "is_simulated": False})
    assert reading.status_code == 200
    assert reading.json()["is_anomaly"] is True
