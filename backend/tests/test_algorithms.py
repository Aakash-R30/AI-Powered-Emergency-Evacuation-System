from app.algorithms.pathfinding import (
    BuildingGridGraph,
    CellNode,
    ExitTarget,
    run_astar,
    run_bfs,
    run_dijkstra,
)


def _make_grid(rows=8, cols=8, walls=None, risks=None):
    walls = walls or set()
    risks = risks or {}
    cells = {}
    for r in range(rows):
        for c in range(cols):
            is_wall = (r, c) in walls
            cells[(1, r, c)] = CellNode(
                floor_number=1,
                floor_id=1,
                row=r,
                col=c,
                cell_type="wall" if is_wall else ("exit" if (r, c) == (0, cols - 1) else "walkable"),
                risk_score=risks.get((r, c), 0.0),
                is_blocked=is_wall,
            )
    exits = [
        ExitTarget(
            exit_id=1,
            name="Main Exit",
            floor_number=1,
            floor_id=1,
            row=0,
            col=cols - 1,
            capacity=30,
            current_load=0,
            is_accessible=True,
            is_blocked=False,
        )
    ]
    return BuildingGridGraph(cells=cells, exits=exits), walls


def test_bfs_dijkstra_astar_never_include_blocked_cells():
    walls = {(r, 3) for r in range(0, 7)}  # wall barrier leaving only (7,3) open
    graph, blocked = _make_grid(rows=8, cols=8, walls=walls)
    start = (1, 1, 1)

    for runner in (run_bfs, run_dijkstra, run_astar):
        res = runner(graph, start)
        assert res.found is True, f"{runner.__name__} failed to find valid path"
        coords = {(step["row"], step["col"]) for step in res.path}
        assert coords.isdisjoint(blocked), f"{runner.__name__} traversed blocked wall cells!"
        assert res.path[0]["row"] == 1 and res.path[0]["col"] == 1
        assert res.path[-1]["row"] == 0 and res.path[-1]["col"] == 7


def test_dijkstra_and_astar_avoid_high_risk_cells_unlike_bfs():
    # Direct top corridor (row 1) is shorter but has severe fire risk; row 4 is longer but safe
    risks = {(1, c): 85.0 for c in range(2, 7)}
    risks.update({(0, c): 85.0 for c in range(2, 7)})
    graph, _ = _make_grid(rows=6, cols=8, risks=risks)
    start = (1, 1, 1)

    bfs_res = run_bfs(graph, start)
    dijk_res = run_dijkstra(graph, start)
    astar_res = run_astar(graph, start)

    assert bfs_res.found and dijk_res.found and astar_res.found
    # Weighted algorithms must achieve strictly lower total risk than unweighted BFS
    assert dijk_res.total_risk < bfs_res.total_risk
    assert astar_res.total_risk < bfs_res.total_risk


def test_multifloor_and_blackout_disables_elevator():
    cells = {}
    for fl in (1, 2):
        for r in range(5):
            for c in range(5):
                cells[(fl, r, c)] = CellNode(floor_number=fl, floor_id=fl, row=r, col=c)
    # Stairs at (4,4), Elevator at (0,0)
    cells[(2, 0, 0)].cell_type = "elevator"
    cells[(2, 0, 0)].connector_target_floor = 1
    cells[(1, 0, 0)].cell_type = "elevator"
    cells[(1, 0, 0)].connector_target_floor = 2

    cells[(2, 4, 4)].cell_type = "stairs"
    cells[(2, 4, 4)].connector_target_floor = 1
    cells[(1, 4, 4)].cell_type = "stairs"
    cells[(1, 4, 4)].connector_target_floor = 2

    cells[(1, 0, 4)].cell_type = "exit"
    exits = [
        ExitTarget(1, "F1 Exit", 1, 1, 0, 4, 20, 0, True, False),
    ]

    # Normal power: wheelchair avoids stairs and uses elevator (0,0)
    g_normal = BuildingGridGraph(cells=cells, exits=exits, blackout_active=False)
    res_elev = run_astar(g_normal, (2, 0, 1), avoid_stairs=True)
    assert res_elev.found is True
    assert any(s["cell_type"] == "elevator" for s in res_elev.path)

    # Blackout active: elevator disabled -> avoid_stairs fails, normal traversal uses stairs
    g_blackout = BuildingGridGraph(cells=cells, exits=exits, blackout_active=True)
    res_blocked = run_astar(g_blackout, (2, 0, 1), avoid_stairs=True)
    assert res_blocked.found is False
    res_stairs = run_astar(g_blackout, (2, 0, 1), avoid_stairs=False)
    assert res_stairs.found is True
    assert any(s["cell_type"] == "stairs" for s in res_stairs.path)
