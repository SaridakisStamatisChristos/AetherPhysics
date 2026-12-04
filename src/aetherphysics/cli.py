import argparse
import importlib.util
import json
import shutil
import sys
from importlib.metadata import version

from .contracts import Project, SimulationError, load_project
from .sdk import analyze, simulate
from .storage import load_run, seal, state_digest


def doctor():
    return {"python":sys.version.split()[0],
            "numpy":version("numpy"),"scipy":version("scipy"),
            "optional":{x:importlib.util.find_spec(x) is not None
                        for x in ["PySide6","pyqtgraph","pymunk","matplotlib"]},
            "ffmpeg":shutil.which("ffmpeg"),"ffprobe":shutil.which("ffprobe"),
            "supported_runtime":["point fixed step","point adaptive RK45/DOP853"]+(["rigid2d"] if importlib.util.find_spec("pymunk") else [])}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aetherphysics")
    sub = parser.add_subparsers(dest="command",required=True)
    for cmd in ["doctor","validate","run","analyze","schema","gui"]:
        p = sub.add_parser(cmd)
        p.add_argument("--json",action="store_true")
        if cmd in ["validate","run","analyze"]:
            p.add_argument("path")
        if cmd=="gui":
            p.add_argument("path",nargs="?")
        if cmd=="run":
            p.add_argument("--out",required=True)
        if cmd=="analyze":
            p.add_argument("--metric",action="append")
    a = parser.parse_args(argv)
    try:
        if a.command=="gui":
            try:
                from .gui import main as gui_main
            except ImportError as e:
                raise SimulationError("DEPENDENCY_UNAVAILABLE","install aetherphysics[gui]") from e
            return gui_main(a.path)
        if a.command=="doctor":
            result=doctor()
        elif a.command=="schema":
            result=Project.model_json_schema()
        elif a.command=="validate":
            load_project(a.path)
            result={"valid":True,"issues":[]}
        elif a.command=="run":
            run=simulate(load_project(a.path))
            path=seal(run,a.out)
            result={"status":run.status,"path":str(path),"state_digest":state_digest(run),
                    "reason":run.reason}
            print(json.dumps(result,allow_nan=False))
            return {"COMPLETED":0,"FAILED":4,"CANCELLED":130}[run.status]
        else:
            result=analyze(load_run(a.path),a.metric)
        print(json.dumps(result,allow_nan=False,indent=None if a.json else 2))
        return 0
    except SimulationError as e:
        print(json.dumps({"code":e.code,"message":str(e)}),file=sys.stderr)
        return {"INVALID_SCHEMA":2,"UNSUPPORTED_MODEL":3,"DEPENDENCY_UNAVAILABLE":3,
                "RESOURCE_LIMIT":4,"NUMERIC_FAILURE":4,"SINGULARITY":4,"IO_ERROR":5}.get(e.code,4)
    except OSError as e:
        print(str(e),file=sys.stderr)
        return 5
