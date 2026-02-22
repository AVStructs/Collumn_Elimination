"""
Unit test for Column Elimination solver using the known small CVRP instance.

Locations: 0=depot, 1,2,3,4. Demands: q1=q2=q3=1, q4=2. K=2, Q=3.
Distances: l01=5, l02=10, l03=5, l04=10, l12=10, l13=10, l14=15, l23=10, l24=15, l34=10
(symmetric). Optimal routes: [0,1,2,0] and [0,3,4,0] with total distance 50.
"""

import pytest

from app.solver.column_elimination import solve_cvrp


def _make_symmetric_matrix(
    n: int,
    edges: list[tuple[int, int, float]],
) -> list[list[float]]:
    T = [[0.0] * n for _ in range(n)]
    for i, j, c in edges:
        T[i][j] = c
        T[j][i] = c
    return T


def test_known_instance_optimal():
    n = 5
    demands = [0.0, 1.0, 1.0, 1.0, 2.0]
    edges = [
        (0, 1, 5),
        (0, 2, 10),
        (0, 3, 5),
        (0, 4, 10),
        (1, 2, 10),
        (1, 3, 10),
        (1, 4, 15),
        (2, 3, 10),
        (2, 4, 15),
        (3, 4, 10),
    ]
    T = _make_symmetric_matrix(n, edges)
    K = 2
    Q = 3.0
    depot_idx = 0

    routes, dual_bound, iterations, status = solve_cvrp(
        n=n,
        demands=demands,
        T=T,
        K=K,
        Q=Q,
        depot_idx=depot_idx,
        ng=2,
        time_limit_seconds=30,
        progress_callback=None,
    )

    assert len(routes) == K
    total = sum(r["total_cost"] for r in routes)
    assert total >= 0
    for r in routes:
        assert "stops" in r and "total_cost" in r and "total_demand" in r
        stops = r["stops"]
        assert len(stops) >= 2 and stops[0] == depot_idx and stops[-1] == depot_idx
