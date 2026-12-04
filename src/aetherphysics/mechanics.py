"""Pure point-force kernels, independent of solver and presentation."""

from __future__ import annotations

import numpy as np

from .contracts import AnchorSpring, Constant, Drag, Gravity, PairSpring, SimulationError, Sine


def spring(d, dv, k, rest, damping):
    length = np.linalg.norm(d)
    if length == 0:
        if rest or damping:
            raise SimulationError("SINGULARITY", "coincident spring endpoints")
        return k * d
    n = d / length
    return (k * (length - rest) + damping * np.dot(dv, n)) * n


def gravity(q, m, G, softening, minimum=0.0, tile=64):
    """Unordered pairs, bounded tile storage; acceleration law and matching potential."""
    force = np.zeros_like(q)
    potential = 0.0
    n = len(m)
    for i in range(0, n, tile):
        for j in range(i, n, tile):
            a, b = q[i : i + tile], q[j : j + tile]
            delta = b[None, :, :] - a[:, None, :]
            distance2 = np.sum(delta * delta, axis=2)
            mask = np.ones(distance2.shape, dtype=bool)
            if i == j:
                mask = np.triu(mask, 1)
            if np.any(mask & ((distance2 < minimum**2) | ((distance2 == 0) & (softening == 0)))):
                raise SimulationError("SINGULARITY", "gravity minimum separation violated")
            d2 = np.where(mask, distance2 + softening**2, 1.0)
            pair = G * m[i : i + tile, None] * m[None, j : j + tile]
            potential -= float(np.sum(np.where(mask, pair / np.sqrt(d2), 0.0)))
            f = np.where(mask[:, :, None], (pair / d2**1.5)[:, :, None] * delta, 0.0)
            force[i : i + len(a)] += np.sum(f, axis=1)
            force[j : j + len(b)] -= np.sum(f, axis=0)
    return force, potential


def evaluate(project, index, m, q, v, t):
    g = np.asarray(project.world.gravity)
    force = m[:, None] * g
    potential = -float(np.sum(force * q))
    external_power = 0.0
    dissipation = 0.0
    for f in sorted(project.forces, key=lambda x: x.id):
        if isinstance(f, Gravity):
            pair, u = gravity(q, m, f.G, f.softening, f.min_separation)
            force += pair
            potential += u
            continue
        i = index[f.body]
        if isinstance(f, Constant):
            value = np.asarray(f.vector)
            force[i] += value
            external_power += float(np.dot(value, v[i]))
        elif isinstance(f, Sine):
            value = np.asarray(f.amplitude) * np.sin(f.omega * t + f.phase)
            force[i] += value
            external_power += float(np.dot(value, v[i]))
        elif isinstance(f, Drag):
            value = -f.c * v[i] * (np.linalg.norm(v[i]) if f.type == "quadratic_drag" else 1.0)
            force[i] += value
            dissipation -= float(np.dot(value, v[i]))
        elif isinstance(f, (AnchorSpring, PairSpring)):
            j = index[f.other] if isinstance(f, PairSpring) else None
            d = (q[j] if j is not None else np.asarray(f.anchor)) - q[i]
            dv = (v[j] if j is not None else np.zeros(2)) - v[i]
            value = spring(d, dv, f.k, f.rest_length, f.damping)
            force[i] += value
            if j is not None:
                force[j] -= value
            length = np.linalg.norm(d)
            potential += 0.5 * f.k * (length - f.rest_length) ** 2
            if f.damping:
                dissipation += float(f.damping * np.dot(dv, d / length) ** 2)
    if not (
        np.isfinite(force).all() and np.isfinite([potential, external_power, dissipation]).all()
    ):
        raise SimulationError("NUMERIC_FAILURE", "nonfinite force or energy")
    return force, potential, external_power, dissipation


def fixed_step(method, rhs, t, y, h):
    """State layout (2,N,2): positions then velocities."""
    if method == "euler":
        return y + h * rhs(t, y)
    if method == "semi_implicit":
        v = y[1] + h * rhs(t, y)[1]
        return np.stack((y[0] + h * v, v))
    if method == "verlet":
        v = y[1] + 0.5 * h * rhs(t, y)[1]
        q = y[0] + h * v
        v += 0.5 * h * rhs(t + h, np.stack((q, v)))[1]
        return np.stack((q, v))
    if method == "rk4":
        k1 = rhs(t, y)
        k2 = rhs(t + h / 2, y + h * k1 / 2)
        k3 = rhs(t + h / 2, y + h * k2 / 2)
        k4 = rhs(t + h, y + h * k3)
        return y + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    raise SimulationError("UNSUPPORTED_MODEL", f"unsupported fixed method {method}")


def compile_evaluator(project, index, mass):
    """Vectorized independent zero-rest springs; generic force law otherwise.

    One anchor spring per body, no damping or other forces. No assumptions
    about axis, mass, anchor, or time step. Generic path retains ordered updates.
    """
    forces = project.forces
    if (
        not forces
        or not all(
            isinstance(f, AnchorSpring) and f.rest_length == 0 and f.damping == 0 for f in forces
        )
        or len({f.body for f in forces}) != len(forces)
    ):
        return lambda q, v, t: evaluate(project, index, mass, q, v, t)
    k = np.zeros(len(mass))
    anchors = np.zeros((len(mass), 2))
    for f in forces:
        i = index[f.body]
        k[i] = f.k
        anchors[i] = f.anchor
    gravity_force = mass[:, None] * np.asarray(project.world.gravity)

    def evaluate_springs(q, v, t):
        d = anchors - q
        force = gravity_force + k[:, None] * d
        potential = -float(np.sum(gravity_force * q)) + 0.5 * float(np.sum(k[:, None] * d * d))
        if not np.isfinite(force).all() or not np.isfinite(potential):
            raise SimulationError("NUMERIC_FAILURE", "nonfinite independent spring state")
        return force, potential, 0.0, 0.0

    return evaluate_springs
