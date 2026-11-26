from driving import Controller, Observation, extract_observation
from sim_protocol import DonkeyClient


def test_cte_steers_against_displacement():
    for cte in (-1, 1):
        obs, _ = extract_observation({'cte': cte}, source='cte')
        assert Controller().act(obs)[0] * cte < 0


def test_heading_correction_before_crossing_center():
    controller = Controller()
    for error in (0.4, 0.3, 0.2, 0.1):
        steer, *_ = controller.act(Observation(error, 1, 0.5, None, None, None), dt=0.1)
    assert steer < 0
    controller.reset()
    assert controller.act(Observation(0, 1, 0, 0, None, None))[0] == 0


def test_collision_survives_between_control_ticks():
    client = DonkeyClient()
    for hit in ('wall', 'none'):
        client._handle({'msg_type': 'telemetry', 'hit': hit})
    assert client.snapshot()[2]['hit'] == 'wall'
    assert client.snapshot()[2]['hit'] == 'none'
