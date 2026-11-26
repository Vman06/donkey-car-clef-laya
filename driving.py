
"""DonkeyCar vision and smooth closed-loop driving controller.

Supports:
- Camera-based road detection
- Simulator cross-track error (CTE)
- Filtered PD steering
- Steering rate limiting
- Speed-aware throttle
- LAYA steering and speed advice
- Collision and off-track protection

Designed for simulation, not physical vehicles.
"""

import base64
import io
from dataclasses import dataclass

import numpy as np
from PIL import Image


@dataclass
class Observation:
    error: float | None
    coverage: float
    speed: float
    cte: float | None
    hit: str | None
    front_range: float | None


def clamp(value, low, high):
    return float(np.clip(value, low, high))


def finite_number(value, default=None):
    try:
        number = float(value)
        return number if np.isfinite(number) else default
    except (TypeError, ValueError):
        return default


# -------------------------------------------------------
# IMAGE PROCESSING
# -------------------------------------------------------

def read_image(telemetry):
    raw = telemetry.get("image")

    if not raw:
        return None

    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]

    try:
        decoded = base64.b64decode(raw)
        image = Image.open(io.BytesIO(decoded)).convert("RGB")
        return np.asarray(image)

    except (OSError, ValueError):
        return None


def road_error(rgb):
    """Estimate road center using simple image segmentation."""

    if rgb is None or rgb.ndim != 3 or rgb.shape[2] != 3:
        return None, 0.0

    h, w, _ = rgb.shape

    rows = rgb[
        int(h * 0.60):int(h * 0.88):max(1, h // 40)
    ]

    if rows.size == 0:
        return None, 0.0

    f = rows.astype(np.float32)

    luminance = (
        0.2126 * f[..., 0]
        + 0.7152 * f[..., 1]
        + 0.0722 * f[..., 2]
    )

    saturation = f.max(axis=2) - f.min(axis=2)

    mask = (
        (luminance > 18)
        & (luminance < 125)
        & (saturation < 75)
    )

    mask = np.mean(mask, axis=0) > 0.45
    coverage = float(mask.mean())

    if coverage < 0.12 or coverage > 0.90:
        return None, coverage

    indices = np.where(mask)[0]

    bands = np.split(
        indices,
        np.where(np.diff(indices) > 1)[0] + 1,
    )

    bands = [
        b for b in bands
        if len(b) >= max(6, int(0.12 * w))
    ]

    if not bands:
        return None, coverage

    band = min(
        bands,
        key=lambda b: abs(float(b.mean()) - (w - 1) / 2),
    )

    center = float(band.mean())

    error = (center - (w - 1) / 2) / (w / 2)

    return clamp(error, -1, 1), len(band) / w


# -------------------------------------------------------
# TELEMETRY
# -------------------------------------------------------

def extract_observation(msg, source="vision"):
    cte = finite_number(msg.get("cte"))

    rgb = read_image(msg)
    vision_error, coverage = road_error(rgb)

    if source == "cte" and cte is not None:
        error = clamp(-cte / 3.0, -1, 1)
    else:
        error = vision_error

    hit = msg.get("hit")

    if hit is None or str(hit).strip().lower() in (
        "",
        "none",
        "null",
    ):
        hit = None
    else:
        hit = str(hit)

    return (
        Observation(
            error=error,
            coverage=coverage,
            speed=finite_number(msg.get("speed"), 0.0) or 0.0,
            cte=cte,
            hit=hit,
            front_range=None,
        ),
        rgb,
    )


# -------------------------------------------------------
# SMOOTH DRIVING CONTROLLER
# -------------------------------------------------------

class Controller:
    def __init__(self):
        # Steering controller
        self.kp = 1.8
        self.kd = 1.2

        # Steering constraints
        self.max_steering = 1.0
        self.max_steering_rate = 5.0

        # Throttle configuration
        self.max_throttle = 0.24
        self.min_throttle = 0.10
        self.target_speed = 1.5

        # Internal controller state
        self.filtered_error = 0.0
        self.filtered_derivative = 0.0

        self.last_error = 0.0
        self.last_steering = 0.0

        self.initialized = False

    def reset(self):
        """Clear controller history after simulator resets."""

        self.filtered_error = 0.0
        self.filtered_derivative = 0.0
        self.last_error = 0.0
        self.last_steering = 0.0
        self.initialized = False

    def act(self, obs, advice=None, dt=0.05):
        dt = clamp(dt, 0.01, 0.25)

        # -----------------------------------------------
        # COLLISION PROTECTION
        # -----------------------------------------------

        if obs.hit:
            self.reset()
            return 0.0, 0.0, 1.0, "collision"

        # -----------------------------------------------
        # LOST ROAD
        # -----------------------------------------------

        if obs.error is None:
            self.reset()
            return 0.0, 0.0, 0.55, "road_not_detected"

        error = clamp(obs.error, -1.0, 1.0)

        # A large simulator CTE means we may have
        # left the track entirely.
        if obs.cte is not None and abs(obs.cte) > 3.0:
            self.reset()
            return 0.0, 0.0, 0.6, "off_track"

        # -----------------------------------------------
        # FILTER CROSS-TRACK ERROR
        # -----------------------------------------------

        if not self.initialized:
            self.filtered_error = error
            self.last_error = error
            self.filtered_derivative = 0.0
            self.initialized = True

        else:
            error_alpha = dt / (0.06 + dt)
            derivative_alpha = dt / (0.10 + dt)
            self.filtered_error = (
                error_alpha * error
                + (1.0 - error_alpha)
                * self.filtered_error
            )

            raw_derivative = (
                self.filtered_error - self.last_error
            ) / dt

            raw_derivative = clamp(
                raw_derivative,
                -2.0,
                2.0,
            )

            self.filtered_derivative = (
                derivative_alpha * raw_derivative
                + (1.0 - derivative_alpha)
                * self.filtered_derivative
            )

            self.last_error = self.filtered_error

        # -----------------------------------------------
        # PD STEERING
        # -----------------------------------------------

        steering_goal = (
                self.kp * self.filtered_error
                + self.kd * self.filtered_derivative
        )

        # -----------------------------------------------
        # LAYA STEERING CORRECTION
        # -----------------------------------------------

        if advice is not None:
            adjustment = finite_number(
                getattr(advice, "steering_adjust", 0.0),
                0.0,
            )

            adjustment = clamp(
                adjustment,
                -0.10,
                0.10,
            )

            # Small correction, not full control.
            steering_goal += adjustment

        steering_goal = clamp(
            steering_goal,
            -self.max_steering,
            self.max_steering,
        )

        # -----------------------------------------------
        # STEERING RATE LIMITER
        # -----------------------------------------------

        max_delta = self.max_steering_rate * dt

        steer = clamp(
            steering_goal,
            self.last_steering - max_delta,
            self.last_steering + max_delta,
        )

        steer = clamp(
            steer,
            -self.max_steering,
            self.max_steering,
        )

        self.last_steering = steer

        # -----------------------------------------------
        # SPEED-DEPENDENT THROTTLE
        # -----------------------------------------------

        turn_severity = max(
            abs(steer) / self.max_steering,
            abs(self.filtered_error),
        )

        target = self.max_throttle * (
            1.0 - 0.55 * turn_severity
        )

        target = clamp(
            target,
            self.min_throttle,
            self.max_throttle,
        )

        # Reduce throttle when above target speed.
        if obs.speed >= self.target_speed:
            target = 0.0

        elif obs.speed > self.target_speed * 0.85:
            target *= 0.5

        # -----------------------------------------------
        # LAYA PACE ADVICE
        # -----------------------------------------------

        if advice is not None:
            factor = finite_number(
                getattr(advice, "speed_factor", 1.0),
                1.0,
            )

            factor = clamp(factor, 0.0, 1.0)

            if factor <= 0:
                return steer, 0.0, 0.6, "laya_stop_advisory"

            target *= factor

        # -----------------------------------------------
        # VERIFIED OBSTACLE DISTANCE
        # -----------------------------------------------

        if obs.front_range is not None:
            distance = finite_number(obs.front_range)

            if distance is not None:
                if distance < 1.6:
                    return steer, 0.0, 0.8, "near_obstacle"

                if distance < 4.0:
                    target *= 0.5

        # -----------------------------------------------
        # FINAL CONTROL OUTPUT
        # -----------------------------------------------

        return (
            float(steer),
            clamp(target, 0.0, self.max_throttle),
            0.0,
            "driving",
        )

