"""Run one LIBERO or LIBERO-PRO trial with the original Fast-RUA harness."""

import json
import os
import shutil
import sys
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from rua_harness.benches.libero.protocol import INIT_STATES, official_steps
from rua_harness.benches.libero.session import LiberoSession
from rua_harness.runtime.episode import Episode, Settings


class CheckedSession(LiberoSession):
    def _scene(self, settings):
        scene = super()._scene(settings)
        if settings.sam3_url and scene is None:
            raise RuntimeError("SAM3 unavailable. Check the service before running a comparison.")
        return scene


class LocalSettings(Settings):
    def api_key(self):
        # Keep unrelated credentials out of the self-hosted model server.
        return os.environ.get("INSTANT_RUA_API_KEY", "local-eval")


def check_pair(a, b):
    """Fail closed before comparing two episodes, including both camera inputs."""
    for key in (
        "task",
        "seed",
        "init_state",
        "budget",
        "model",
        "initial_views",
        "pictures",
        "prompt_sha",
    ):
        if a[key] != b[key]:
            raise ValueError(f"Unmatched episodes: {key} differs")


def run(
    task,
    seed,
    output,
    *,
    controller=None,
    memory=None,
    episode_id=0,
    memory_load_s=0.0,
    api_base="http://127.0.0.1:48710/v1",
    model="Fast-RUA-27B-RL",
    sam3_url="http://127.0.0.1:18300",
    sim_python=None,
    sim_env=None,
    sim_socket=None,
):
    """Use the upstream Episode for the baseline. Only the online arm gets memory."""
    if not 0 <= seed < INIT_STATES:
        raise ValueError(f"Use a placement between 0 and {INIT_STATES - 1}")
    if memory is not None and controller is None:
        raise ValueError("The Fast-RUA baseline does not take memory")
    if getattr(controller, "direct_only", False):
        sam3_url = ""
    elif not sam3_url:
        raise ValueError("Provide a SAM3 endpoint for language fallback")
    if memory_load_s < 0:
        raise ValueError("Negative memory load time")

    start = perf_counter()
    python = sim_python or os.getenv("RUA_HARNESS_LIBERO_PYTHON", sys.executable)
    python = shutil.which(os.path.expanduser(python))
    if python is None and not sim_socket:
        raise FileNotFoundError("Check RUA_HARNESS_LIBERO_PYTHON")
    env_file = sim_env or os.getenv("RUA_HARNESS_LIBERO_ENV")
    session = CheckedSession(
        {"task_name": task, "eval_seed": seed},
        python=os.path.abspath(python or sys.executable),  # Preserve the venv symlink.
        env_file=os.path.expanduser(env_file) if env_file else None,
        profile="libero",
    )
    session.sim_socket = sim_socket
    settings = LocalSettings(
        api_base=api_base,
        api_key_file="",
        model=model,
        reasoning_effort="",
        skills=False,
        ladder=False,
        stream=False,
        responses=False,
        depth=True,
        max_turns=60,
        budget_s=1800,
        images_max=20,
        images_low=14,
        sam3_url=sam3_url,
    )
    episode = (controller or Episode)(session, settings, Path(output))
    if memory is not None:
        episode.memory = memory
    episode.run()
    seconds = perf_counter() - start + memory_load_s
    folder = episode.rec.dir
    result = json.loads((folder / "result.json").read_text())
    if result["errors"] or result["end"] in {"unknown", "error", "gateway_error"}:
        raise RuntimeError(f"Episode error, inspect {folder / 'result.json'}: {result['errors']}")

    success, steps, budget = result["success"], result["step"], result["step_limit"]
    if (
        success != result["verdict"]["success"]
        or (result["task"], result["seed"]) != (task, seed)
        or result["init_state"] != seed
        or budget != official_steps(task)
        or not 0 <= steps <= budget
    ):
        raise RuntimeError(f"Inconsistent simulator result in {folder}")

    # Charge successful online trials for reading and compiling their own tool calls.
    before_write = perf_counter()
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    stored = False
    if memory is not None and success:
        stored = memory.add(result["instruction"], episode_id, events, steps, episode.obs)
        seconds += perf_counter() - before_write

    cameras = ("agentview", "wrist")
    score = {
        "task": task,
        "seed": seed,
        "init_state": result["init_state"],
        "model": model,
        "budget": budget,
        "success": success,
        "steps": steps,
        "calls": result["turns"],
        "seconds": seconds,
        "request_s": sum(e["seconds"] for e in events if e["kind"] == "request"),
        "initial_views": {c: sha256(session.first[c].tobytes()).hexdigest() for c in cameras},
        "pictures": {
            c: sha256(next((folder / "pictures").glob(f"*_start_{c}.jpg")).read_bytes()).hexdigest()
            for c in cameras
        },
        "prompt_sha": sha256((folder / "prompt.md").read_bytes()).hexdigest(),
        "stored": stored,
        "end": result["end"],
        "record": folder.name,
    }
    if hasattr(episode, "trace"):
        score.update(route=episode.trace["route"], parent=episode.trace.get("parent"))
    episode.rec.write_json("score.json", score)
    return score
