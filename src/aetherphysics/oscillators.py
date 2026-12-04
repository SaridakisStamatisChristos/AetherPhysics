"""Closed-form linear oscillators and generalized modes."""

import numpy as np
from scipy.linalg import eigh


def free_oscillator(t, m, k, c, x0, v0):
    """Free damped oscillator, all three damping regimes; returns displacement."""
    if not np.isfinite([m, k, c, x0, v0]).all() or m <= 0 or k <= 0 or c < 0:
        raise ValueError("invalid oscillator parameters")
    t = np.asarray(t, dtype=float)
    a = c / (2 * m)
    w2 = k / m
    disc = w2 - a * a
    if abs(disc) <= 1e-14 * max(w2, a * a):
        return np.exp(-a * t) * (x0 + (v0 + a * x0) * t)
    if disc > 0:
        w = np.sqrt(disc)
        return np.exp(-a * t) * (x0 * np.cos(w * t) + (v0 + a * x0) * np.sin(w * t) / w)
    w = np.sqrt(-disc)
    slow = -w2 / (a + w)
    fast = -a - w
    A = (v0 - fast * x0) / (slow - fast)
    return A * np.exp(slow * t) + (x0 - A) * np.exp(fast * t)


def chain_modes(masses, springs):
    """Fixed-end 1-D chain. springs length N+1, between adjacent/end nodes."""
    m = np.asarray(masses, dtype=float)
    k = np.asarray(springs, dtype=float)
    if (
        m.ndim != 1
        or not 1 <= len(m) <= 2000
        or k.shape != (len(m) + 1,)
        or not np.isfinite(m).all()
        or not np.isfinite(k).all()
        or np.any(m <= 0)
        or np.any(k < 0)
    ):
        raise ValueError("invalid linear chain")
    M = np.diag(m)
    K = np.diag(k[:-1] + k[1:]) - np.diag(k[1:-1], 1) - np.diag(k[1:-1], -1)
    eigenvalues, modes = eigh(K, M)
    scale = max(1.0, float(np.max(np.abs(eigenvalues))))
    if np.min(eigenvalues) < -1e-12 * scale:
        raise ValueError("negative eigenvalue")
    eigenvalues = np.maximum(eigenvalues, 0.0)
    # Stable phase convention: largest component is nonnegative.
    for i in range(len(m)):
        if modes[np.argmax(np.abs(modes[:, i])), i] < 0:
            modes[:, i] *= -1
    return eigenvalues, modes, M, K


def forced_oscillator(t, m, k, c, amplitude, omega, phase, x0, v0):
    """Independent augmented linear matrix-exponential reference for a sine drive."""
    from scipy.linalg import expm

    if (
        not np.isfinite([m, k, c, amplitude, omega, phase, x0, v0]).all()
        or m <= 0
        or k < 0
        or c < 0
        or omega < 0
    ):
        raise ValueError("invalid driven oscillator")
    t = np.asarray(t, dtype=float)
    if t.ndim != 1 or not np.isfinite(t).all() or np.any(t < 0):
        raise ValueError("finite nonnegative 1D time required")
    matrix = np.array(
        [
            [0.0, 1.0, 0.0, 0.0],
            [-k / m, -c / m, amplitude / m, 0.0],
            [0.0, 0.0, 0.0, omega],
            [0.0, 0.0, -omega, 0.0],
        ]
    )
    initial = np.array([x0, v0, np.sin(phase), np.cos(phase)])
    return np.asarray([(expm(matrix * ti) @ initial)[:2] for ti in t])


def modal_analysis(run):
    """Exact linear two-mass chain only; report projections, not nonlinear modes."""
    from .contracts import AnchorSpring, PairSpring, Project, SimulationError

    p = Project.model_validate_json(run.config.project_bytes)
    if p.backend != "point" or len(p.bodies) != 2 or any(p.world.gravity):
        raise SimulationError("UNSUPPORTED_MODEL", "isolated 1D two-mass chain required")
    if any(b.position[1] or b.velocity[1] for b in p.bodies):
        raise SimulationError("UNSUPPORTED_MODEL", "chain must start in invariant x-axis subspace")
    anchors = {}
    pair = None
    for f in p.forces:
        if not isinstance(f, (AnchorSpring, PairSpring)) or f.rest_length or f.damping:
            raise SimulationError(
                "UNSUPPORTED_MODEL", "nonlinear or damped chain modes not supported"
            )
        if isinstance(f, AnchorSpring):
            if f.anchor[1] or f.body in anchors:
                raise SimulationError(
                    "UNSUPPORTED_MODEL", "one fixed x-axis anchor per body required"
                )
            anchors[f.body] = f
        else:
            if pair is not None:
                raise SimulationError("UNSUPPORTED_MODEL", "one connecting spring required")
            pair = f
    a, b = run.config.body_ids
    if pair is None or set(anchors) != {a, b} or {pair.body, pair.other} != {a, b}:
        raise SimulationError("UNSUPPORTED_MODEL", "exact two-mass chain topology required")
    values, modes, M, K = chain_modes(run.config.mass, [anchors[a].k, pair.k, anchors[b].k])
    load = np.array([anchors[a].k * anchors[a].anchor[0], anchors[b].k * anchors[b].anchor[0]])
    equilibrium = np.linalg.pinv(K) @ load
    if not np.allclose(K @ equilibrium, load, rtol=1e-10, atol=1e-12):
        raise SimulationError("UNSUPPORTED_MODEL", "no compatible equilibrium")
    coordinates = (run.position[:, :, 0] - equilibrium) @ M @ modes
    return {
        "squared_frequencies": values.tolist(),
        "angular_frequencies": np.sqrt(values).tolist(),
        "mass_normalized_modes": modes.tolist(),
        "equilibrium": equilibrium.tolist(),
        "initial_modal_coordinates": coordinates[0].tolist(),
        "modal_max_abs": np.max(np.abs(coordinates), axis=0).tolist(),
        "scope": "linear undamped two-mass chain; modal coordinates from original saved samples",
    }
