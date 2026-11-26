
"""Asynchronous CLEF Flash advisor for DonkeyCar simulation.

CLEF runs in a background thread and provides high-level
driving advice. The real-time steering controller remains
responsible for steering, throttle, and immediate safety.

Uses TypeSafe SDK with Ollama and clef-flash-4k.
"""

import json
import os
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Advice:
    speed_factor: float
    risk: float
    choice: str
    issued: float
    sequence: int
    observed_at: float


class ClefAdvisor:
    def __init__(self, timeout=30):
        self.timeout = timeout

        self._lock = threading.Lock()
        self._latest_input = None
        self._latest_output = None

        self.last_latency = None
        self.error = None

        self.requests_completed = 0
        self.requests_failed = 0
        self.responses_rejected = 0

        self.stop_event = threading.Event()

        self.worker = threading.Thread(
            target=self._work,
            daemon=True,
            name="CLEF-Advisor",
        )

    # --------------------------------------------------
    # START
    # --------------------------------------------------

    def start(self):
        if not self.worker.is_alive():
            self.worker.start()
            print("CLEF advisor started")

    # --------------------------------------------------
    # STOP
    # --------------------------------------------------

    def close(self):
        self.stop_event.set()

        if (
            self.worker.is_alive()
            and threading.current_thread() is not self.worker
        ):
            self.worker.join(timeout=0.25)

    # --------------------------------------------------
    # SUBMIT OBSERVATION
    # --------------------------------------------------

    def submit(self, sequence, observation):
        """Submit the newest simulator observation.

        Older pending observations are replaced.
        An inference already running is not interrupted.
        """

        with self._lock:
            self._latest_input = (
                sequence,
                time.monotonic(),
                observation,
            )

    # --------------------------------------------------
    # GET SAFE, CURRENT ADVICE
    # --------------------------------------------------

    def get(
        self,
        current_sequence,
        max_age_s=0.8,
        max_lag_frames=16,
    ):
        """Return advice only when its observation is recent.

        Completed inference results remain available internally
        for debugging, even when they are too stale to apply.
        """

        with self._lock:
            result = self._latest_output

        if result is None:
            return None

        age = time.monotonic() - result.observed_at
        frame_lag = current_sequence - result.sequence

        if age > max_age_s:
            return None

        if frame_lag < 0 or frame_lag > max_lag_frames:
            return None

        return result

    # --------------------------------------------------
    # GET LAST COMPLETED RESULT FOR DEBUGGING
    # --------------------------------------------------

    def get_last_result(self):
        """Return the latest CLEF result, even if stale.

        Use for monitoring only, not vehicle control.
        """

        with self._lock:
            return self._latest_output

    # --------------------------------------------------
    # GET STATISTICS
    # --------------------------------------------------

    def get_stats(self):
        with self._lock:
            last_result = self._latest_output

            return {
                "completed": self.requests_completed,
                "failed": self.requests_failed,
                "rejected": self.responses_rejected,
                "last_latency": self.last_latency,
                "last_choice": (
                    last_result.choice
                    if last_result is not None
                    else None
                ),
                "error": self.error,
            }

    # --------------------------------------------------
    # BACKGROUND WORKER
    # --------------------------------------------------

    def _work(self):
        try:
            from typesafe_sdk import (
                TypeSafeClient,
                Choice,
                Score,
            )

            questions = {
                "pace": Choice(
                    instructions=(
                        "Choose a safe pace for a simulated "
                        "autonomous vehicle. "
                        "Choose normal when lane tracking is "
                        "reliable and there is no immediate hazard. "
                        "Choose slow for uncertainty or moderate risk. "
                        "Choose stop only when an immediate hazard "
                        "or clearly lost control is indicated. "
                        "Do not stop merely because an obstacle "
                        "may be far away."
                    ),
                    criteria={
                        "normal": (
                            "Lane confidently tracked with "
                            "no immediate hazard"
                        ),
                        "slow": (
                            "Uncertain conditions or "
                            "moderate driving risk"
                        ),
                        "stop": (
                            "Immediate hazard or "
                            "clearly lost control"
                        ),
                    },
                ),

                "risk": Score(
                    instructions=(
                        "Rate current simulated driving risk "
                        "based only on the provided telemetry."
                    ),
                    criteria=[
                        "Minimal",
                        "Low",
                        "Moderate",
                        "High",
                        "Critical",
                    ],
                ),
            }

        except ImportError as exc:
            with self._lock:
                self.error = str(exc)

            print("CLEF SDK IMPORT ERROR:", exc)
            return

        print(
            "CLEF worker initialized. "
            "Model:",
            os.getenv(
                "TYPESAFE_DEFAULT_MODEL",
                "clef-flash-4k",
            ),
        )

        last_sequence = -1

        while not self.stop_event.is_set():

            with self._lock:
                pending = self._latest_input

            if (
                pending is None
                or pending[0] == last_sequence
            ):
                self.stop_event.wait(0.05)
                continue

            sequence, submitted, state = pending

            last_sequence = sequence
            begin = time.monotonic()

            print(
                f"\nCLEF REQUEST: "
                f"sequence={sequence}"
            )

            try:
                with TypeSafeClient(
                    base_url=os.getenv("TYPESAFE_BASE_URL", "http://localhost:11434"),
                    model=os.getenv("TYPESAFE_DEFAULT_MODEL", "clef-flash-4k"),
                    api_key=os.getenv("TYPESAFE_API_KEY", "ollama"),
                    timeout=self.timeout
                ) as client:

                    result = client.system_one(
                        state=json.dumps(state),
                        questions=questions,
                    )

                choice = result.choices["pace"].choice
                risk = float(
                    result.scores["risk"].score
                )

                speed_factors = {
                    "normal": 1.0,
                    "slow": 0.55,
                    "stop": 0.0,
                }

                factor = speed_factors.get(
                    choice,
                    0.55,
                )

                finished = time.monotonic()
                latency = finished - begin
                input_age = finished - submitted

                advice = Advice(
                    speed_factor=factor,
                    risk=risk,
                    choice=choice,
                    issued=finished,
                    observed_at=submitted,
                    sequence=sequence,
                )

                # Store every completed response for diagnostics.
                # The get() method still controls freshness.
                with self._lock:
                    self._latest_output = advice
                    self.last_latency = latency
                    self.requests_completed += 1
                    self.error = None

                print(
                    f"CLEF RESPONSE: "
                    f"choice={choice}, "
                    f"risk={risk:.2f}, "
                    f"latency={latency:.2f}s, "
                    f"input_age={input_age:.2f}s"
                )

                if input_age > 2.0:
                    print(
                        "CLEF WARNING: Response used an "
                        "observation older than 2 seconds. "
                        "Retained for diagnostics; "
                        "verify freshness before applying."
                    )

            except Exception as exc:
                with self._lock:
                    self.requests_failed += 1
                    self.error = str(exc)

                print(
                    "CLEF INFERENCE ERROR:",
                    repr(exc),
                )

                self.stop_event.wait(0.4)
