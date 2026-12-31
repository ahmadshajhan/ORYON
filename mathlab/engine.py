"""Symbolic & numeric math engine for ORYON (SymPy + NumPy -> KaTeX + 3D HUD)."""

from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

import numpy as np


@lru_cache(maxsize=1)
def _load_sympy() -> tuple[Any, Any, tuple[Any, ...]]:
    """Lazy-import SymPy so ORYON startup stays fast when mathlab is unused."""
    import sympy as sp
    from sympy.parsing.sympy_parser import (
        convert_xor,
        implicit_multiplication_application,
        parse_expr,
        standard_transformations,
    )
    transforms = standard_transformations + (
        implicit_multiplication_application,
        convert_xor,
    )
    return sp, parse_expr, transforms


def _safe_parse(expr_str: str, local_vars: dict[str, Any] | None = None) -> Any:
    _, parse_expr, transforms = _load_sympy()
    cleaned = expr_str.strip().replace("^", "**")
    return parse_expr(cleaned, local_dict=local_vars or {}, transformations=transforms)


def solve_equation(equation: str, variable: str = "x") -> dict[str, Any]:
    """Solve an algebraic or symbolic equation (supports 'lhs = rhs' or 'expr = 0')."""
    sp, _, _ = _load_sympy()
    sym = sp.Symbol(variable)
    if "=" in equation:
        lhs_s, rhs_s = equation.split("=", 1)
        lhs = _safe_parse(lhs_s, {variable: sym})
        rhs = _safe_parse(rhs_s, {variable: sym})
        expr = sp.Eq(lhs, rhs)
        latex_in = f"{sp.latex(lhs)} = {sp.latex(rhs)}"
    else:
        lhs = _safe_parse(equation, {variable: sym})
        expr = sp.Eq(lhs, 0)
        latex_in = f"{sp.latex(lhs)} = 0"

    sols = sp.solve(expr, sym)
    sol_strs = [str(s) for s in sols]
    sol_latex = ", ".join(sp.latex(s) for s in sols) if sols else r"\emptyset"
    return {
        "input": equation,
        "variable": variable,
        "solutions": sol_strs,
        "latex": f"{latex_in} \\implies {variable} \\in \\{{{sol_latex}\\}}",
    }


def calculus_op(
    expr_str: str,
    operation: str,
    variable: str = "x",
    order: int = 1,
    lower: str | None = None,
    upper: str | None = None,
    point: str = "0",
) -> dict[str, Any]:
    """Run simplify, factor, diff, integrate, or limit via SymPy."""
    sp, _, _ = _load_sympy()
    sym = sp.Symbol(variable)
    expr = _safe_parse(expr_str, {variable: sym})
    op = operation.lower().strip()

    if op in ("simplify", "simp"):
        res = sp.simplify(expr)
        latex = f"\\operatorname{{simplify}}\\left({sp.latex(expr)}\\right) = {sp.latex(res)}"
    elif op in ("factor",):
        res = sp.factor(expr)
        latex = f"\\operatorname{{factor}}\\left({sp.latex(expr)}\\right) = {sp.latex(res)}"
    elif op in ("diff", "differentiate", "derivative"):
        res = sp.diff(expr, sym, order)
        latex = f"\\frac{{d^{order if order > 1 else ''}}}{{d{variable}^{order if order > 1 else ''}}}\\left({sp.latex(expr)}\\right) = {sp.latex(res)}"
    elif op in ("integrate", "integral"):
        if lower is not None and upper is not None:
            lo = _safe_parse(str(lower), {variable: sym})
            hi = _safe_parse(str(upper), {variable: sym})
            res = sp.integrate(expr, (sym, lo, hi))
            latex = f"\\int_{{{sp.latex(lo)}}}^{{{sp.latex(hi)}}} {sp.latex(expr)}\\,d{variable} = {sp.latex(res)}"
        else:
            res = sp.integrate(expr, sym)
            latex = f"\\int {sp.latex(expr)}\\,d{variable} = {sp.latex(res)} + C"
    elif op in ("limit",):
        pt = _safe_parse(str(point), {variable: sym})
        res = sp.limit(expr, sym, pt)
        latex = f"\\lim_{{{variable} \\to {sp.latex(pt)}}} {sp.latex(expr)} = {sp.latex(res)}"
    else:
        raise ValueError(f"Unsupported calculus operation: {operation}")

    return {
        "operation": op,
        "expression": str(expr),
        "result": str(res),
        "latex": latex,
    }


def matrix_op(
    matrix_a: list[list[float]],
    operation: str = "det",
    matrix_b: list[list[float]] | None = None,
) -> dict[str, Any]:
    """Perform exact/symbolic matrix operations using SymPy."""
    sp, _, _ = _load_sympy()
    A = sp.Matrix(matrix_a)
    op = operation.lower().strip()
    if op == "det":
        res = A.det()
        return {"operation": "det", "result": str(res), "latex": f"\\det({sp.latex(A)}) = {sp.latex(res)}"}
    if op == "inv":
        res = A.inv()
        return {"operation": "inv", "result": res.tolist().__str__(), "latex": f"{sp.latex(A)}^{{-1}} = {sp.latex(res)}"}
    if op == "rref":
        res, pivots = A.rref()
        return {"operation": "rref", "result": str(res.tolist()), "pivots": list(pivots), "latex": f"\\operatorname{{rref}}({sp.latex(A)}) = {sp.latex(res)}"}
    if op == "eigenvals":
        vals = A.eigenvals()
        return {"operation": "eigenvals", "result": {str(k): int(v) for k, v in vals.items()}, "latex": f"\\lambda = {sp.latex(list(vals.keys()))}"}
    if op == "multiply":
        if matrix_b is None:
            raise ValueError("matrix_b is required for multiply")
        B = sp.Matrix(matrix_b)
        res = A * B
        return {"operation": "multiply", "result": str(res.tolist()), "latex": f"{sp.latex(A)}{sp.latex(B)} = {sp.latex(res)}"}
    raise ValueError(f"Unsupported matrix operation: {operation}")


def analyze_vectors(v1: list[float], v2: list[float] | None = None) -> dict[str, Any]:
    """Compute vector norms, dot product, cross product, angle, and projection."""
    a = np.asarray(v1, dtype=float)
    norm_a = float(np.linalg.norm(a))
    out: dict[str, Any] = {
        "v1": a.tolist(),
        "norm_v1": round(norm_a, 6),
        "vectors": [{"label": "a", "coords": a.tolist(), "color": "#FF6B1A"}],
    }
    if v2 is None:
        sp, _, _ = _load_sympy()
        out["latex"] = f"\\mathbf{{a}} = {sp.latex(sp.Matrix(a.tolist()))},\\ \\|\\mathbf{{a}}\\| = {norm_a:.4f}"
        return out

    b = np.asarray(v2, dtype=float)
    if a.shape != b.shape:
        raise ValueError(f"Vector dimensions must match: {a.shape} vs {b.shape}")
    norm_b = float(np.linalg.norm(b))
    dot = float(np.dot(a, b))
    denom = norm_a * norm_b
    cos_theta = max(-1.0, min(1.0, dot / denom)) if denom > 1e-12 else 0.0
    angle_rad = math.acos(cos_theta)
    angle_deg = math.degrees(angle_rad)
    proj = ((dot / (norm_b**2)) * b) if norm_b > 1e-12 else np.zeros_like(b)

    out.update(
        {
            "v2": b.tolist(),
            "norm_v2": round(norm_b, 6),
            "dot_product": round(dot, 6),
            "angle_rad": round(angle_rad, 6),
            "angle_deg": round(angle_deg, 4),
            "projection_v1_on_v2": [round(float(x), 6) for x in proj],
        }
    )
    out["vectors"].append({"label": "b", "coords": b.tolist(), "color": "#FFC247"})
    if len(a) == 3:
        cross = np.cross(a, b)
        out["cross_product"] = [round(float(x), 6) for x in cross]
        out["vectors"].append({"label": "a×b", "coords": out["cross_product"], "color": "#35E08A"})
        out["latex"] = (
            f"\\mathbf{{a}}\\cdot\\mathbf{{b}} = {dot:.3g},\\ "
            f"\\mathbf{{a}}\\times\\mathbf{{b}} = ({out['cross_product'][0]:.3g}, {out['cross_product'][1]:.3g}, {out['cross_product'][2]:.3g}),\\ "
            f"\\theta = {angle_deg:.2f}^\\circ"
        )
    else:
        out["latex"] = f"\\mathbf{{a}}\\cdot\\mathbf{{b}} = {dot:.3g},\\ \\theta = {angle_deg:.2f}^\\circ"
    out["vectors"].append({"label": "proj", "coords": out["projection_v1_on_v2"], "color": "#B6F23C"})
    return out


def sample_function(
    expr_str: str,
    mode: str = "2d",
    x_min: float = -5.0,
    x_max: float = 5.0,
    y_min: float = -5.0,
    y_max: float = 5.0,
    steps: int = 36,
) -> dict[str, Any]:
    """Sample a 2D curve y=f(x) or 3D surface z=f(x,y) for HUD plotting."""
    sp, _, _ = _load_sympy()
    x, y = sp.symbols("x y")
    expr = _safe_parse(expr_str, {"x": x, "y": y})
    steps = max(12, min(int(steps), 72))

    if mode == "3d" or y in expr.free_symbols:
        fn = sp.lambdify((x, y), expr, modules=["numpy"])
        xs = np.linspace(x_min, x_max, steps)
        ys = np.linspace(y_min, y_max, steps)
        X, Y = np.meshgrid(xs, ys)
        Z = np.asarray(fn(X, Y), dtype=float)
        Z = np.nan_to_num(Z, nan=0.0, posinf=10.0, neginf=-10.0)
        Z = np.clip(Z, -20.0, 20.0)
        return {
            "mode": "3d",
            "expression": expr_str,
            "latex": f"z = {sp.latex(expr)}",
            "x": [round(float(v), 4) for v in xs],
            "y": [round(float(v), 4) for v in ys],
            "z": [[round(float(cell), 4) for cell in row] for row in Z],
        }

    fn = sp.lambdify(x, expr, modules=["numpy"])
    xs = np.linspace(x_min, x_max, steps * 2)
    ys = np.asarray(fn(xs), dtype=float)
    if ys.ndim == 0:
        ys = np.full_like(xs, float(ys))
    ys = np.nan_to_num(ys, nan=0.0, posinf=20.0, neginf=-20.0)
    ys = np.clip(ys, -50.0, 50.0)
    return {
        "mode": "2d",
        "expression": expr_str,
        "latex": f"y = {sp.latex(expr)}",
        "points": [[round(float(xv), 4), round(float(yv), 4), 0.0] for xv, yv in zip(xs, ys)],
    }
