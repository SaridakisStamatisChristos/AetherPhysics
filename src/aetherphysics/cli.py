"""Installed command-line interface for the offline scientific workflow."""

import argparse
import importlib
import json
import shutil
import sys
from importlib.metadata import version
from pathlib import Path

from .analysis import compare_runs
from .capabilities import Capabilities
from .contracts import Project, SimulationError, canonical, load_project, strict_loads
from .experiments import sweep, sweep_grid
from .exports import FORMATS, bundle, export, import_bundle, output_file
from .journal import recover_journal
from .lab_catalogue import catalogue, example
from .sdk import analyze, simulate
from .storage import load_run, state_digest


def doctor():
    optional = {}
    diagnostics = {}
    for module in ("PySide6.QtWidgets", "pyqtgraph", "pymunk", "matplotlib"):
        key = module.split(".")[0]
        try:
            importlib.import_module(module)
            optional[key] = True
        except (ImportError, OSError) as exc:
            optional[key] = False
            diagnostics[key] = str(exc)
    return {
        "capabilities": Capabilities().report(),
        "python": sys.version.split()[0],
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "optional": optional,
        "diagnostics": diagnostics,
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "supported_runtime": ["point fixed step", "point adaptive RK45/DOP853"]
        + (["rigid2d"] if optional["pymunk"] else []),
    }


def write_json(path, value, overwrite=False):
    with output_file(path, overwrite) as tmp:
        tmp.write_bytes(canonical(value))


def protect_input(source, destination):
    source = Path(source).resolve()
    destination = Path(destination).resolve()
    if destination == source or (source.is_dir() and source in destination.parents):
        raise SimulationError("IO_ERROR", "output may not replace an input or sealed run member")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aetherphysics")
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in (
        "doctor",
        "validate",
        "run",
        "analyze",
        "schema",
        "gui",
        "recover",
        "compare",
        "sweep",
        "sweep-grid",
        "export",
        "bundle",
        "import",
    ):
        p = sub.add_parser(cmd)
        p.add_argument("--json", action="store_true")
        if cmd in (
            "validate",
            "run",
            "analyze",
            "export",
            "bundle",
            "import",
            "sweep",
            "sweep-grid",
            "recover",
        ):
            p.add_argument("path")
        if cmd == "gui":
            p.add_argument("path", nargs="?")
            p.add_argument(
                "--smoke", action="store_true", help="Open and close a finite Qt startup check"
            )
        if cmd in ("run", "export", "bundle", "sweep", "sweep-grid", "recover"):
            p.add_argument("--out", required=True)
        if cmd == "import":
            p.add_argument("--out")
        if cmd == "analyze":
            p.add_argument("--metric", action="append")
        if cmd == "compare":
            p.add_argument("left")
            p.add_argument("right")
            p.add_argument("--out")
        if cmd == "sweep-grid":
            p.add_argument("--grid", required=True, help="JSON object of stable paths to arrays")
            p.add_argument("--seed-policy", choices=["fixed", "increment"], default="fixed")
            p.add_argument("--rank", choices=["period", "energy.final"])
        if cmd == "sweep":
            p.add_argument("--parameter", required=True)
            p.add_argument("--values", required=True, help="Comma-separated finite numbers")
        if cmd in ("compare", "export", "bundle"):
            p.add_argument("--overwrite", action="store_true")
        if cmd == "export":
            p.add_argument("--format", choices=FORMATS, required=True)
            p.add_argument("--view", default="scene")
            p.add_argument("--width", type=int)
            p.add_argument("--height", type=int)
            p.add_argument("--theme")
            p.add_argument("--fps", type=int)
            p.add_argument("--start", type=float)
            p.add_argument("--end", type=float)
            p.add_argument("--speed", type=float)
            p.add_argument("--time", type=float)
            p.add_argument("--ffmpeg")
            p.add_argument("--ffprobe")
    ex = sub.add_parser("examples")
    es = ex.add_subparsers(dest="example_command", required=True)
    es.add_parser("list")
    copy = es.add_parser("copy")
    copy.add_argument("id")
    copy.add_argument("--out", required=True)
    copy.add_argument("--overwrite", action="store_true")
    a = parser.parse_args(argv)
    try:
        if a.command == "gui":
            try:
                from .gui import main as gui_main
            except ImportError as e:
                raise SimulationError("DEPENDENCY_UNAVAILABLE", "install aetherphysics[gui]") from e
            return gui_main(a.path, smoke=a.smoke)
        if a.command == "doctor":
            result = doctor()
        elif a.command == "schema":
            result = Project.model_json_schema()
        elif a.command == "examples":
            if a.example_command == "list":
                result = catalogue()
            else:
                write_json(a.out, example(a.id), a.overwrite)
                result = {"path": a.out, "id": a.id}
        elif a.command == "validate":
            load_project(a.path)
            result = {"valid": True, "issues": []}
        elif a.command == "run":
            run = simulate(load_project(a.path), output_dir=a.out)
            path = str(Path(a.out) / run.run_id)
            result = {
                "status": run.status,
                "path": str(path),
                "state_digest": state_digest(run),
                "reason": run.reason,
            }
            print(json.dumps(result, allow_nan=False))
            return {"COMPLETED": 0, "FAILED": 4, "CANCELLED": 130}[run.status]
        elif a.command == "recover":
            run = recover_journal(a.path, a.out)
            result = {"status": run.status, "run_id": run.run_id}
        elif a.command == "analyze":
            result = analyze(load_run(a.path), a.metric)
        elif a.command == "compare":
            result = compare_runs(load_run(a.left), load_run(a.right))
            if a.out:
                protect_input(a.left, a.out)
                protect_input(a.right, a.out)
                write_json(a.out, result, a.overwrite)
        elif a.command == "sweep-grid":
            result = sweep_grid(
                load_project(a.path),
                strict_loads(a.grid),
                a.out,
                seed_policy=a.seed_policy,
                rank=a.rank,
            )
        elif a.command == "sweep":
            result = sweep(
                load_project(a.path), a.parameter, [float(v) for v in a.values.split(",")], a.out
            )
        elif a.command == "bundle":
            protect_input(a.path, a.out)
            result = bundle(load_run(a.path), a.out, a.overwrite)
        elif a.command == "import":
            run = import_bundle(a.path, a.out)
            result = {"run_id": run.run_id, "status": run.status, "state_digest": state_digest(run)}
        else:
            protect_input(a.path, a.out)
            options = {}
            keys = (
                ("width", "height", "theme", "fps", "start", "end", "speed", "ffmpeg", "ffprobe")
                if a.format == "mp4"
                else ("width", "height", "theme")
                if a.format in ("svg", "png")
                else ()
            )
            for key in keys:
                if getattr(a, key) is not None:
                    options[key] = getattr(a, key)
            if a.format in ("svg", "png") and a.time is not None:
                options["time_s"] = a.time
            result = export(load_run(a.path), a.format, a.out, a.view, a.overwrite, **options)
        print(json.dumps(result, allow_nan=False, indent=None if getattr(a, "json", False) else 2))
        return 0
    except KeyboardInterrupt:
        print(
            json.dumps(
                {"code": "CANCELLED", "message": "interrupted; recover any committed journal"}
            ),
            file=sys.stderr,
        )
        return 130
    except SimulationError as e:
        print(json.dumps({"code": e.code, "message": str(e)}), file=sys.stderr)
        return {
            "INVALID_SCHEMA": 2,
            "UNSUPPORTED_MODEL": 3,
            "DEPENDENCY_UNAVAILABLE": 3,
            "RESOURCE_LIMIT": 4,
            "NUMERIC_FAILURE": 4,
            "SINGULARITY": 4,
            "IO_ERROR": 5,
            "CANCELLED": 130,
        }.get(e.code, 4)
    except ValueError as e:
        print(json.dumps({"code": "INVALID_SCHEMA", "message": str(e)}), file=sys.stderr)
        return 2
    except OSError as e:
        print(str(e), file=sys.stderr)
        return 5
