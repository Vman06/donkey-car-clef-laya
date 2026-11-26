
"""DonkeyCar Unity TCP protocol client."""

import json
import socket
import threading
import time


class DonkeyClient:
    def __init__(
        self,
        host="127.0.0.1",
        port=9091,
        scene="generated_track",
    ):
        self.host = host
        self.port = port
        self.scene = scene

        self.sock = None
        self.thread = None

        self._write = threading.Lock()
        self._state_lock = threading.Lock()
        self._stop = threading.Event()

        self._pending_hit = None
        self.telemetry = None
        self.telemetry_at = 0.0
        self.sequence = 0

        self.ready = False
        self.connected = False
        self.error = None

        self.scene_loading = False
        self._scene_names_requested = False
        self._camera_configured = False

    # --------------------------------------------------
    # START
    # --------------------------------------------------

    def start(self):
        if self.thread and self.thread.is_alive():
            return

        self._stop.clear()

        self.error = None
        self.ready = False
        self.connected = False

        self.scene_loading = False
        self._scene_names_requested = False
        self._camera_configured = False

        with self._state_lock:
            self._pending_hit = None
            self.telemetry = None
            self.telemetry_at = 0.0
            self.sequence = 0

        self.thread = threading.Thread(
            target=self._receive,
            daemon=True,
        )
        self.thread.start()

    # --------------------------------------------------
    # CLOSE
    # --------------------------------------------------

    def close(self):
        self._stop.set()

        sock = self.sock

        if sock:
            try:
                self.send_control(0, 0, 1)
            except (OSError, RuntimeError):
                pass

            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                sock.close()
            except OSError:
                pass

        if (
            self.thread
            and self.thread is not threading.current_thread()
        ):
            self.thread.join(timeout=2)

        self.connected = False
        self.ready = False

    # --------------------------------------------------
    # SEND JSON
    # --------------------------------------------------

    def send(self, obj):
        encoded = json.dumps(
            obj,
            separators=(",", ":")
        ).encode("utf-8")

        with self._write:
            sock = self.sock
            if sock is not None:
                sock.sendall(encoded)

    # --------------------------------------------------
    # CONTROL
    # --------------------------------------------------

    def send_control(self, steering, throttle, brake=0):
        self.send({
            "msg_type": "control",
            "steering": str(round(steering, 4)),
            "throttle": str(round(throttle, 4)),
            "brake": str(round(brake, 4)),
        })

    # --------------------------------------------------
    # TELEMETRY SNAPSHOT
    # --------------------------------------------------

    def snapshot(self):
        with self._state_lock:
            telemetry = self.telemetry
            if self._pending_hit is not None and telemetry is not None:
                telemetry = dict(telemetry, hit=self._pending_hit)
                self._pending_hit = None
            return (
                self.sequence,
                self.telemetry_at,
                telemetry,
            )

    # --------------------------------------------------
    # CAMERA CONFIGURATION
    # --------------------------------------------------

    def configure_camera(self):
        if self._camera_configured:
            return

        print("Configuring DonkeyCar camera...")

        self.send({
            "msg_type": "cam_config",
            "img_w": "160",
            "img_h": "120",
            "img_d": "3",
            "img_enc": "JPG",
            "fov": "90",
        })

        self._camera_configured = True

    # --------------------------------------------------
    # TCP RECEIVE LOOP
    # --------------------------------------------------

    def _receive(self):
        try:
            self.sock = socket.create_connection(
                (self.host, self.port),
                timeout=10,
            )

            if self._stop.is_set():
                return
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.sock.settimeout(1.0)
            self.connected = True

            print(
                f"Connected to DonkeyCar simulator "
                f"at {self.host}:{self.port}"
            )

            # Wait for simulator initialization events.
            partial = b""

            while not self._stop.is_set():
                try:
                    chunk = self.sock.recv(262144)

                except socket.timeout:
                    continue

                if not chunk:
                    raise ConnectionError(
                        "Simulator closed connection"
                    )

                partial += chunk

                # Prevent unbounded buffering on malformed input.
                if len(partial) > 16 * 1024 * 1024:
                    raise ConnectionError(
                        "Simulator message buffer exceeded limit"
                    )

                while b"\n" in partial:
                    line, partial = partial.split(b"\n", 1)

                    if not line.strip():
                        continue

                    try:
                        message = json.loads(line)

                        if not isinstance(message, dict):
                            print(
                                "Ignoring non-object simulator message"
                            )
                            continue

                        self._handle(message)

                    except (ValueError, TypeError) as exc:
                        print("Malformed simulator message:", exc)

        except (OSError, ConnectionError) as exc:
            if not self._stop.is_set():
                self.error = str(exc)
                print("Simulator connection error:", exc)

        finally:
            self.connected = False
            self.ready = False

            self.scene_loading = False
            self._scene_names_requested = False
            self._camera_configured = False

            if self.sock is not None:
                try:
                    self.sock.close()
                except OSError:
                    pass

                self.sock = None

            print("Simulator connection ended")

    # --------------------------------------------------
    # HANDLE SIMULATOR EVENTS
    # --------------------------------------------------

    def _handle(self, msg):
        kind = msg.get("msg_type")

        if kind is None:
            print(
                "MESSAGE WITHOUT TYPE:",
                repr(msg)[:500],
            )

        elif kind != "telemetry":
            print("SIM EVENT:", kind)

        # ----------------------------------------------
        # SCENE SELECTION READY
        # ----------------------------------------------

        if kind == "scene_selection_ready":

            if (
                not self.scene_loading
                and not self._scene_names_requested
            ):
                self._scene_names_requested = True

                print("Requesting available scenes...")

                self.send({
                    "msg_type": "get_scene_names"
                })

        # ----------------------------------------------
        # SCENE NAMES
        # ----------------------------------------------

        elif kind == "scene_names":
            names = msg.get("scene_names", [])

            print("Available scenes:", names)

            if self.scene not in names:
                self.error = (
                    f"Requested scene {self.scene!r} "
                    f"unavailable. Available scenes: {names}"
                )
                print(self.error)

            elif not self.scene_loading:
                self.scene_loading = True

                print(f"Loading scene: {self.scene}")

                self.send({
                    "msg_type": "load_scene",
                    "scene_name": self.scene,
                })

        # ----------------------------------------------
        # SCENE LOADED
        # ----------------------------------------------

        elif kind == "scene_loaded":
            print("Scene loaded successfully")

        # ----------------------------------------------
        # CAR LOADED
        # ----------------------------------------------

        elif kind == "car_loaded":
            if not self.ready:
                self.ready = True
                print("Car loaded successfully!")

            self.configure_camera()

        # ----------------------------------------------
        # SIMULATOR REQUESTS CONFIGURATION
        # ----------------------------------------------

        elif kind == "need_car_config":
            print("Simulator requested car configuration")

            self.ready = True
            self.configure_camera()

        # ----------------------------------------------
        # TELEMETRY
        # ----------------------------------------------

        elif kind == "telemetry":
            first_frame = False

            with self._state_lock:
                first_frame = self.sequence == 0

                hit = msg.get("hit")
                if hit is not None and str(hit).strip().lower() not in ("", "none", "null"):
                    self._pending_hit = hit
                self.telemetry = msg
                self.telemetry_at = time.monotonic()
                self.sequence += 1

            if first_frame:
                print("First telemetry frame received!")

        # ----------------------------------------------
        # STARTING LINE
        # ----------------------------------------------

        elif kind == "collision_with_starting_line":
            print("Starting line crossed")

        # ----------------------------------------------
        # KEEPALIVE
        # ----------------------------------------------

        elif kind == "ping":
            pass

        # ----------------------------------------------
        # OTHER EVENTS
        # ----------------------------------------------

        elif kind is not None:
            print("Other simulator event:", kind)

