"""Non-blocking LAYA typed-decision advisor for the DonkeyCar Unity simulator.

Not intended for physical-vehicle control. Results are ignored if the original
observation is stale; the deterministic controller remains the safety fallback.
"""
import json
import threading
import time
from dataclasses import dataclass

QUESTIONS = {
    'steering': {
        'type': 'choice',
        'instructions': (
            'For this simulated vehicle, choose only a small correction relative '
            'to current baseline steering. Lane error > 0 means the lane center '
            'is to the right and positive steering turns right. Do not choose '
            'a direction without clear evidence.'
        ),
        'criteria': {
            'follow': 'Follow the existing steering controller; no additional correction',
            'left': 'Apply a small negative steering correction',
            'right': 'Apply a small positive steering correction',
        },
    },
    'pace': {
        'type': 'choice',
        'instructions': (
            'Select simulated driving pace given current lane error, speed and '
            'track visibility. Do not stop for a distant or unverified hazard.'
        ),
        'criteria': {
            'normal': 'Lane tracking is reliable and there is no immediate hazard',
            'slow': 'Turn is sharp or track tracking is uncertain',
            'stop': 'Verified immediate hazard or the lane is entirely lost',
        },
    },
    'risk': {
        'type': 'score',
        'instructions': 'Rate the simulated driving risk based only on provided facts.',
        'criteria': ['Minimal', 'Low', 'Moderate', 'High', 'Critical'],
    },
}

@dataclass(frozen=True)
class Advice:
    speed_factor: float
    risk: float
    choice: str  # pace; retained for compatibility with previous logs
    issued: float
    sequence: int
    steering_choice: str = 'follow'
    steering_adjust: float = 0.0
    observed_at: float = 0.0
    confidence: float = 0.0

class LayaAdvisor:
    def __init__(self, max_observation_age=0.8):
        self.max_observation_age = max_observation_age
        self._lock = threading.Lock()
        self._latest_input = None
        self._latest_output = None
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self._work, daemon=True, name='LAYA-Advisor')
        self.last_latency = None
        self.error = None
        self.requests_completed = 0
        self.responses_stale = 0
        self.requests_failed = 0

    def start(self):
        if not self.worker.is_alive():
            self.worker.start()

    def close(self):
        self.stop_event.set()
        if self.worker.is_alive():
            self.worker.join(timeout=0.25)

    def submit(self, sequence, observation):
        with self._lock:
            self._latest_input = (sequence, time.monotonic(), dict(observation))

    def get(self, current_sequence, max_age_s=None, max_lag_frames=16):
        with self._lock:
            advice = self._latest_output
        if advice is None:
            return None
        age_limit = self.max_observation_age if max_age_s is None else min(max_age_s, self.max_observation_age)
        if time.monotonic() - advice.observed_at > age_limit:
            return None
        if not 0 <= current_sequence - advice.sequence <= max_lag_frames:
            return None
        return advice

    def _work(self):
        try:
            import laya
            print('Loading LAYA typed-decisions checkpoint...')
            agent = laya.load('convaiinnovations/laya', subfolder='typed-decisions')
            print('LAYA model ready')
        except Exception as exc:
            self.error = f'LAYA initialization: {exc}'
            print(self.error)
            return
        last_seq = -1
        while not self.stop_event.is_set():
            with self._lock:
                pending = self._latest_input
            if pending is None or pending[0] == last_seq:
                self.stop_event.wait(0.02)
                continue
            seq, submitted, state = pending
            last_seq = seq
            begin = time.monotonic()
            try:
                result = agent.system_one(json.dumps(state, separators=(',', ':')), QUESTIONS)
                answers = result['answers']
                steer_answer = answers['steering']
                steer = str(steer_answer['choice'])
                pace = str(answers['pace']['choice'])
                if steer not in ('follow', 'left', 'right') or pace not in ('normal', 'slow', 'stop'):
                    raise ValueError('Unexpected LAYA choice')
                risk = float(answers['risk']['score'])
                conf = float(steer_answer.get('answer_confidence', 0.0))
                # Keep LAYA's steering influence intentionally small. A generic
                # classifier is not a trained lane-following controller.
                adjust = {'follow': 0.0, 'left': -0.10, 'right': 0.10}[steer]
                if conf < 0.55:
                    adjust = 0.0
                now = time.monotonic()
                advice = Advice(
                    speed_factor={'normal': 1.0, 'slow': 0.6, 'stop': 0.0}[pace],
                    risk=risk,
                    choice=pace,
                    issued=now,
                    sequence=seq,
                    steering_choice=steer,
                    steering_adjust=adjust,
                    observed_at=submitted,
                    confidence=conf,
                )
                with self._lock:
                    self._latest_output = advice
                    self.last_latency = now - begin
                    self.requests_completed += 1
                    if now - submitted > self.max_observation_age:
                        self.responses_stale += 1
                    self.error = None
                print(f'LAYA: steer={steer} pace={pace} risk={risk:.2f} '
                      f'confidence={conf:.2f} latency={now-begin:.3f}s '
                      f'input_age={now-submitted:.3f}s')
            except Exception as exc:
                self.error = str(exc)
                self.requests_failed += 1
                print('LAYA inference error:', repr(exc))
                self.stop_event.wait(0.2)
