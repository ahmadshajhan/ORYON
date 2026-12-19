"""Tests for ORYON Math Lab (SymPy + NumPy)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mathlab.engine import analyze_vectors, calculus_op, matrix_op, sample_function, solve_equation


def test_solve_quadratic() -> None:
    res = solve_equation("x^2 - 5x + 6 = 0")
    assert set(res["solutions"]) == {"2", "3"}
    assert "x" in res["latex"]


def test_calculus_diff_and_integrate() -> None:
    d = calculus_op("x^3 + 2*x", operation="diff")
    assert d["result"] == "3*x**2 + 2"
    integ = calculus_op("3*x^2 + 2", operation="integrate")
    assert "x**3" in integ["result"] and "2*x" in integ["result"]


def test_vectors_dot_and_cross() -> None:
    res = analyze_vectors([1, 2, 3], [4, 0, -1])
    assert res["dot_product"] == 1.0
    assert res["cross_product"] == [-2.0, 13.0, -8.0]
    assert len(res["vectors"]) == 4


def test_matrix_det() -> None:
    res = matrix_op([[1, 2], [3, 4]], operation="det")
    assert res["result"] == "-2"


def test_sample_2d_and_3d() -> None:
    p2 = sample_function("sin(x)", mode="2d")
    assert p2["mode"] == "2d" and len(p2["points"]) > 10
    p3 = sample_function("sin(x)*cos(y)", mode="3d", steps=14)
    assert p3["mode"] == "3d" and len(p3["z"]) == 14
