import time
from threading import Thread
import numpy as np
from aetherphysics import RunControl,simulate,Project
from aetherphysics.lab_catalogue import example,catalogue
from aetherphysics.scene_render import Camera,minmax_envelope


def test_single_step_and_cancel():
    control=RunControl();control.pause();result=[]
    x=example("spring").model_dump()
    x["solver"].update(steps=1000000,sample_stride=1000)
    scene=Project.model_validate(x)
    thread=Thread(target=lambda:result.append(simulate(scene,cancel_token=control)))
    thread.start()
    try:
        assert control.tick==0
        control.single_step()
        end=time.monotonic()+1
        while control.tick<1 and time.monotonic()<end:time.sleep(.001)
        assert control.tick==1
        time.sleep(.025)
        assert control.tick==1
    finally:
        control.cancel();thread.join(1)
    assert not thread.is_alive() and result[0].status=="CANCELLED"
    assert result[0].time[-1]==scene.solver.dt


def test_projection_and_spike():
    c=Camera(.1,2.,123.,1024.,768.)
    assert np.max(np.abs(np.asarray(c.inverse(*c.project(2.4,-3.5)))-[2.4,-3.5]))<1e-9
    assert c.project(0.,1.)[1]<c.project(0.,0.)[1]
    y=np.zeros(100000);y[12345]=5.
    _,d=minmax_envelope(np.arange(len(y)),y)
    assert np.max(d)==5.
    assert len(catalogue())>=12
