"""Headless shared application service."""

from dataclasses import replace

from .contracts import Project, SimulationError
from .core import compile_project, run_point
from .journal import Journal
from .storage import capture_provenance


def simulate(scene, output_dir=None, on_progress=None, cancel_token=None):
    cfg = compile_project(scene)
    project = Project.model_validate_json(cfg.project_bytes)
    journal = Journal(cfg, output_dir) if output_dir is not None else None
    sink = journal.sample if journal is not None else None
    if project.backend == "rigid2d":
        from .rigid2d import run_rigid

        run = run_rigid(cfg, on_progress, cancel_token, sink)
    elif project.solver.method in ("RK45", "DOP853"):
        from .adaptive import run_adaptive

        run = run_adaptive(cfg, on_progress, cancel_token, sink)
    else:
        run = run_point(cfg, on_progress, cancel_token, sink)
    run = replace(
        run,
        provenance=journal.provenance
        if journal is not None
        else capture_provenance(project.backend == "rigid2d"),
    )
    if journal is not None:
        run = journal.finish(run)
    return run


def analyze(run, metrics=None):
    from .analysis import invariants, orbital_elements, period, summarize_observable
    from .metrics import metric_record

    project = Project.model_validate_json(run.config.project_bytes)
    unit = "J" if project.units == "SI" else "1"
    selected = metrics or ["energy", "momentum", "work"]
    result = {}
    for key in selected:
        if key == "solver":
            result[key] = {
                "support": "supported",
                "method": project.solver.method,
                **run.solver_diagnostics,
            }
        elif key == "energy":
            result[key] = {
                "units": unit,
                "support": "supported",
                "initial": float(run.energy[0]),
                "final": float(run.energy[-1]),
                "minimum": float(run.energy.min()),
                "maximum": float(run.energy.max()),
            }
        elif key == "momentum":
            result[key] = {
                "units": "kg m/s" if project.units == "SI" else "1",
                "support": "supported",
                "initial": run.momentum[0].tolist(),
                "final": run.momentum[-1].tolist(),
            }
        elif key == "work" and project.backend == "rigid2d":
            result[key] = {
                "support": "unsupported",
                "reason": "contact dissipation / joint work not calibrated",
            }
        elif key == "contact" and project.backend == "rigid2d":
            result[key] = {
                "support": "estimated",
                "step_contact_count": len(run.events),
                "maximum_sample_interval_penetration": float(run.penetration.max()),
                "units": "m" if project.units == "SI" else "1",
                "warning": "discrete iterative contact, not exact impact",
            }
        elif key == "equilibrium" and project.backend == "rigid2d":
            from .contact_analysis import equilibrium

            result[key] = equilibrium(run)
        elif key == "impulses" and project.backend == "rigid2d":
            from .contact_analysis import impulse_history

            result[key] = {
                "support": "estimated",
                "records": impulse_history(run),
                "units": "N s" if project.units == "SI" else "1",
            }
        elif key == "constraints" and project.backend == "rigid2d":
            result[key] = {
                "support": "estimated",
                "maximum_residual": float(run.constraint_error.max())
                if run.constraint_error.size
                else 0.0,
                "units": "m",
            }
        elif key == "work":
            result[key] = {
                "units": unit,
                "support": "estimated",
                "quadrature": "adaptive augmented ODE"
                if project.solver.method in ("RK45", "DOP853")
                else "trapezoid at fixed solver ticks",
                "external": float(run.external_work[-1]),
                "dissipation": float(run.dissipation[-1]),
                "residual": float(
                    run.energy[-1] - run.energy[0] - run.external_work[-1] + run.dissipation[-1]
                ),
            }
        elif key in ("com", "angular_momentum") and not run.config.mass.sum() > 0:
            result[key] = {"support": "unsupported", "reason": "no massive dynamic body"}
        elif key == "com":
            c, _ = invariants(run)
            result[key] = {
                "support": "supported",
                "initial": c[0].tolist(),
                "final": c[-1].tolist(),
                "units": "m" if project.units == "SI" else "1",
            }
        elif key == "angular_momentum":
            _, a = invariants(run)
            result[key] = {
                "support": "supported",
                "initial": float(a[0]),
                "final": float(a[-1]),
                "units": "kg m²/s" if project.units == "SI" else "1",
            }
        elif key == "modes":
            from .oscillators import modal_analysis

            try:
                result[key] = {"support": "supported", **modal_analysis(run)}
            except SimulationError as e:
                result[key] = {"support": "unsupported", "reason": str(e)}
        elif key == "orbit":
            try:
                result[key] = {"support": "supported", **orbital_elements(run)}
            except SimulationError as e:
                result[key] = {"support": "unsupported", "reason": str(e)}
        elif key == "probes":
            result[key] = {}
            for probe in project.probes:
                try:
                    result[key][probe.id] = {
                        "support": "estimated",
                        **summarize_observable(run, probe.body, probe.quantity),
                    }
                except SimulationError as e:
                    result[key][probe.id] = {"support": "unsupported", "reason": str(e)}
        elif key == "period":
            value = period(run.time, run.position[:, 0, 0])
            result[key] = {
                "support": "estimated" if value is not None else "unsupported",
                "value": value,
                "units": "s" if project.units == "SI" else "1",
                "scope": run.config.body_ids[0] + ".position.x",
                "algorithm": "midrange upward crossing, median period",
            }
        else:
            result[key] = {"support": "unsupported"}
    for key, record in result.items():
        if key == "probes":
            result[key] = {
                name: metric_record(value, len(run.time), name) for name, value in record.items()
            }
        else:
            result[key] = metric_record(record, len(run.time))
    return result
