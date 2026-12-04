import math
import numpy as np
import pytest
from aetherphysics import Project,simulate,sweep,analyze,compare_runs
from aetherphysics.mechanics import gravity
from aetherphysics.analysis import orbital_elements,invariants
from aetherphysics.contracts import SimulationError


def scalar_oracle(q,m,G,eps):
    out=np.zeros_like(q); U=0.
    for i in range(len(m)):
        for j in range(len(m)):
            if i==j:
                continue
            x,y=q[j]-q[i]
            radius=math.sqrt(x*x+y*y+eps*eps)
            out[i,0]+=G*m[i]*m[j]*x/radius**3
            out[i,1]+=G*m[i]*m[j]*y/radius**3
            U-=.5*G*m[i]*m[j]/radius
    return out,U


def test_gravity_differential():
    rng=np.random.default_rng(42)
    for k in range(100):
        n=int(rng.integers(2,90))
        q=rng.normal(size=(n,2)); m=rng.uniform(.1,2.,n)
        eps=.02 if k%2 else 0.
        f,u=gravity(q,m,1.,eps,tile=16)
        ref,ur=scalar_oracle(q,m,1.,eps)
        np.testing.assert_allclose(f,ref,rtol=1e-11,atol=1e-11*max(1.,np.max(abs(ref))))
        assert abs(u-ur)<=1e-11*abs(ur)
        np.testing.assert_allclose(gravity(q+[5.,-3.],m,1.,eps,tile=16)[0],f,
                                   rtol=1e-10,atol=1e-10*max(1.,np.max(abs(f))))
        assert np.linalg.norm(f.sum(axis=0))<=1e-12*max(1.,np.linalg.norm(f))
    with pytest.raises(SimulationError):
        gravity(np.zeros((2,2)),np.ones(2),1.,0.)
    f,u=gravity(np.zeros((2,2)),np.ones(2),1.,.1)
    assert np.all(f==0) and u==-10.


def binary(e=0.):
    sep=1-e; speed=math.sqrt((1+e)/(1-e))
    return Project.model_validate({"project_id":"binary","title":"Binary","units":"dimensionless",
        "world":{"gravity":[0.,0.]},"bodies":[
        {"id":"a","kind":"point","mass":.5,"position":[-sep/2,0.],"velocity":[0.,-speed/2]},
        {"id":"b","kind":"point","mass":.5,"position":[sep/2,0.],"velocity":[0.,speed/2]}],
        "forces":[{"id":"gravity","type":"mutual_gravity","G":1.}],
        "solver":{"method":"verlet","dt":.005,"steps":round(20*math.pi/.005),"sample_stride":5}})


def test_circular_binary():
    r=simulate(binary())
    assert r.status=="COMPLETED"
    radii=np.linalg.norm(r.position[:,1]-r.position[:,0],axis=1)
    assert np.max(abs(radii-1))<1e-3
    assert np.max(abs(r.energy-r.energy[0]))/abs(r.energy[0])<1e-4
    com,_=invariants(r)
    assert np.max(abs(com))<1e-8
    assert abs(orbital_elements(r)["period"]/(2*math.pi)-1)<.002


def test_elliptic_binary():
    x=binary(.4).model_dump()
    x["solver"].update(steps=round(4*math.pi/.005))
    r=simulate(Project.model_validate(x))
    assert abs(orbital_elements(r)["period"]/(2*math.pi)-1)<.002
    assert abs(orbital_elements(r)["eccentricity"]-.4)<.002


def test_sweep():
    p=Project.model_validate({"project_id":"spring","title":"Spring","world":{"gravity":[0.,0.]},
         "bodies":[{"id":"m","kind":"point","mass":1.,"position":[1.,0.],"velocity":[0.,0.]}],
         "forces":[{"id":"s","type":"spring_anchor","body":"m","anchor":[0.,0.],"k":4.,"rest_length":0.}],
         "solver":{"method":"verlet","dt":.02,"steps":3200,"sample_stride":2}})
    a=sweep(p,"forces.s.k",[1,4,9,-1])
    assert a["status"]=="PARTIAL"
    for row,k in zip(a["rows"],[1,4,9]):
        assert row["status"]=="COMPLETED"
        assert abs(row["metrics"]["period"]["value"]/(2*math.pi/math.sqrt(k))-1)<.002
    assert a["rows"][-1]["status"]=="FAILED"
    assert a["digest"]==sweep(p,"forces.s.k",[1,4,9,-1])["digest"]
    with pytest.raises(SimulationError):
        sweep(p,"forces.s.k",list(range(257)))
    r=simulate(p)
    assert compare_runs(r,r)["position_rms"]==0.
