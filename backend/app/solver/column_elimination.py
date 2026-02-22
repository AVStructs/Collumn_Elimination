"""
Column Elimination algorithm for the Capacitated Vehicle Routing Problem (CVRP).

Implements the iterative refinement of an arc-flow formulation over a decision
diagram: solve LP, decompose to paths, find conflicts (repeated visits), refine
diagram until no conflicts or stopping criteria.
"""

import time
from collections import defaultdict
from decimal import Decimal
from typing import Callable, Optional

from ortools.linear_solver import pywraplp

# State: (last_visited_location_index: int, cumulative_load: float, ng_memory: frozenset of location indices)
# Arc: (from_node_id, to_node_id, location_index, cost)
# Node id is an opaque hashable (e.g. int or tuple)


def _state_tuple(last_visited: int, load: float, ng_memory: frozenset) -> tuple:
    return (last_visited, round(load, 6), ng_memory)


class DecisionDiagram:
    """Directed acyclic graph: nodes are states, arcs are transitions with cost."""

    def __init__(self, depot_idx: int, capacity: float, ng: int = 2):
        self.depot_idx = depot_idx
        self.capacity = capacity
        self.ng = ng
        self._node_counter = 0
        self.nodes: dict[int, tuple] = {}
        self.arcs: list[tuple[int, int, int, float]] = []
        self._out_arcs: dict[int, list[int]] = defaultdict(list)
        self._in_arcs: dict[int, list[int]] = defaultdict(list)
        self._root: Optional[int] = None
        self._sink: Optional[int] = None

    def add_node(self, state: tuple) -> int:
        nid = self._node_counter
        self._node_counter += 1
        self.nodes[nid] = state
        return nid

    def add_arc(self, from_nid: int, to_nid: int, location: int, cost: float) -> int:
        idx = len(self.arcs)
        self.arcs.append((from_nid, to_nid, location, cost))
        self._out_arcs[from_nid].append(idx)
        self._in_arcs[to_nid].append(idx)
        return idx

    def set_root(self, nid: int) -> None:
        self._root = nid

    def set_sink(self, nid: int) -> None:
        self._sink = nid

    @property
    def root(self) -> int:
        assert self._root is not None
        return self._root

    @property
    def sink(self) -> int:
        assert self._sink is not None
        return self._sink

    def num_nodes(self) -> int:
        return len(self.nodes)

    def num_arcs(self) -> int:
        return len(self.arcs)


def build_initial_diagram(
    n: int,
    demands: list[float],
    T: list[list[float]],
    Q: float,
    depot_idx: int = 0,
    ng: int = 2,
) -> DecisionDiagram:
    """
    Build ng-route relaxation diagram.
    n = number of locations (indexed 0..n-1), depot is depot_idx.
    demands[i] = demand at i (depot has 0).
    T[i][j] = cost from i to j.
    """
    D = DecisionDiagram(depot_idx, Q, ng)
    # Layers by "step" approximated by load levels; we use a simple state (last, load, ng_memory).
    root_state = _state_tuple(depot_idx, 0.0, frozenset())
    root_id = D.add_node(root_state)
    D.set_root(root_id)
    sink_state = _state_tuple(depot_idx, 0.0, frozenset())
    sink_id = D.add_node(sink_state)
    D.set_sink(sink_id)

    # Arcs from root: depot -> j for each non-depot j with demand j <= Q
    for j in range(n):
        if j == depot_idx:
            continue
        if demands[j] <= Q:
            mem = frozenset({j}) if ng >= 1 else frozenset()
            state = _state_tuple(j, demands[j], mem)
            j_node = D.add_node(state)
            cost = T[depot_idx][j]
            D.add_arc(root_id, j_node, j, cost)

    # Expand from each non-sink node: (last_visited, load, ng_memory) -> go to k
    # We do a BFS-style expansion with a queue of (node_id, state)
    queue: list[tuple[int, int, float, frozenset]] = [(root_id, depot_idx, 0.0, frozenset())]
    expanded = {root_id}
    # Nodes we created for (last_visited, load, ng_memory) for non-root/sink
    state_to_node: dict[tuple, int] = {(depot_idx, 0.0, frozenset()): root_id}
    state_to_node[(depot_idx, 0.0, frozenset())] = root_id
    sink_key = (depot_idx, 0.0, frozenset())

    def get_or_create_node(last: int, load: float, ng_mem: frozenset) -> int:
        key = (last, round(load, 6), ng_mem)
        if key == (depot_idx, 0.0, frozenset()):
            return sink_id
        if key in state_to_node:
            return state_to_node[key]
        state = _state_tuple(last, load, ng_mem)
        nid = D.add_node(state)
        state_to_node[key] = nid
        return nid

    # Start from arcs we added from root (those are the first "layer" of customer nodes)
    for arc_idx in D._out_arcs[root_id]:
        from_nid, to_nid, loc_j, _ = D.arcs[arc_idx]
        queue.append((to_nid, loc_j, demands[loc_j], frozenset({loc_j}) if ng >= 1 else frozenset()))

    processed = set()
    while queue:
        node_id, last_visited, load, ng_mem = queue.pop(0)
        if (node_id, last_visited, load) in processed:
            continue
        processed.add((node_id, last_visited, load))
        remaining = Q - load
        for k in range(n):
            if k == depot_idx:
                if last_visited == depot_idx:
                    continue
                cost = T[last_visited][k]
                to_nid = sink_id
                D.add_arc(node_id, to_nid, k, cost)
                continue
            if k == last_visited:
                continue
            if demands[k] > remaining:
                continue
            if ng >= 1 and k in ng_mem:
                continue
            new_load = load + demands[k]
            new_mem = (ng_mem | {k}) if ng >= 1 else frozenset()
            if ng > 1 and len(new_mem) > ng:
                new_mem = frozenset(list(new_mem)[-ng:])
            to_nid = get_or_create_node(k, new_load, new_mem)
            cost = T[last_visited][k]
            D.add_arc(node_id, to_nid, k, cost)
            if to_nid != sink_id and to_nid not in expanded:
                expanded.add(to_nid)
                queue.append((to_nid, k, new_load, new_mem))

    return D


def _valid_arc(D: DecisionDiagram, i: int) -> bool:
    a = D.arcs[i]
    return a[0] is not None and a[1] is not None


def solve_lp(D: DecisionDiagram, K: int, n_locations: int) -> list[float]:
    """
    Min-cost flow on D with coverage: min sum(c_a * y_a), flow conservation,
    sum outflow from root = K, and each customer j (j != depot) is visited by
    total flow 1 (sum of y_a over arcs a with location j = 1).
    Returns list of flow values y_a for each arc (same order as D.arcs; removed arcs get 0).
    """
    solver = pywraplp.Solver.CreateSolver("GLOP")
    if not solver:
        raise RuntimeError("GLOP solver not available")
    num_arcs = len(D.arcs)
    y = [solver.NumVar(0.0, solver.infinity(), f"y_{i}") for i in range(num_arcs)]
    obj = solver.Objective()
    for i in range(num_arcs):
        if not _valid_arc(D, i):
            continue
        _, _, _, cost = D.arcs[i]
        obj.SetCoefficient(y[i], cost)
    obj.SetMinimization()
    out_root = sum(y[i] for i in D._out_arcs[D.root] if _valid_arc(D, i))
    solver.Add(out_root == K)
    for nid, state in D.nodes.items():
        if nid == D.root or nid == D.sink:
            continue
        inflow = sum(y[i] for i in D._in_arcs[nid] if _valid_arc(D, i))
        outflow = sum(y[i] for i in D._out_arcs[nid] if _valid_arc(D, i))
        solver.Add(inflow == outflow)
    in_sink = sum(y[i] for i in D._in_arcs[D.sink] if _valid_arc(D, i))
    solver.Add(in_sink == K)
    for j in range(n_locations):
        if j == D.depot_idx:
            continue
        coverage = sum(y[i] for i in range(num_arcs) if _valid_arc(D, i) and D.arcs[i][2] == j)
        solver.Add(coverage == 1)
    status = solver.Solve()
    if status != pywraplp.Solver.OPTIMAL:
        raise RuntimeError("LP not optimal")
    return [y[i].solution_value() if _valid_arc(D, i) else 0.0 for i in range(num_arcs)]


def decompose_to_paths(D: DecisionDiagram, y: list[float], K: int) -> list[list[tuple[int, int, int, float]]]:
    """
    Decompose flow y into K path flows (successive path decomposition).
    Each path is a list of arcs (from_nid, to_nid, location, cost).
    """
    paths: list[list[tuple[int, int, int, float]]] = []
    flow = y[:]
    for _ in range(K):
        path: list[tuple[int, int, int, float]] = []
        cur = D.root
        while cur != D.sink:
            out_idx = None
            for i in D._out_arcs[cur]:
                if _valid_arc(D, i) and flow[i] >= 1e-9:
                    out_idx = i
                    break
            if out_idx is None:
                break
            from_nid, to_nid, loc, cost = D.arcs[out_idx]
            f = min(flow[out_idx], 1.0)
            flow[out_idx] -= f
            path.append((from_nid, to_nid, loc, cost))
            cur = to_nid
        if path:
            paths.append(path)
    return paths


def path_location_sequence(path: list[tuple[int, int, int, float]], depot_idx: int) -> list[int]:
    """Return list of location indices along path (including depot at start/end)."""
    seq = [depot_idx]
    for _, _, loc, _ in path:
        seq.append(loc)
    return seq


def find_conflicts(paths: list[list[tuple[int, int, int, float]]], depot_idx: int) -> list[list[tuple[int, int, int, float]]]:
    """Return paths that contain a repeated location (excluding depot at start/end)."""
    conflicts = []
    for path in paths:
        seq = path_location_sequence(path, depot_idx)
        seen = set()
        for loc in seq[1:-1]:
            if loc in seen:
                conflicts.append(path)
                break
            seen.add(loc)
    return conflicts


def refine_diagram(D: DecisionDiagram, conflicting_path: list[tuple[int, int, int, float]]) -> None:
    """
    Refine D by eliminating the conflicting path: find first repeated location,
    split the node after the first visit so that the arc causing the revisit is removed.
    Modifies D in place.
    """
    depot_idx = D.depot_idx
    seq = path_location_sequence(conflicting_path, depot_idx)
    first_occurrence: dict[int, int] = {}
    repeat_at_step: Optional[int] = None
    for step, loc in enumerate(seq):
        if loc == depot_idx:
            continue
        if loc in first_occurrence:
            repeat_at_step = step
            break
        first_occurrence[loc] = step
    if repeat_at_step is None:
        return
    repeated_loc = seq[repeat_at_step]
    arc_index_in_path = repeat_at_step - 1
    if arc_index_in_path < 0:
        return
    from_nid, to_nid, loc, cost = conflicting_path[arc_index_in_path]
    state = D.nodes[from_nid]
    last_visited, load, ng_mem = state
    new_mem = ng_mem | {repeated_loc}
    if D.ng > 0 and len(new_mem) > D.ng:
        new_mem = frozenset(list(new_mem)[-D.ng:])
    new_state = _state_tuple(last_visited, load, new_mem)
    new_node = D.add_node(new_state)
    D._out_arcs[new_node] = []
    D._in_arcs[new_node] = []
    for i in D._in_arcs[from_nid]:
        fo, to_n, loc_a, cost_a = D.arcs[i]
        D.add_arc(fo, new_node, loc_a, cost_a)
    for i in D._out_arcs[from_nid]:
        _, to_n, loc_a, cost_a = D.arcs[i]
        if to_n == to_nid and loc_a == repeated_loc:
            continue
        D.add_arc(new_node, to_n, loc_a, cost_a)
    conflict_arc_idx = None
    for i in D._out_arcs[from_nid]:
        if D.arcs[i][1] == to_nid and D.arcs[i][2] == repeated_loc:
            conflict_arc_idx = i
            break
    if conflict_arc_idx is not None:
        D.arcs[conflict_arc_idx] = (None, None, -1, -1.0)
        D._out_arcs[from_nid] = [i for i in D._out_arcs[from_nid] if i != conflict_arc_idx]
        D._in_arcs[to_nid] = [i for i in D._in_arcs[to_nid] if i != conflict_arc_idx]


def extract_routes(
    paths: list[list[tuple[int, int, int, float]]],
    depot_idx: int,
    demands: list[float],
    T: list[list[float]],
) -> list[dict]:
    """
    Convert K paths to route structure: list of dicts with 'stops' (location indices)
    and 'total_cost', 'total_demand'.
    """
    routes = []
    for path in paths:
        seq = path_location_sequence(path, depot_idx)
        total_cost = 0.0
        for i, (_, _, loc, cost) in enumerate(path):
            total_cost += cost
        total_demand = sum(demands[loc] for loc in seq[1:-1])
        routes.append({
            "stops": seq,
            "total_cost": total_cost,
            "total_demand": total_demand,
        })
    return routes


def solve_cvrp(
    n: int,
    demands: list[float],
    T: list[list[float]],
    K: int,
    Q: float,
    depot_idx: int = 0,
    ng: int = 2,
    time_limit_seconds: Optional[float] = None,
    max_nodes: Optional[int] = None,
    optimality_gap: Optional[float] = None,
    progress_callback: Optional[Callable[[int, float, int, int, int], None]] = None,
) -> tuple[list[dict], float, int, str]:
    """
    Run Column Elimination. Returns (routes, dual_bound, iterations, solver_status).
    """
    start = time.time()
    D = build_initial_diagram(n, demands, T, Q, depot_idx, ng)
    iteration = 0
    lp_bound = 0.0
    status = "optimal"
    while True:
        if time_limit_seconds and (time.time() - start) >= time_limit_seconds:
            status = "time_limit"
            break
        if max_nodes and D.num_nodes() >= max_nodes:
            status = "max_nodes"
            break
        y = solve_lp(D, K, n)
        lp_bound = sum(D.arcs[i][3] * y[i] for i in range(len(D.arcs)))
        paths = decompose_to_paths(D, y, K)
        conflicts = find_conflicts(paths, depot_idx)
        if progress_callback:
            progress_callback(iteration, lp_bound, D.num_nodes(), D.num_arcs(), len(conflicts))
        if not conflicts:
            routes = extract_routes(paths, depot_idx, demands, T)
            total = sum(r["total_cost"] for r in routes)
            if progress_callback:
                progress_callback(iteration, total, D.num_nodes(), D.num_arcs(), 0)
            return (routes, float(lp_bound), iteration, status)
        for path in conflicts:
            refine_diagram(D, path)
        iteration += 1
    routes = []
    try:
        y = solve_lp(D, K, n)
        lp_bound = sum(D.arcs[i][3] * y[i] for i in range(len(D.arcs)))
        paths = decompose_to_paths(D, y, K)
        routes = extract_routes(paths, depot_idx, demands, T)
    except Exception:
        pass
    return (routes, float(lp_bound), iteration, status)
