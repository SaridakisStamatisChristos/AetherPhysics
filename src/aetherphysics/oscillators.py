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
