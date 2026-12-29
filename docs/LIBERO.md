# Live LIBERO evaluation

Use Linux, Python 3.11 and an EGL-capable NVIDIA driver for the default renderer. A CPU-only host can instead use OSMesa with a compatible MuJoCo build. Keep the simulator, SAM3 and vLLM in their own environments. Run these commands from the Instant-RUA checkout with its Python environment active.

## 1. Install the harness and simulator

```bash
export FAST_RUA="$PWD/../Fast-RUA"
git clone https://github.com/roboterax/Fast-RUA.git "$FAST_RUA"
git -C "$FAST_RUA" checkout --detach 5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1
python -m pip install numpy==1.26.4 opencv-python-headless==4.11.0.86 httpx==0.28.1 pillow==13.0.0
bash "$FAST_RUA/harness/scripts/setup/setup_libero.sh"

export PYTHONPATH="$FAST_RUA/harness/src:${PYTHONPATH:-}"
export RUA_HARNESS_LIBERO_PYTHON="$FAST_RUA/harness/.venvs/bench-libero/bin/python"
export RUA_HARNESS_LIBERO_ENV="$FAST_RUA/harness/.bench-data/libero-pro/env.sh"
python -m unittest discover -s tests -p test_libero.py -v
```

The installer pins both LIBERO and LIBERO-PRO and downloads the simulation assets. The test exercises the harness with simulated service responses and requires no model weights. Keep the entire Fast-RUA checkout for the prompt files.

## 2. Execute the bowl example

Use the default EGL renderer for the GPU run.

```bash
python -m instant_rua.evaluate --mode direct --output outputs/bowl
```

The prepared policy runs in the real simulator. It stops at the first need for language assistance. No remote service is contacted. On the paper layout (`libero_goal_object_t1`, seed 23), the recorded controller selected the shortened top-down transfer and succeeded in 117 steps. A different renderer or physics version may change the outcome. This diagnostic mode has no recovery via Fast-RUA and should be excluded from comparisons.

<details>
<summary>Optional OSMesa renderer for hosts without NVIDIA EGL</summary>

On a CPU-only Linux host with OSMesa installed and available to the simulator, change the generated simulator environment before execution.

```bash
sed -e 's/MUJOCO_GL=egl/MUJOCO_GL=osmesa/' -e 's/PYOPENGL_PLATFORM=egl/PYOPENGL_PLATFORM=osmesa/' \
  "$RUA_HARNESS_LIBERO_ENV" > .venv/libero-cpu.sh
export RUA_HARNESS_LIBERO_ENV="$PWD/.venv/libero-cpu.sh"
```

Run the direct command above after exporting the new environment.

</details>

## 3. Start the services for full episodes

If the services are already running, skip to the next section. Follow the pinned [Fast-RUA installation guide](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/docs/getting_started/installation.md) for a vLLM environment and [SAM3](https://github.com/facebookresearch/sam3) for its own environment. Download [Fast-RUA-27B-RL](https://huggingface.co/Haodong082399/Fast-RUA-27B-RL) and [sam3.pt](https://huggingface.co/facebook/sam3) under their respective licenses. The example uses two GPUs for inference and one for SAM3. Adjust the device IDs and paths to your machine.

```bash
# In a separate terminal, from the Fast-RUA checkout
SAM3_PYTHON=/path/to/sam3/bin/python SAM3_CHECKPOINT_PATH=/path/to/sam3.pt \
  bash harness/scripts/sam3_service.sh start 2 18300

CUDA_VISIBLE_DEVICES=0,1 MODEL_PATH=/path/to/Fast-RUA-27B-RL \
  PYTHON_BIN=/path/to/vllm/bin/python SERVED_NAME=Fast-RUA-27B-RL \
  PORT=48710 SPEC_METHOD=none TEMPERATURE=0 TOP_P=1 \
  bash serving/serve_vllm.sh --no-enable-prefix-caching
```

This serves the autoregressive reference directly on the local chat-completions endpoint. For Fast-RUA★, change `SPEC_METHOD=none` to `SPEC_METHOD=dflash DRAFT_MODEL=/path/to/Qwen3.8-27B-DFlash2`, remove `--no-enable-prefix-caching` and use a vLLM build with [DFlash2](https://huggingface.co/z-lab/Qwen3.8-27B-DFlash2) support. Use the same backend for both arms of each comparison. The public vLLM server can share prefixes across episodes. Its default cache scope differs from the paper. Isolate or reset the cache between trials when measuring latency. The CLI does not manage a shared server.

## 4. Compare against Fast-RUA

In the original Instant-RUA terminal, check both services and run a matched pair or an ordered stream.

```bash
curl -fsS http://127.0.0.1:18300/health
curl -fsS http://127.0.0.1:48710/v1/models

python -m instant_rua.evaluate --mode prepared --task libero_goal_object_t1 \
  --seeds 23 24 --compare --output outputs/prepared

python -m instant_rua.evaluate --mode online --task libero_object_t1 \
  --seeds 4 6 7 8 3 5 --compare --output outputs/online
```

Choose distinct placements in the range 0–49 to prevent wraparound to an earlier start. Each invocation uses a fresh directory. `--compare` runs the original Fast-RUA episode on the same task, model endpoint, placements and budget. The order alternates between visits. Use `--mode baseline` without `--compare` for Fast-RUA alone. Change endpoints with `--api-base` and `--sam3-url`. If required, set `INSTANT_RUA_API_KEY` only for a trusted server.

The online stream begins empty. It saves only its own successful, compilable traces. When a transfer fails, the agent keeps the current scene and the actions already spent. Results include the first visit, observation processing, memory access, recovery and execution. Each episode has a 60-turn limit, a 1,800-second limit and the upstream task's step budget.

### Outputs and timing

- `summary.json` counts successes and failures. It gives mean wall time, robot steps and language calls on shared successes. A speedup requires at least one shared success.
- Per-episode `score.json` records outcomes and camera fingerprints. `route.json` records the decision before any fallback. The harness also writes full local traces. Keep the output directory private.
- The pairing check compares task, placement, initial state index, budget, model, prompt, and both raw and encoded camera views. A mismatch stops the comparison.
- [placements.csv](placements.csv) contains the 64 prepared tasks and 24 ordered online streams. Each row supplies one task and its sequence of seeds. Use a separate output directory for each row. Do not reuse an online memory across tasks or repeated evaluations.

The paper used greedy BF16 Fast-RUA-27B-RL, warmed CPU simulation and ZW810E accelerators. The CLI starts a simulator per episode and uses the selected service for both methods. Server startup, hardware, cache scope and episode ordering affect timing. For the reported comparisons with both decoding setups, use [the recorded results](../metrics/README.md).

## GPU release check

We ran the [released controller](https://github.com/chenkangjie1123/Instant-RUA/tree/2411d7728a0bc243f8bbc6deacd6ff29a7c92de7) and the unmodified Fast-RUA harness on two layouts of *Put the bowl on the stove* in LIBERO-PRO. Both received the same instruction, camera views and initial state, with no demonstration video. Each attempt had a budget of 300 robot steps, 60 model turns and 1,800 seconds.

| Layout | Fast-RUA → Instant-RUA | Time (s) | Steps | LM calls | Speedup |
| --- | :---: | :---: | :---: | :---: | :---: |
| 23 | Both solved | 159.01 → 24.40 | 130 → 117 | 6 → 0 | 6.52× |
| 24 | Both solved | 165.59 → 31.67 | 115 → 111 | 6 → 0 | 5.23× |
| Mean | 2/2 → 2/2 | 162.30 → 28.03 | 122.5 → 114 | 6 → 0 | **5.79×** |

The two layouts ran concurrently on four shared NVIDIA L20C devices. Each pair used its own Fast-RUA-27B-RL and SAM3 services, NVIDIA EGL and the same greedy BF16 decoder. This check used Transformers 5.10.4 with SDPA and no prefix reuse. The setup above uses vLLM for serving. Instant-RUA ran first for both layouts. Elapsed time includes simulator startup, observations, control, logging and shutdown. It excludes service launch and warm-up. There were no failures. These two checks are separate from [the paper benchmarks](../metrics/README.md).
