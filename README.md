# DonkeyCar Unity with LAYA and CLEF

## Demo
## LAYA Driving

![LAYA autonomous driving](videos/laya_donkey_car.gif)

![LAYA autonomous driving](videos/laya_donkey_car_waveshare.gif)

## CLEF Driving

![CLEF autonomous driving](videos/clef_donkey_car.gif)


## Run LAYA on Windows

Open PowerShell. The following commands use the local simulator and the Python version recorded for the project. Start Unity only once and run one driving client at a time.

```powershell
cd C:\Users\aarya\PycharmProjects\clef_donkey_uv
$env:Path = "$HOME\.local\bin;$env:Path"
uv sync --locked --python 3.12 --extra dev
uv run python -m pytest -q
Start-Process ..\DonkeySimWin\donkey_sim.exe -ArgumentList '-port','9091'
uv run python main.py --mode laya --source cte --scene generated_track --hz 10 --duration 90
```

The client connects to 127.0.0.1 on TCP port 9091. For a headless run add '-batchmode' to the simulator arguments. LAYA loads the convaiinnovations/laya typed-decisions checkpoint in the background. The first load needs the model files. Once cached, set $env:HF_HUB_OFFLINE = '1' to run offline. Ctrl+C ends the run. Each run writes a timestamped CSV under results.

## Configure CLEF with Ollama

Start the local Ollama service. Both aliases below were present on this machine and reported num_ctx 4096. The live CLEF comparison used the Flash alias.

| Ollama alias | Parent | Size | Quantization |
|---|---|---:|---|
| clef-flash-4k | clef-flash:latest | 9.1B | Q8_0 |
| clef-4k | clef:latest | 27B | Q4_K_M |

```powershell
ollama list
ollama show clef-flash-4k --modelfile
ollama show clef-4k --modelfile
$env:TYPESAFE_BASE_URL = 'http://localhost:11434'
$env:TYPESAFE_API_KEY = 'ollama'
$env:TYPESAFE_DEFAULT_MODEL = 'clef-flash-4k'
uv run python main.py --mode clef --source cte --scene generated_track --hz 10 --duration 30
```

To select the larger model, set TYPESAFE_DEFAULT_MODEL to clef-4k and repeat the command. If an alias is missing and its parent is installed, create a Modelfile containing the following two lines. Run `ollama create clef-flash-4k -f Modelfile`. For the larger configuration substitute clef:latest as the parent and clef-4k as the alias.

```text
FROM clef-flash:latest
PARAMETER num_ctx 4096
```

## Compare driving modes

```powershell
foreach ($mode in 'baseline','laya','clef') {
    uv run python main.py --mode $mode --source cte --scene generated_track --hz 10 --duration 30
}
```

Start each trial from the same spawn point. CTE measures lateral displacement from the track. On generated_track, positive steering increased CTE in a controlled test. The controller opposes displacement and uses its rate of change to damp heading errors. The target speed is 0.55 simulator speed units. Camera-only driving is available with --source vision and depends on road color and lighting.

All modes share collision braking, off-track braking and a stale-telemetry watchdog. A position jump or telemetry gap clears steering history. CLEF advises pace. LAYA can also apply a small steering adjustment when confidence reaches 0.55. The controller ignores advice older than 0.8 seconds or more than 16 telemetry frames behind.

For each CSV, compare mean absolute cte, maximum absolute cte, speed, status and active_node. Changes in episode_start flag controller history invalidation. A populated advice column identifies a frame with fresh advice. A latency value alone only shows that inference completed.

| Live 30-second run | Mean absolute CTE | Peak absolute CTE | Frames with fresh advice |
|---|---:|---:|---:|
| Baseline | 0.428 | 1.453 | 0/300 |
| LAYA | 0.429 | 1.460 | 62/300 |
| CLEF Flash 4K | 0.431 | 1.489 | 0/300 |

All three trials reached node 61 with every recorded frame in driving status. CLEF completed inference, but its replies exceeded the freshness window. These single runs establish operation on this setup. More trials are needed to rank the advisors.

## Simulation Demonstrations

### LAYA — Waveshare Track
[Watch LAYA Driving](videos/Laya_waveshare.mp4)

### CLEF — Waveshare Track
[Watch CLEF Driving](videos/Clef_waveshare.mp4)
