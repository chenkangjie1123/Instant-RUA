"""Recompute the main paper results from matched episode records."""

import csv
from math import fsum
from pathlib import Path

SUITES = ("LIBERO", "LIBERO-PRO", "LIBERO-90", "robosuite", "MimicGen", "Meta-World")
AGENTS = {"fast": "Fast-RUA", "star": "Fast-RUA*", "ours": "Instant-RUA"}


def total(rows, agent, field):
    return fsum(r[f"{agent}_{field}"] for r in rows)


def cost(rows, agent):
    return total(rows, agent, "seconds") / total(rows, agent, "ok")


def report(name, rows):
    shared = [r for r in rows if all(r[f"{a}_ok"] for a in AGENTS)]
    print(f"\n{name}   {len(rows)} starts, {len(shared)} solved by all three")
    print("                    All attempts                           Three-way successes")
    print("Agent           Solved   Rate  Failed  Fail(s)   Cost(s)   Wall(s)   Steps   Calls")
    for a, label in AGENTS.items():
        solved = int(total(rows, a, "ok"))
        failed = total([r for r in rows if not r[f"{a}_ok"]], a, "seconds")
        means = [total(shared, a, k) / len(shared) for k in ("seconds", "steps", "calls")]
        print(
            f"{label:<16}{solved:>6} {solved / len(rows):6.1%} {len(rows) - solved:7}"
            f" {failed:8.1f} {cost(rows, a):8.2f}  " + "".join(f"{x:8.2f}" for x in means)
        )


def compare(name, rows, ref):
    # Each reference has its own set of shared successes.
    both = [r for r in rows if r[f"{ref}_ok"] and r["ours_ok"]]
    ref_s = total(both, ref, "seconds")
    ours_s = total(both, "ours", "seconds")
    cost_ratio = cost(rows, ref) / cost(rows, "ours")
    print(
        f"{name:<16}{AGENTS[ref]:<12}{len(both):>4} {ref_s / ours_s:7.2f}x {cost_ratio:6.2f}x",
        end="",
    )
    for field in ("seconds", "steps", "calls"):
        for agent in (ref, "ours"):
            print(f" {total(both, agent, field) / len(both):7.2f}", end="")
    print()


def main():
    with Path(__file__).with_name("starts.csv").open(newline="") as f:
        rows = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]
    prepared = [r for r in rows if not r["visit"]]
    online = [r for r in rows if r["visit"]]
    if len(prepared) != 368 or len(online) != 144:
        raise ValueError("Expected 368 prepared starts and 144 online starts")

    report("Prepared", prepared)
    report("Online (including first visits)", online)
    print("\nSpeed uses pairwise successes (N). Cost includes failures.")
    print("Wall time, steps and calls use N and list the reference first, then Instant-RUA.")
    print(
        "Setting         Reference      N   Speed    Cost     Wall time (s)       Steps           Calls"
    )
    for name, group in (("Prepared", prepared), ("Online", online)):
        print()
        for ref in ("fast", "star"):
            compare(name, group, ref)
        for i, suite in enumerate(SUITES, 1):
            subset = [r for r in group if r["suite"] == i]
            if subset:
                compare(suite, subset, "star")
    print()
    compare("Omit 22", [r for r in prepared if r["placement"] != 22], "star")
    compare("Confirmation", [r for r in prepared if r["placement"] in (23, 24)], "star")
    compare("First visits", [r for r in online if r["visit"] == 1], "star")
    compare("Return visits", [r for r in online if r["visit"] > 1], "star")


if __name__ == "__main__":
    main()
