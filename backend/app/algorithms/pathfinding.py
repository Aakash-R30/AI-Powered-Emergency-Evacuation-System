import heapq
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

NodeKey = Tuple[int, int, int]  # (floor_number, row, col)


@dataclass
class CellNode:
    floor_number: int
    floor_id: int
    row: int
    col: int
    cell_type: str = "walkable"
    risk_score: float = 0.0
    crowd_count: int = 0
    is_blocked: bool = False
    connector_target_floor: Optional[int] = None


@dataclass
class ExitTarget:
    exit_id: int
    name: str
    floor_number: int
    floor_id: int
    row: int
    col: int
    capacity: int
    current_load: int
    is_accessible: bool
    is_blocked: bool


@dataclass
class PathResult:
    algorithm: str
    found: bool
    path: List[Dict] = field(default_factory=list)
    exit_id: Optional[int] = None
    exit_name: Optional[str] = None
    distance: float = 0.0
    estimated_time: float = 0.0
    total_risk: float = 0.0
    nodes_explored: int = 0
    execution_time_ms: float = 0.0


class BuildingGridGraph:
    """Multi-floor 2D grid graph representation for evacuation pathfinding."""

    def __init__(
        self,
        cells: Dict[NodeKey, CellNode],
        exits: List[ExitTarget],
        blackout_active: bool = False,
    ):
        self.cells = cells
        self.exits = exits
        self.blackout_active = blackout_active
        self.exit_lookup: Dict[NodeKey, ExitTarget] = {
            (e.floor_number, e.row, e.col): e for e in exits if not e.is_blocked
        }

    def is_walkable(self, key: NodeKey, avoid_stairs: bool = False) -> bool:
        cell = self.cells.get(key)
        if not cell:
            return False
        if cell.is_blocked or cell.cell_type in ("wall", "obstacle"):
            return False
        if cell.cell_type == "elevator" and self.blackout_active:
            return False
        if avoid_stairs and cell.cell_type == "stairs":
            return False
        return True

    def neighbors(self, key: NodeKey, avoid_stairs: bool = False) -> List[Tuple[NodeKey, float]]:
        fl, r, c = key
        result: List[Tuple[NodeKey, float]] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nk = (fl, r + dr, c + dc)
            if self.is_walkable(nk, avoid_stairs=avoid_stairs):
                result.append((nk, 1.0))

        # Vertical connectors (stairs / elevator)
        curr = self.cells.get(key)
        if curr and curr.cell_type in ("stairs", "elevator") and curr.connector_target_floor is not None:
            nk = (curr.connector_target_floor, r, c)
            if self.is_walkable(nk, avoid_stairs=avoid_stairs):
                step_cost = 2.5 if curr.cell_type == "elevator" else 3.5
                result.append((nk, step_cost))
        return result

    def edge_weight(
        self,
        src: NodeKey,
        dst: NodeKey,
        base_cost: float,
        risk_weight: float = 1.5,
        crowd_weight: float = 0.8,
        extra_penalties: Optional[Dict[NodeKey, float]] = None,
    ) -> float:
        cell = self.cells[dst]
        risk_penalty = (cell.risk_score / 10.0) * risk_weight
        crowd_penalty = cell.crowd_count * crowd_weight
        exit_load_penalty = 0.0
        if dst in self.exit_lookup:
            ex = self.exit_lookup[dst]
            if ex.capacity > 0:
                ratio = ex.current_load / ex.capacity
                exit_load_penalty = max(0.0, ratio - 0.5) * 8.0
        extra = extra_penalties.get(dst, 0.0) if extra_penalties else 0.0
        return base_cost + risk_penalty + crowd_penalty + exit_load_penalty + extra

    def heuristic(self, key: NodeKey, valid_exits: List[ExitTarget]) -> float:
        if not valid_exits:
            return 0.0
        fl, r, c = key
        # Admissible lower bound: Manhattan distance + min vertical step cost (2.5 per floor difference)
        return min(
            abs(r - ex.row) + abs(c - ex.col) + (2.5 if fl != ex.floor_number else 0.0)
            for ex in valid_exits
        )


def _reconstruct_path(
    came_from: Dict[NodeKey, Optional[NodeKey]],
    end_key: NodeKey,
    graph: BuildingGridGraph,
) -> Tuple[List[Dict], float, float]:
    chain: List[NodeKey] = []
    cur: Optional[NodeKey] = end_key
    while cur is not None:
        chain.append(cur)
        cur = came_from.get(cur)
    chain.reverse()

    path_list: List[Dict] = []
    total_risk = 0.0
    distance = 0.0
    for idx, k in enumerate(chain):
        cell = graph.cells[k]
        total_risk += cell.risk_score
        if idx > 0:
            prev = chain[idx - 1]
            distance += 3.0 if prev[0] != k[0] else 1.0
        path_list.append(
            {
                "floor_id": cell.floor_id,
                "floor_number": cell.floor_number,
                "row": cell.row,
                "col": cell.col,
                "cell_type": cell.cell_type,
                "risk": round(cell.risk_score, 2),
            }
        )
    return path_list, round(distance, 2), round(total_risk, 2)


def _get_valid_exits(
    graph: BuildingGridGraph,
    require_accessible: bool = False,
    excluded_exit_ids: Optional[Set[int]] = None,
) -> List[ExitTarget]:
    exits = [
        e
        for e in graph.exits
        if not e.is_blocked
        and (not require_accessible or e.is_accessible)
        and (not excluded_exit_ids or e.exit_id not in excluded_exit_ids)
    ]
    if not exits and require_accessible:
        # Fallback to any unblocked exit if no accessible exits are unblocked
        exits = [
            e
            for e in graph.exits
            if not e.is_blocked and (not excluded_exit_ids or e.exit_id not in excluded_exit_ids)
        ]
    return exits


def run_bfs(
    graph: BuildingGridGraph,
    start: NodeKey,
    mobility_speed: float = 1.2,
    require_accessible: bool = False,
    avoid_stairs: bool = False,
    excluded_exit_ids: Optional[Set[int]] = None,
) -> PathResult:
    t0 = time.perf_counter()
    valid_exits = _get_valid_exits(graph, require_accessible, excluded_exit_ids)
    exit_keys = {(e.floor_number, e.row, e.col): e for e in valid_exits}

    if not graph.is_walkable(start, avoid_stairs=False) or not exit_keys:
        return PathResult(algorithm="bfs", found=False, execution_time_ms=round((time.perf_counter() - t0) * 1000, 3))

    queue = deque([start])
    came_from: Dict[NodeKey, Optional[NodeKey]] = {start: None}
    explored = 0

    while queue:
        curr = queue.popleft()
        explored += 1
        if curr in exit_keys:
            ex = exit_keys[curr]
            path, dist, risk = _reconstruct_path(came_from, curr, graph)
            est_time = round(dist / max(0.3, mobility_speed), 2)
            return PathResult(
                algorithm="bfs",
                found=True,
                path=path,
                exit_id=ex.exit_id,
                exit_name=ex.name,
                distance=dist,
                estimated_time=est_time,
                total_risk=risk,
                nodes_explored=explored,
                execution_time_ms=round((time.perf_counter() - t0) * 1000, 3),
            )

        for nxt, _ in graph.neighbors(curr, avoid_stairs=avoid_stairs):
            if nxt not in came_from:
                came_from[nxt] = curr
                queue.append(nxt)

    return PathResult(
        algorithm="bfs",
        found=False,
        nodes_explored=explored,
        execution_time_ms=round((time.perf_counter() - t0) * 1000, 3),
    )


def run_dijkstra(
    graph: BuildingGridGraph,
    start: NodeKey,
    mobility_speed: float = 1.2,
    require_accessible: bool = False,
    avoid_stairs: bool = False,
    risk_weight: float = 1.5,
    crowd_weight: float = 0.8,
    extra_penalties: Optional[Dict[NodeKey, float]] = None,
    excluded_exit_ids: Optional[Set[int]] = None,
) -> PathResult:
    t0 = time.perf_counter()
    valid_exits = _get_valid_exits(graph, require_accessible, excluded_exit_ids)
    exit_keys = {(e.floor_number, e.row, e.col): e for e in valid_exits}

    if not graph.is_walkable(start, avoid_stairs=False) or not exit_keys:
        return PathResult(algorithm="dijkstra", found=False, execution_time_ms=round((time.perf_counter() - t0) * 1000, 3))

    pq: List[Tuple[float, NodeKey]] = [(0.0, start)]
    dist_map: Dict[NodeKey, float] = {start: 0.0}
    came_from: Dict[NodeKey, Optional[NodeKey]] = {start: None}
    visited: Set[NodeKey] = set()
    explored = 0

    while pq:
        cost, curr = heapq.heappop(pq)
        if curr in visited:
            continue
        visited.add(curr)
        explored += 1

        if curr in exit_keys:
            ex = exit_keys[curr]
            path, dist, risk = _reconstruct_path(came_from, curr, graph)
            est_time = round((dist / max(0.3, mobility_speed)) + (risk * 0.05), 2)
            return PathResult(
                algorithm="dijkstra",
                found=True,
                path=path,
                exit_id=ex.exit_id,
                exit_name=ex.name,
                distance=dist,
                estimated_time=est_time,
                total_risk=risk,
                nodes_explored=explored,
                execution_time_ms=round((time.perf_counter() - t0) * 1000, 3),
            )

        for nxt, base_cost in graph.neighbors(curr, avoid_stairs=avoid_stairs):
            if nxt in visited:
                continue
            step = graph.edge_weight(
                curr,
                nxt,
                base_cost,
                risk_weight=risk_weight,
                crowd_weight=crowd_weight,
                extra_penalties=extra_penalties,
            )
            new_cost = cost + step
            if new_cost < dist_map.get(nxt, float("inf")):
                dist_map[nxt] = new_cost
                came_from[nxt] = curr
                heapq.heappush(pq, (new_cost, nxt))

    return PathResult(
        algorithm="dijkstra",
        found=False,
        nodes_explored=explored,
        execution_time_ms=round((time.perf_counter() - t0) * 1000, 3),
    )


def run_astar(
    graph: BuildingGridGraph,
    start: NodeKey,
    mobility_speed: float = 1.2,
    require_accessible: bool = False,
    avoid_stairs: bool = False,
    risk_weight: float = 1.8,
    crowd_weight: float = 0.9,
    extra_penalties: Optional[Dict[NodeKey, float]] = None,
    excluded_exit_ids: Optional[Set[int]] = None,
) -> PathResult:
    t0 = time.perf_counter()
    valid_exits = _get_valid_exits(graph, require_accessible, excluded_exit_ids)
    exit_keys = {(e.floor_number, e.row, e.col): e for e in valid_exits}

    if not graph.is_walkable(start, avoid_stairs=False) or not exit_keys:
        return PathResult(algorithm="astar", found=False, execution_time_ms=round((time.perf_counter() - t0) * 1000, 3))

    h0 = graph.heuristic(start, valid_exits)
    pq: List[Tuple[float, float, NodeKey]] = [(h0, 0.0, start)]
    g_score: Dict[NodeKey, float] = {start: 0.0}
    came_from: Dict[NodeKey, Optional[NodeKey]] = {start: None}
    closed: Set[NodeKey] = set()
    explored = 0

    while pq:
        _, g_curr, curr = heapq.heappop(pq)
        if curr in closed:
            continue
        closed.add(curr)
        explored += 1

        if curr in exit_keys:
            ex = exit_keys[curr]
            path, dist, risk = _reconstruct_path(came_from, curr, graph)
            est_time = round((dist / max(0.3, mobility_speed)) + (risk * 0.04), 2)
            return PathResult(
                algorithm="astar",
                found=True,
                path=path,
                exit_id=ex.exit_id,
                exit_name=ex.name,
                distance=dist,
                estimated_time=est_time,
                total_risk=risk,
                nodes_explored=explored,
                execution_time_ms=round((time.perf_counter() - t0) * 1000, 3),
            )

        for nxt, base_cost in graph.neighbors(curr, avoid_stairs=avoid_stairs):
            if nxt in closed:
                continue
            step = graph.edge_weight(
                curr,
                nxt,
                base_cost,
                risk_weight=risk_weight,
                crowd_weight=crowd_weight,
                extra_penalties=extra_penalties,
            )
            tentative_g = g_curr + step
            if tentative_g < g_score.get(nxt, float("inf")):
                g_score[nxt] = tentative_g
                came_from[nxt] = curr
                f_score = tentative_g + graph.heuristic(nxt, valid_exits)
                heapq.heappush(pq, (f_score, tentative_g, nxt))

    return PathResult(
        algorithm="astar",
        found=False,
        nodes_explored=explored,
        execution_time_ms=round((time.perf_counter() - t0) * 1000, 3),
    )


def find_route_with_alternative(
    graph: BuildingGridGraph,
    start: NodeKey,
    algorithm: str = "astar",
    mobility_speed: float = 1.2,
    require_accessible: bool = False,
    avoid_stairs: bool = False,
) -> Tuple[PathResult, Optional[PathResult]]:
    algo = algorithm.lower()
    if algo == "bfs":
        primary = run_bfs(graph, start, mobility_speed, require_accessible, avoid_stairs)
    elif algo == "dijkstra":
        primary = run_dijkstra(graph, start, mobility_speed, require_accessible, avoid_stairs)
    else:
        primary = run_astar(graph, start, mobility_speed, require_accessible, avoid_stairs)

    # If wheelchair/avoid_stairs failed to find an elevator route, fallback allowing stairs with assistance
    if not primary.found and avoid_stairs:
        if algo == "bfs":
            primary = run_bfs(graph, start, mobility_speed * 0.7, False, False)
        elif algo == "dijkstra":
            primary = run_dijkstra(graph, start, mobility_speed * 0.7, False, False)
        else:
            primary = run_astar(graph, start, mobility_speed * 0.7, False, False)

    if not primary.found:
        return primary, None

    # Alternative route: exclude primary exit first; if only 1 exit, penalize primary intermediate cells
    excluded = {primary.exit_id} if primary.exit_id is not None else None
    alt = run_astar(graph, start, mobility_speed, require_accessible, avoid_stairs, excluded_exit_ids=excluded)
    if not alt.found and len(primary.path) > 2:
        penalties = {
            (step["floor_number"], step["row"], step["col"]): 12.0
            for step in primary.path[1:-1]
        }
        alt = run_astar(
            graph,
            start,
            mobility_speed,
            require_accessible,
            avoid_stairs,
            extra_penalties=penalties,
        )
    return primary, (alt if alt.found else None)
