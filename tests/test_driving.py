import numpy as np
from driving import Controller, Observation, road_error

def test_blank_image_stops():
    assert road_error(np.zeros((120,160,3),dtype=np.uint8))[0] is None
    controller=Controller()
    steer, throttle, brake, status=controller.act(Observation(None,0,0,None,None,None))
    assert throttle == 0 and brake > 0

def test_distant_obstacle_does_not_stop():
    controller=Controller()
    _, throttle, brake, status = controller.act(Observation(.1,.5,0,None,None,15.0))
    assert throttle > 0 and brake == 0 and status == 'driving'

def test_near_obstacle_brakes():
    controller=Controller()
    _, throttle, brake, status = controller.act(Observation(0,.5,1,None,None,1.0))
    assert throttle == 0 and brake > 0

def test_collision_brakes():
    controller=Controller()
    _, throttle, brake, status=controller.act(Observation(0,.5,1,None,'wall',None))
    assert throttle == 0 and brake == 1

def test_road_offset_detected():
    image=np.full((120,160,3),[145,165,95],dtype=np.uint8)
    image[:,50:115]=[70,72,70]
    error, coverage=road_error(image)
    assert error is not None and abs(error)<.15 and coverage>.25
