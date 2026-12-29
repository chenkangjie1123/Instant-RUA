# Recompute the paper results

From the repository root, run `python metrics/reproduce.py`. It uses only the Python standard library. The script summarizes recorded trials offline. It never launches a simulator or queries a model.

Each row of [starts.csv](starts.csv) contains three runs from one matched initial state. We verified the reset state, raw and encoded front and wrist views, instruction, prompt and action budget across controllers before removing identifiers. The 368 prepared starts and 144 online starts are separate experiments.

- `fast` denotes autoregressive Fast-RUA. `star` denotes Fast-RUA with DFlash2 and within-episode prefix caching. `ours` denotes Instant-RUA using the same service as `star` when needed.
- `suite` maps 1–6 to LIBERO, LIBERO-PRO, LIBERO-90, robosuite, MimicGen and Meta-World, respectively. `budget` is the robot action limit.
- `visit=0` denotes the prepared setting. The `placement` column records only the standard LIBERO and LIBERO-PRO splits, with zero elsewhere. Forty standard LIBERO starts at placement 22 appeared in earlier local runs. **Omit 22** drops that placement in both suites. **Confirmation** restricts these suites to placements 23–24.
- Online, each `stream` starts empty and retains its own successful programs across six visits. First visits count towards the totals.
- The five fields for each agent record simulator success (`ok`), wall time (`seconds`), robot actions (`steps`), model calls (`calls`) and time spent on those calls (`request_s`).

**Success rate** counts every start. **Cost** divides total wall time, including failures, by successes. **Speed** divides the reference's summed wall time by Instant-RUA's on starts both solved. Prepared comparisons use 304 shared successes against Fast-RUA and 301 against Fast-RUA*. The three-way means use the 299 starts all three solved. Online, all three comparisons use the same 137 successes.

The trials used Fast-RUA-27B-RL with greedy BF16 decoding on ZW810E accelerators and unpaced CPU simulation. The clock covers reset, observations, execution, model requests, recovery and recording, including online memory access. It excludes service startup, shared warm-up and offline preparation. No controller received a demonstration video.
