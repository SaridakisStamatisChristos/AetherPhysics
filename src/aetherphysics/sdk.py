"""Headless shared application service."""
from .contracts import Project, SimulationError, load_project, validate
from .core import CancelToken, RunConfig, RunRecord, compile_project, run_point
from .storage import seal, load_run, state_digest


def simulate(scene, output_dir=None, on_progress=None, cancel_token=None):
    run = run_point(compile_project(scene),on_progress,cancel_token)
    if output_dir is not None:
        seal(run,output_dir)
    return run


def analyze(run, metrics=None):
    selected = metrics or ["energy","momentum","work"]
    result = {}
    for key in selected:
        if key == "energy":
            result[key] = {"units":"J","support":"supported",
                           "initial":float(run.energy[0]),"final":float(run.energy[-1]),
                           "minimum":float(run.energy.min()),"maximum":float(run.energy.max())}
        elif key == "momentum":
            result[key] = {"units":"kg m/s","support":"supported",
                           "initial":run.momentum[0].tolist(),"final":run.momentum[-1].tolist()}
        elif key == "work":
            result[key] = {"units":"J","support":"estimated",
                           "quadrature":"trapezoid at fixed solver ticks",
                           "external":float(run.external_work[-1]),
                           "dissipation":float(run.dissipation[-1]),
                           "residual":float(run.energy[-1]-run.energy[0]-run.external_work[-1]+run.dissipation[-1])}
        else:
            result[key] = {"support":"unsupported"}
    return result
