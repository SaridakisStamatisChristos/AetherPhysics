"""Analysis of sealed samples; no numerical interpolation beyond record bounds."""
import numpy as np
from .contracts import Project, SimulationError


def period(time, signal):
    time=np.asarray(time)
    signal=np.asarray(signal)
    if len(time)<8 or not np.isfinite(signal).all() or np.ptp(signal)==0:
        return None
    level=(np.max(signal)+np.min(signal))/2
    i=np.flatnonzero((signal[:-1]<level)&(signal[1:]>=level))
    if len(i)<3:
        return None
    roots=time[i]+(time[i+1]-time[i])*(level-signal[i])/(signal[i+1]-signal[i])
    value=float(np.median(np.diff(roots)))
    if np.max(np.diff(time))>value/10:
        return None
    return value


def compare_runs(a,b):
    if a.config.body_ids!=b.config.body_ids:
        raise SimulationError("INVALID_SCHEMA","incompatible body IDs")
    pa=Project.model_validate_json(a.config.project_bytes)
    pb=Project.model_validate_json(b.config.project_bytes)
    if pa.units!=pb.units:
        raise SimulationError("INVALID_SCHEMA","incompatible units")
    lo=max(a.time[0],b.time[0]); hi=min(a.time[-1],b.time[-1])
    if hi<=lo:
        raise SimulationError("INVALID_SCHEMA","no overlapping time interval")
    t=np.unique(np.concatenate(([lo,hi],a.time[(a.time>=lo)&(a.time<=hi)],b.time[(b.time>=lo)&(b.time<=hi)])))
    def interp(r):
        return np.stack([np.interp(t,r.time,x) for x in r.position.reshape(len(r.time),-1).T],axis=1)
    error=interp(a)-interp(b)
    return {"start_s":float(lo),"end_s":float(hi),"samples":len(t),
            "position_rms":float(np.sqrt(np.mean(error**2))),
            "position_max_abs":float(np.max(np.abs(error))),"units":"m" if pa.units=="SI" else "1"}
