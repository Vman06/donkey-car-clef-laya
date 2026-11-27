# Autonomous Driving with LAYA & CLEF

An experimental autonomous driving project integrating **LAYA** and **CLEF Flash** with the DonkeyCar Unity Simulator.

The project explores using AI decision models alongside traditional feedback controllers for autonomous vehicle navigation, steering correction, speed regulation, and driving-risk assessment.

Python dependencies are managed using **Astral uv**.

## Demonstrations

### LAYA — Waveshare Track

![LAYA autonomous driving](videos/laya_donkey_car.gif)

![LAYA autonomous driving](videos/laya_donkey_car_waveshare.gif)

[Watch Full LAYA Demonstration](videos/Laya_waveshare.mp4)

### CLEF — Waveshare Track

![CLEF autonomous driving](videos/clef_donkey_car.gif)

[Watch Full CLEF Demonstration](videos/Clef_waveshare.mp4)

*The GIFs play automatically when viewing the README on GitHub, provided the converted GIF files have been committed.*

---

## Project Overview

The autonomous driving system combines:

- **DonkeyCar Unity Simulator** — Provides a simulated driving environment, camera images, vehicle speed, and cross-track error (CTE).
- **LAYA** — Makes typed decisions about steering corrections, driving pace, and risk.
- **CLEF Flash** — Provides asynchronous driving-risk assessments and speed recommendations through Ollama.
- **Feedback Controller** — Calculates continuous steering and throttle commands from the available observations.
- **Safety Controller** — Applies collision checks, steering limits, and off-track protection.
- **Telemetry Logging** — Records driving behavior for evaluation and comparison.

### System Architecture

```text
DonkeyCar Unity Simulator
          |
          v
    TCP Connection
          |
          v
    Sensor Telemetry
    - Camera images
    - Vehicle speed
    - Cross-track error
    - Collision status
          |
          v
    Sensor Processing
          |
          v
    Driving Controller
          |
          +------------------+
          |                  |
          v                  v
    Feedback Control    AI Decision Model
                        LAYA / CLEF
          |                  |
          +------------------+
          |
          v
    Safety Validation
          |
          v
   Steering / Throttle
          |
          v
    Unity Simulator
```

AI recommendations are advisory and subject to deterministic safety constraints.

---

## Installation & Requirements

### 1. Install Astral uv

[Official uv Installation Guide](https://docs.astral.sh/uv/getting-started/installation/)

**Windows — PowerShell**

```powershell
winget install --id astral-sh.uv -e
```

Alternatively:

```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

**macOS — Terminal**

Using Homebrew:

```bash
brew install uv
```

Or the official installer:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Verify installation:

```bash
uv --version
```

### 2. Download DonkeyCar Unity Simulator

**[Download DonkeyCar Simulator — GitHub Releases](https://github.com/tawnkramer/gym-donkeycar/releases)**

**[Official DonkeyCar Simulator Documentation](https://docs.donkeycar.com/guide/deep_learning/simulator/)**

**Windows**

1. Download the compatible Windows simulator release.
2. Extract the archive.
3. Launch the Unity simulator executable.

**macOS**

1. Download a compatible macOS simulator release, if available.
2. Extract the archive.
3. Launch the simulator application.
4. If macOS blocks the application, review its permissions under System Settings → Privacy & Security.

macOS compatibility depends on the simulator release and processor architecture.

The Python client connects to the simulator using TCP, typically at:

```text
127.0.0.1:9091
```

### 3. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
cd YOUR_REPOSITORY
```

Replace the placeholder with your actual GitHub repository URL.

### 4. Install Python Dependencies

The project uses Python 3.12.

**Windows and macOS**

```bash
uv python install 3.12
uv sync --python 3.12
uv sync --extra dev
```

Install LAYA if it is not already declared in the project dependencies:

```bash
uv add laya
```

Verify the environment:

```bash
uv run python --version
```

---

## Running the Simulator

Launch DonkeyCar Unity before executing the Python commands.

### Baseline Controller

Runs the deterministic driving controller without AI recommendations.

```bash
uv run python main.py --mode baseline --source cte --scene generated_track --hz 10 --duration 300
```

### LAYA Autonomous Driving

Runs the simulator with asynchronous LAYA decision-making.

```bash
uv run python main.py --mode laya --source cte --scene generated_track --hz 10 --duration 300
```

The first run may download and initialize the LAYA checkpoint.

LAYA evaluates:

| Decision | Outputs |
|---|---|
| Steering | Left / Follow / Right |
| Driving pace | Normal / Slow / Stop |
| Driving risk | Numerical score |

The underlying controller continues handling continuous steering and throttle updates. LAYA's steering recommendations are bounded and may be ignored when stale or unreliable.

### CLEF Autonomous Driving

CLEF uses Ollama to run a local decision model.

**[Download Ollama](https://ollama.com/download)**

The CLEF configuration and commands are described below.

---

## CLEF Flash — Memory Configuration

### Why use `clef-flash-4k`?

This project uses a custom **`clef-flash-4k`** configuration rather than the default `clef-flash` model.

The default configuration uses a 16,384-token context window, which caused GPU out-of-memory errors during testing on an NVIDIA RTX 4070 Ti with 12 GB VRAM.

Reducing the context to **4,096 tokens** allowed the model to initialize successfully.

### 1. Download CLEF Flash

```bash
ollama pull clef-flash
```

### 2. Create a Custom Model

Create a file named `Modelfile`:

```dockerfile
FROM clef-flash
PARAMETER num_ctx 4096
```

### 3. Build the Modified Model

```bash
ollama create clef-flash-4k -f Modelfile
```

### 4. Verify Configuration

```bash
ollama show clef-flash-4k --parameters
```

Expected output:

```text
num_ctx                        4096
```

### 5. Configure Ollama for TypeSafe

**Windows — PowerShell**

```powershell
$env:TYPESAFE_BASE_URL = "http://localhost:11434"
$env:TYPESAFE_API_KEY = "ollama"
$env:TYPESAFE_DEFAULT_MODEL = "clef-flash-4k"
```

**macOS — Terminal**

```bash
export TYPESAFE_BASE_URL=http://localhost:11434
export TYPESAFE_API_KEY=ollama
export TYPESAFE_DEFAULT_MODEL=clef-flash-4k
```

### 6. Run CLEF

For versions of the project that support CLEF mode:

```bash
uv run python main.py --mode clef --source cte --scene generated_track --hz 10 --duration 300
```

Check the supported modes using:

```bash
uv run python main.py --help
```

Some LAYA-only versions support `baseline` and `laya` but do not expose `clef` mode.

### Memory Considerations

Reducing the context window lowers context-related memory requirements but does not reduce the model's parameter memory footprint.

On systems with insufficient VRAM, Ollama may partially offload model computation to system RAM, increasing inference latency.

**Tested configuration:**

- GPU: NVIDIA RTX 4070 Ti
- VRAM: 12 GB
- CLEF model: `clef-flash-4k`
- Context window: 4,096 tokens

The configuration successfully initialized and produced CLEF predictions on this hardware. This does not guarantee the same performance on other machines.

On macOS, performance depends on available unified memory, processor architecture, and Ollama compatibility.

---

## Available Simulation Tracks

Example scenes reported by the Unity simulator include:

| Scene | Identifier |
|---|---|
| Generated Track | `generated_track` |
| Generated Road | `generated_road` |
| Waveshare | `waveshare` |
| Warehouse | `warehouse` |
| SparkFun AVC | `sparkfun_avc` |
| Mini Monaco | `mini_monaco` |
| Mountain Track | `mountain_track` |

For example, to test LAYA on the Waveshare track:

```bash
uv run python main.py --mode laya --source cte --scene waveshare --hz 10 --duration 300
```

Track availability depends on the simulator release.

---

## Command-Line Arguments

| Argument | Description |
|---|---|
| `--mode` | Selects baseline, LAYA, or CLEF when supported |
| `--source cte` | Uses simulator cross-track error |
| `--source vision` | Uses camera-based road detection |
| `--scene` | Chooses the Unity track |
| `--hz` | Sets controller update frequency |
| `--duration` | Sets simulation duration in seconds |
| `--host` | Simulator host address |
| `--port` | Simulator TCP port |
| `--log-dir` | Output directory for telemetry logs |

### Example: Five-Minute LAYA Test

```bash
uv run python main.py --mode laya --source cte --scene waveshare --hz 10 --duration 300
```

---

## Driving and Safety

### Cross-Track Error

Cross-track error (CTE) measures the car's lateral displacement from the track reference path.

The feedback controller uses CTE to calculate steering corrections.

### Steering Control

The deterministic controller may use:

- Proportional feedback
- Derivative feedback
- Error smoothing
- Steering rate limits
- Steering saturation limits

These methods help reduce abrupt steering changes.

### AI Decision-Making

LAYA produces steering and pace recommendations. CLEF provides pace and risk recommendations.

The models do not replace the low-level driving controller.

### Safety Measures

The project incorporates:

- Collision detection
- Off-track protection
- Throttle limits
- Steering constraints
- Stale-advice rejection
- Conservative fallback behavior

These controls are intended for simulation experimentation and do not establish real-world vehicle safety.

---

## Testing

Run the unit tests using uv:

```bash
uv run python -m pytest
```

The tests check selected driving-controller functionality.

Passing unit tests does not guarantee successful autonomous track completion.

## Telemetry and Benchmarking

Simulation results are saved to the `results/` directory as CSV files.

Example:

```text
results/
├── baseline_YYYYMMDD_HHMMSS.csv
├── laya_YYYYMMDD_HHMMSS.csv
└── clef_YYYYMMDD_HHMMSS.csv
```

Recorded fields may include:

- Vehicle speed
- Cross-track error
- Steering and throttle
- Collision events
- Controller status
- AI recommendations
- AI inference latency
- Inference errors

For meaningful comparisons, test baseline, LAYA, and CLEF under equivalent simulator conditions.

Useful evaluation metrics include average absolute CTE, off-track events, track progress, mean speed, and inference latency.

---

## Project Structure

```text
.
├── main.py
├── driving.py
├── sim_protocol.py
├── laya_advisor.py
├── clef_advisor.py
├── pyproject.toml
├── uv.lock
├── README.md
├── tests/
├── videos/
│   ├── Laya_waveshare.mp4
│   ├── Clef_waveshare.mp4
│   ├── Laya_waveshare.gif
│   └── Clef_waveshare.gif
└── results/
```

The exact files present may vary depending on the project version. The GIF files must be generated separately if they have not already been added.

---

## Limitations

This is an experimental research prototype.

- LAYA and CLEF are general-purpose decision models, not specialized end-to-end driving models.
- Camera road detection depends on track appearance and lighting.
- Simulator CTE provides information unavailable to a camera-only physical vehicle.
- Driving performance depends on controller calibration.
- AI inference latency can affect recommendation freshness.
- The simulator may reset the vehicle after off-track events.
- Successful inference does not guarantee reliable driving performance.

## References

- [LAYA GitHub Repository](https://github.com/nandhakishorm/laya)
- [DonkeyCar Simulator Documentation](https://docs.donkeycar.com/guide/deep_learning/simulator/)
- [DonkeyCar Gym Releases](https://github.com/tawnkramer/gym-donkeycar/releases)
- [Astral uv Documentation](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com/)

---

## Disclaimer

This project is intended for research, education, and simulation testing only. The control algorithms have not been validated for use in real vehicles.
