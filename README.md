# Autonomous Driving with LAYA & CLEF

An experimental autonomous driving project integrating **LAYA** and **CLEF Flash** with the DonkeyCar Unity Simulator.

The project explores using **System One AI decision models** alongside traditional feedback controllers for autonomous vehicle navigation, steering correction, speed regulation, and driving-risk assessment.

Python dependencies are managed using **Astral uv**.

## Demonstrations

### LAYA — Autonomous Driving

![LAYA autonomous driving](videos/laya_donkey_car.gif)

### LAYA — Waveshare Track

![LAYA autonomous driving on Waveshare](videos/laya_donkey_car_waveshare.gif)

[Watch Full LAYA Demonstration](videos/Laya_waveshare.mp4)

### CLEF — Autonomous Driving

![CLEF autonomous driving](videos/clef_donkey_car.gif)

[Watch Full CLEF Demonstration](videos/Clef_waveshare.mp4)

*The GIFs play and loop automatically on GitHub when the image files are committed to the repository.*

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

## AI Models: CLEF and LAYA

This project explores two open-source AI decision-model projects.

| Model | Developer | Repository |
|---|---|---|
| **CLEF** | Cloudflare | [Hugging Face](https://huggingface.co/Cloudflare/clef) |
| **LAYA** | LAYA project contributors | [GitHub](https://github.com/nandhakishorm/laya) |

### What Is a System One Decision Model?

System One refers to fast, intuitive decision-making, inspired by the distinction between two styles of human thinking:

- **System 1:** Fast, automatic, and intuitive decisions.
- **System 2:** Slower, deliberate reasoning involving multiple steps.

In AI, the term *System One decision model* describes an approach that prioritizes direct, structured decisions rather than lengthy natural-language reasoning.

Instead of generating a paragraph explaining what action to take, the model evaluates predefined options and returns a decision.

### Example: Autonomous Driving

Suppose a vehicle reports the following state:

```json
{
  "speed": 1.4,
  "cross_track_error": 0.32,
  "current_steering": -0.15,
  "collision": false
}
```

A System One decision model could evaluate three questions:

| Question | Possible decisions |
|---|---|
| Which direction should the car steer? | Left / Straight / Right |
| How fast should it drive? | Normal / Slow / Stop |
| How risky is the current situation? | Numerical risk score |

The model returns structured decisions that can be interpreted by a conventional controller.

An illustrative response might look like:

```json
{
  "steering": "right",
  "pace": "slow",
  "risk": 0.72
}
```

The feedback controller then determines the actual steering angle and throttle while enforcing safety constraints.

The values above are examples, not measured outputs from a driving experiment.

### System One vs. Traditional Generative LLMs

Traditional large language models generally generate text one token at a time.

System One decision architectures can instead score predefined choices directly, potentially using a single forward pass.

| Feature | Traditional Generative LLM | System One Decision Model |
|---|---|---|
| Primary objective | Generate language | Make structured decisions |
| Output | Natural language or generated JSON | Typed choices and numerical scores |
| Inference | Usually autoregressive | May evaluate choices without autoregressive generation |
| Output length | Variable | Usually fixed or compact |
| Parsing | May require validation | Structured by design |
| Decision latency | Depends on model and token generation | Can be lower for short decision tasks |
| Best suited for | Open-ended reasoning and explanations | Classification, routing, ranking, and decision support |

### Why Can System One Models Be Better?

**1. Lower Inference Latency**

A generative LLM may need to produce multiple output tokens before a decision can be extracted.

A purpose-built decision model can evaluate predefined alternatives directly.

This can reduce output-generation overhead, particularly for short, repeated decisions.

However, actual latency still depends on model size, hardware, input processing, and implementation.

**2. Structured Outputs**

Autonomous control software requires consistent data.

A conventional LLM might produce:

> The vehicle appears to be drifting, so I recommend slowing down and making a small steering adjustment.

A structured decision model can instead return:

```json
{
  "pace": "slow",
  "steering": "right"
}
```

This simplifies integration because the controller receives predefined values instead of interpreting prose.

**3. Multiple Decisions from One Observation**

The same vehicle observation can support several related decisions:

- Steering direction
- Driving pace
- Risk assessment

Typed decision architectures can evaluate these questions without requiring separate conversational prompts and lengthy responses.

**4. Potentially Lower Computational Overhead**

By avoiding autoregressive text generation, a decision model may reduce the computation associated with output generation.

This can be beneficial for repeated decision-making on local hardware.

However, it does not automatically mean lower memory usage or lower total computation than every alternative.

**5. Hybrid AI and Feedback Control**

System One decision models can complement traditional control algorithms instead of replacing them.

For this project:

- The AI model recommends steering direction and driving pace.
- The feedback controller calculates continuous steering and throttle.
- Safety logic limits unsafe or unreliable recommendations.
- Telemetry records the resulting driving behavior.

This architecture allows AI decision-making to be evaluated separately from low-level vehicle control.

### Are System One Models Always Better?

No.

System One models are particularly useful when a task has a limited set of possible decisions and requires repeated, structured evaluations.

Traditional language models remain useful for open-ended reasoning, explanations, planning, and tasks requiring flexible responses.

For autonomous driving, the relevant question is not simply whether a decision model is faster.

The important question is:

**Does using the decision model improve driving performance enough to justify its inference overhead?**

This project investigates that question experimentally.

---

## CLEF — Cloudflare

**[CLEF Model on Hugging Face](https://huggingface.co/Cloudflare/clef)**

CLEF is a decision-model family developed by Cloudflare.

It is designed for structured decision-making, with support for typed outputs rather than relying exclusively on free-form text generation.

The CLEF family includes a smaller Flash variant intended for more efficient inference.

### CLEF in This Project

The project experiments with CLEF Flash through Ollama.

CLEF receives driving observations and provides recommendations related to driving pace and risk.

These recommendations can influence the underlying driving controller while remaining subject to deterministic constraints.

### Why CLEF Flash?

Smaller decision models can be more practical for local inference than larger models, depending on the available hardware.

This project uses a custom `clef-flash-4k` configuration to reduce context-related memory requirements.

The configuration is described in the installation section.

---

## LAYA — System One Decision Engine

**[LAYA GitHub Repository](https://github.com/nandhakishorm/laya)**

LAYA is an open-source decision engine designed for structured, typed decision-making.

It supports decision tasks such as:

- Selecting among predefined choices
- Producing numerical scores
- Evaluating yes/no questions

Unlike traditional autoregressive text generation, its decision-oriented architecture is designed to evaluate predefined outputs directly.

### LAYA in This Project

LAYA processes vehicle observations and produces high-level recommendations about:

| Decision | Possible output |
|---|---|
| Steering | Left / Follow / Right |
| Driving pace | Normal / Slow / Stop |
| Driving risk | Numerical score |

The feedback controller converts these recommendations into bounded steering and throttle adjustments.

LAYA does not directly replace the continuous vehicle controller.

### Asynchronous Inference

LAYA inference runs asynchronously so that the main feedback controller can continue operating while the model evaluates a driving observation.

This prevents the controller from intentionally waiting for every AI recommendation.

However, asynchronous inference does not eliminate model latency. Recommendations can become stale and must be handled accordingly.

---

## Installation & Requirements

### 1. Install Astral uv

**[Official uv Installation Guide](https://docs.astral.sh/uv/getting-started/installation/)**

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

Alternatively:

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

**Windows and macOS**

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

If the project does not define a `dev` dependency group or extra, use `uv sync --python 3.12` instead.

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

The underlying controller continues handling continuous steering and throttle updates. LAYA's steering recommendations are bounded and may be ignored when stale or unreliable.

### CLEF Autonomous Driving

CLEF uses Ollama to run a local decision model.

**[Download Ollama](https://ollama.com/download)**

The CLEF configuration and commands are described below.

---

## CLEF Flash — Memory Configuration

### Why Use `clef-flash-4k`?

This project uses a custom **`clef-flash-4k`** configuration rather than the default `clef-flash` configuration.

The default setup used a 16,384-token context window and encountered GPU out-of-memory errors during local testing.

Reducing the context window to **4,096 tokens** reduced context-related memory requirements.

### 1. Download CLEF Flash

```bash
ollama pull clef-flash
```

This command assumes a compatible `clef-flash` model is available in your Ollama registry.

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

Expected parameter:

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

For project versions supporting CLEF mode:

```bash
uv run python main.py --mode clef --source cte --scene generated_track --hz 10 --duration 300
```

Check supported modes using:

```bash
uv run python main.py --help
```

Some project versions support only `baseline` and `laya`, so verify CLEF integration is available before using this command.

### Memory Considerations

Reducing the context window lowers context-related memory usage, but it does not reduce the model's parameter memory footprint.

On systems with insufficient GPU memory, Ollama may offload some model computation to system RAM, increasing inference latency.

The smaller context configuration is intended to make local execution more practical on memory-constrained hardware.

Actual performance depends on model architecture, quantization, GPU memory, system RAM, and runtime configuration.

On macOS, performance depends on available unified memory, processor architecture, and Ollama compatibility.

---

## Available Simulation Tracks

Example scenes may include:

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

LAYA produces steering, pace, and risk recommendations. CLEF provides pace and risk recommendations.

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

---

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

### Suggested Evaluation Metrics

| Metric | Purpose |
|---|---|
| Average absolute CTE | Measures lane or track deviation |
| Mean vehicle speed | Measures driving pace |
| Collision count | Measures collision frequency |
| Off-track events | Measures track-following failures |
| Track completion | Measures navigation reliability |
| Mean inference latency | Measures AI response time |
| Stale recommendations | Measures practical inference usefulness |

### Research Questions

The project aims to investigate:

1. Can System One models provide useful steering and pace recommendations?
2. Does AI-assisted control improve track-following performance over a baseline controller?
3. How does inference latency affect driving behavior?
4. How do CLEF Flash and LAYA compare under similar simulator conditions?
5. Does the performance improvement, if any, justify the additional computational overhead?

No improvement is assumed without experimental measurements.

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
│   ├── laya_donkey_car.gif
│   ├── laya_donkey_car_waveshare.gif
│   └── clef_donkey_car.gif
└── results/
```

The exact files present may vary depending on the project version.

---

## Limitations

This is an experimental research prototype.

- LAYA and CLEF are general-purpose decision models, not specialized end-to-end driving models.
- Camera road detection depends on track appearance and lighting.
- Simulator CTE provides information unavailable to a camera-only physical vehicle.
- Driving performance depends on controller calibration.
- AI inference latency can affect recommendation freshness.
- The simulator may reset the vehicle after off-track events.
- Model-generated confidence scores may be uncalibrated.
- Faster inference does not necessarily result in better vehicle control.
- Successful inference does not guarantee reliable driving performance.

---

## References

### AI Decision Models

- [CLEF — Cloudflare Hugging Face](https://huggingface.co/Cloudflare/clef)
- [LAYA — GitHub Repository](https://github.com/nandhakishorm/laya)

### Simulator

- [DonkeyCar Simulator Documentation](https://docs.donkeycar.com/guide/deep_learning/simulator/)
- [DonkeyCar Gym GitHub Repository](https://github.com/tawnkramer/gym-donkeycar)
- [DonkeyCar Gym Releases](https://github.com/tawnkramer/gym-donkeycar/releases)

### Development Tools

- [Astral uv Documentation](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com/)
- [Python](https://www.python.org/)

---

## Disclaimer

This project is intended for research, education, and simulation testing only.

The AI decision models and control algorithms have not been validated for use in real vehicles.
