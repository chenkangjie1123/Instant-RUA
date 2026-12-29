"""Run independent, matched LIBERO trials, optionally with an empty online memory."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from .memory import Memory


def summarize(rows):
    """Report all outcomes. Restrict comparative efficiency to shared successes."""
    shared = [row for row in rows if all(s["success"] for s in row.values())]
    result = {"starts": len(rows), "shared_successes": len(shared)}
    for agent in rows[0]:
        failures = [r[agent] for r in rows if not r[agent]["success"]]
        result[agent] = {
            "successes": len(rows) - len(failures),
            "failures": len(failures),
            "failure_seconds": sum(s["seconds"] for s in failures),
            "shared_mean": {
                k: sum(row[agent][k] for row in shared) / len(shared)
                for k in ("seconds", "steps", "calls")
            }
            if shared
            else None,
        }
    if len(rows[0]) == 2 and shared:
        total = {a: sum(row[a]["seconds"] for row in shared) for a in rows[0]}
        result["speedup"] = total["baseline"] / total["instant"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=["direct", "prepared", "online", "baseline"], default="direct"
    )
    parser.add_argument("--task", default="libero_goal_object_t1")
    parser.add_argument(
        "--seeds", type=int, nargs="+", default=[23], help="Visit order for a single task"
    )
    parser.add_argument("--compare", action="store_true", help="Run Fast-RUA on the same starts")
    parser.add_argument(
        "--output", type=Path, required=True, help="A fresh directory for this stream"
    )
    parser.add_argument("--api-base", default="http://127.0.0.1:48710/v1")
    parser.add_argument("--sam3-url", default="http://127.0.0.1:18300")
    parser.add_argument("--model", default="Fast-RUA-27B-RL")
    args = parser.parse_args()
    if args.compare and args.mode not in {"prepared", "online"}:
        parser.error("--compare requires --mode prepared or online")
    if len(set(args.seeds)) != len(args.seeds) or not all(0 <= n < 50 for n in args.seeds):
        parser.error("Supply distinct placements from 0 to 49")
    if args.output.exists():
        parser.error("Use a new output directory to avoid mixing streams")
    try:
        from .controller import Direct, Online, Prepared
        from .libero import check_pair, run
    except ModuleNotFoundError as exc:
        if exc.name == "rua_harness":
            parser.error("Install Fast-RUA and set PYTHONPATH as shown in docs/LIBERO.md")
        raise

    arms = {"direct": Direct, "prepared": Prepared, "online": Online, "baseline": None}
    modes = [args.mode, "baseline"] if args.compare else [args.mode]
    args.output.mkdir(parents=True)
    history = []
    rows = []
    for i, seed in enumerate(args.seeds):
        pair = {}
        # Alternate which controller goes first without changing the online visit order.
        for mode in modes[::-1] if i % 2 else modes:
            memory = None
            load_s = 0.0
            if mode == "online":
                start = perf_counter()
                folder = args.output / "memory"
                memory = Memory.resume(folder) if i else Memory(folder)
                if list(zip(memory.ids, memory.digests)) != history:
                    raise RuntimeError("Online memory differs from earlier verified successes")
                load_s = perf_counter() - start
            name = "baseline" if mode == "baseline" else "instant"
            score = run(
                args.task,
                seed,
                args.output / mode,
                controller=arms[mode],
                memory=memory,
                episode_id=i,
                memory_load_s=load_s,
                api_base=args.api_base,
                sam3_url=args.sam3_url,
                model=args.model,
            )
            if score["stored"]:
                history.append((i, memory.digests[-1]))
            pair[name] = score
            print(
                f"{seed} {mode} {score['end']}   success={score['success']}   "
                f"{score['steps']} steps   {score['calls']} calls   {score['seconds']:.2f} s",
                flush=True,
            )
        if args.compare:
            check_pair(pair["baseline"], pair["instant"])
        rows.append(pair)
    report = {"mode": args.mode, "task": args.task, "seeds": args.seeds, **summarize(rows)}
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
