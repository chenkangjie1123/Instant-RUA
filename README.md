<div align="left">

<h3><strong>Instant-RUA</strong> &nbsp; <small>Less Reasoning through Skill and Program Reuse</small></h3>

<sub>
<strong><a href="https://github.com/chenkangjie1123">Kangjie Chen</a></strong><sup>1*</sup>,&nbsp; <strong>Xiangyu Li</strong><sup>1*</sup>,&nbsp; <strong>Boyi Sun</strong><sup>2</sup>,&nbsp; <strong>Wenxuan Zeng</strong><sup>3</sup>,&nbsp; <strong>Choo Sin Wai</strong><sup>3</sup>,&nbsp; <strong>Dake Zhong</strong><sup>3</sup>,&nbsp; <strong>Puyi Wang</strong><sup>4</sup>,&nbsp; <strong>Jinlong Wang</strong><sup>5</sup>,&nbsp; <strong>Dongbin Zhang</strong><sup>1</sup>,&nbsp; <strong>Yu Zhang</strong><sup>1</sup>,&nbsp; <strong>Xianming Liu</strong><sup>1</sup>,&nbsp; <strong>Boyang Wang</strong><sup>1&dagger;</sup>
</sub>

<sub><strong><sup>1</sup> XPENG &nbsp; <sup>2</sup> UCAS &nbsp; <sup>3</sup> Tsinghua University &nbsp; <sup>4</sup> CUHK &nbsp; <sup>5</sup> Peking University</strong></sub><br>
<sub>* Equal contribution &nbsp; &dagger; Corresponding author</sub>

[![CPU example](https://img.shields.io/badge/Quickstart-CPU-385d6e?style=flat-square)](#quick-start)
[![Simulation](https://img.shields.io/badge/Simulation-LIBERO-385d6e?style=flat-square)](docs/LIBERO.md)
[![Experiments](https://img.shields.io/badge/Results-Reproduce-385d6e?style=flat-square)](metrics/README.md)
[![License](https://img.shields.io/badge/License-Apache--2.0-385d6e?style=flat-square)](LICENSE)

<img src="assets/transfer.gif" alt="Instant-RUA moves the bowl onto the stove before Fast-RUA makes its first motion on the same LIBERO-PRO layout." width="100%">

<sub>Put the bowl on the stove. Both agents succeed. Instant-RUA completes 117 actions without a model call. Fast-RUA uses 132 actions and five calls. Both panels show the first 2.37 seconds of the same paired start at half speed. Frame times within each command are interpolated.</sub>

</div>

**From faster reasoning to less reasoning.** When a bowl moves and the stove stays put, the grasp and the release need different corrections. Instant-RUA finds each contact in the new scene, adjusts nearby motions and lets Fast-RUA take over from the current state if execution breaks down.

## Quick start

Recompute the paper tables with the Python standard library.

```bash
git clone https://github.com/chenkangjie1123/Instant-RUA.git
cd Instant-RUA
python3 metrics/reproduce.py
```

Run the transfer in the animation on CPU. Use Python 3.10–3.12. The example includes a calibrated RGB-D observation, the frozen program library and the fitted selector.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/transfer.py
```

```text
put the bowl on the stove   |   3 candidates   |   CF   |   utility 0.85895
Grasp   XY shift (mm)  +74.2  +68.2
Release XY shift (mm)   +7.9   -0.9
Both targets agree with the recorded plan within 0.1 mm.
```

The example computes a new plan from the observation. `CF` denotes the shortened trajectory from the top-down view. To execute it in the simulator, follow [the LIBERO setup](docs/LIBERO.md) and run `python -m instant_rua.evaluate --mode direct --output outputs/bowl`. This example needs no language model or SAM3 server.

## Controllers

| Setting | Initial experience | What happens on a new visit |
| --- | --- | --- |
| [Prepared](instant_rua/prepared) | Fixed programs and geometric skills | Try a skill or choose among aligned programs with a learned selector. |
| [Online](instant_rua/memory.py) | Empty memory per task | Ask Fast-RUA on the first visit. Compile successful tool calls and match them on subsequent visits. |

Both controllers use [execution feedback](instant_rua/repair.py) to recover locally or [hand back control](instant_rua/controller.py) with the remaining action budget. The online controller uses no prepared library, handwritten task skills or fitted selector. Neither controller updates the language model.

## Results

| Setting | Reference | Reference success | Instant-RUA success | Shared successes | Wall time (s) | Speedup |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Prepared · 368 starts | Fast-RUA | 83.4% | **95.9%** | 304 | 110.12 → 6.51 | **16.92×** |
| Prepared · 368 starts | Fast-RUA★ | 82.6% | **95.9%** | 301 | 55.16 → 6.53 | **8.44×** |
| Online · 144 starts | Fast-RUA | 95.8% | 95.1% | 137 | 93.48 → 12.96 | **7.21×** |
| Online · 144 starts | Fast-RUA★ | 95.8% | 95.1% | 137 | 48.00 → 12.96 | **3.70×** |

★ enables DFlash2 and within-episode prefix caching. Success counts every start. Speedup divides total reference time by total Instant-RUA time on starts both solved. Online results include first visits and memory writes. The two settings use different task populations.

- [Recompute recorded results](metrics/README.md) for LIBERO, LIBERO-PRO, LIBERO-90, robosuite, MimicGen and Meta-World, including failures and a placement overlap check.
- [Run live comparisons](docs/LIBERO.md) on LIBERO and LIBERO-PRO with the [paper placements](docs/placements.csv). The other four suites are covered by recorded results only.
- [Refit the selector](training/README.md) from 1,313 candidate executions and verify all 128 trees.

## Citation

```bibtex
@misc{chen2026instantrua,
  title  = {{Instant-RUA}: Less Reasoning through Skill and Program Reuse},
  author = {Chen, Kangjie and Li, Xiangyu and Sun, Boyi and Zeng, Wenxuan and
            Choo, Sin Wai and Zhong, Dake and Wang, Puyi and Wang, Jinlong and
            Zhang, Dongbin and Zhang, Yu and Liu, Xianming and Wang, Boyang},
  year   = {2026},
  url    = {https://github.com/chenkangjie1123/Instant-RUA}
}
```

## Acknowledgments and license

We build on [Fast-RUA](https://github.com/roboterax/Fast-RUA), [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO) and [LIBERO-PRO](https://github.com/RLinf/LIBERO-PRO). Instant-RUA code is released under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for attribution and third-party terms.
