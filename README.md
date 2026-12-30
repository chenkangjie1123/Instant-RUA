<div align="left">

<h2><img src="assets/bolt.svg" width="36" height="32" align="absmiddle" alt=""> Instant-RUA: Less Reasoning through Skill and Program Reuse</h2>

<sub>
<a href="https://github.com/chenkangjie1123"><strong>Kangjie&nbsp;Chen</strong></a><sup>1*</sup>,&nbsp; <a href="#profile-xiangyu-li"><strong>Xiangyu&nbsp;Li</strong></a><sup>1*</sup>,&nbsp; <a href="https://scholar.google.com/citations?user=9YITMcoAAAAJ"><strong>Boyi&nbsp;Sun</strong></a><sup>2</sup>,&nbsp; <a href="#profile-wenxuan-zeng"><strong>Wenxuan&nbsp;Zeng</strong></a><sup>3</sup>,&nbsp; <a href="https://scholar.google.com/citations?user=XM2n3scAAAAJ&amp;hl=en"><strong>Choo&nbsp;Sin&nbsp;Wai</strong></a><sup>3</sup>,&nbsp; <a href="#profile-dake-zhong"><strong>Dake&nbsp;Zhong</strong></a><sup>3</sup>,<br>
<a href="https://wangpuyi.github.io/"><strong>Puyi&nbsp;Wang</strong></a><sup>4</sup>,&nbsp; <a href="#profile-jinlong-wang"><strong>Jinlong&nbsp;Wang</strong></a><sup>5</sup>,&nbsp; <a href="https://eastbeanzhang.github.io/"><strong>Dongbin&nbsp;Zhang</strong></a><sup>1</sup>,&nbsp; <a href="https://scholar.google.com/citations?user=0IWcByIAAAAJ"><strong>Yu&nbsp;Zhang</strong></a><sup>1</sup>,&nbsp; <a href="https://scholar.google.com/citations?user=697UEEIAAAAJ&amp;hl=en"><strong>Xianming&nbsp;Liu</strong></a><sup>1</sup>,&nbsp; <a href="https://bryceby.github.io/"><strong>Boyang&nbsp;Wang</strong></a><sup>1&dagger;</sup>
</sub>

<sub><strong>¹ XPENG &nbsp; ² UCAS &nbsp; ³ THU &nbsp; ⁴ CUHK &nbsp; ⁵ PKU</strong> &nbsp; · &nbsp; * Equal contribution &nbsp; † Corresponding author</sub>

<a href="https://chenkangjie1123.github.io/Instant-RUA/"><img src="assets/project.svg" alt="Project Page" height="23"></a>
<a href="https://arxiv.org/abs/2612.46283"><img src="assets/arxiv.svg" alt="arXiv 2612.46283" height="23"></a>
<a href="https://arxiv.org/pdf/2612.46283"><img src="assets/paper.svg" alt="Paper PDF" height="23"></a>
<a href="https://chenkangjie1123.github.io/Instant-RUA/#demos"><img src="assets/demos.svg" alt="39 Demos" height="23"></a>
<a href="docs/LIBERO.md"><img src="assets/gpu.svg" alt="GPU Setup" height="23"></a>

<a href="https://chenkangjie1123.github.io/Instant-RUA/?demo=n021#demos">
  <picture>
    <source type="image/webp" srcset="assets/transfer.webp">
    <img src="assets/transfer.gif" width="100%" alt="Instant-RUA on the left and Fast-RUA on the right. The top row compares block stacking in RoboDojo. The bottom row compares two kitchen tasks in LIBERO.">
  </picture>
</a>

<sub>Each row shares a clock and stops at the first success. Both agents eventually solve all four tasks. RoboDojo (top) shows control time after reset at 6× then 10× playback. LIBERO (bottom) shows wall time at 1× with motion interpolated within commands.</sub>

</div>

**From faster reasoning to less reasoning.** A robot that has already moved a bowl onto a stove knows the order of actions. When the bowl moves, Instant-RUA updates the grasp and keeps the release point on the stove. It checks each motion and hands control back to Fast-RUA if local repair fails.

## News

- 🎉 **Dec. 30, 2026** · **Instant-RUA is now on [arXiv](https://arxiv.org/abs/2612.46283)!** [Paper PDF](https://arxiv.org/pdf/2612.46283)
- **Dec. 30, 2026** · Four new [RoboDojo comparisons](https://chenkangjie1123.github.io/Instant-RUA/?film=dojo-full) bring the [demo library](https://chenkangjie1123.github.io/Instant-RUA/#demos) to 39 synchronized replays.
- **Dec. 29, 2026** · We released the [project page](https://chenkangjie1123.github.io/Instant-RUA/), [prepared and online controllers](#controllers), and [evaluation records](metrics/README.md).

## Quick start

Use Python 3.10–3.12. Install the controller and its bundled program library.

```bash
git clone --single-branch --depth 1 https://github.com/chenkangjie1123/Instant-RUA.git
cd Instant-RUA
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

**Run a paired GPU evaluation.** Follow the [LIBERO setup](docs/LIBERO.md) to install the Fast-RUA harness, enable NVIDIA EGL and start Fast-RUA-27B-RL and SAM3. Then run both controllers from the same two layouts.

```bash
python -m instant_rua.evaluate --mode prepared --task libero_goal_object_t1 \
  --seeds 23 24 --compare --output outputs/prepared
```

[See the two-layout GPU check](docs/LIBERO.md#gpu-release-check) for observed timings and hardware. For a controller check without model services, run `python examples/transfer.py`. To regenerate the paper tables from the recorded trials, run `python metrics/reproduce.py`.

<details>
<summary>Expected output for the included RGB-D observation</summary>

```text
put the bowl on the stove   |   3 candidates   |   CF   |   utility 0.85895
Grasp   XY shift (mm)  +74.2  +68.2
Release XY shift (mm)   +7.9   -0.9
Both targets agree with the recorded plan within 0.1 mm.
```

The example computes a plan from one observation. CF is the shortened trajectory from the top-down view. [Execute the plan in LIBERO-PRO](docs/LIBERO.md#2-execute-the-bowl-example) to check the full motion.

</details>

## Controllers

| <sub>Setting</sub> | <sub>Initial experience</sub> | <sub>What happens on a new visit</sub> |
| --- | --- | --- |
| <sub>[Prepared](instant_rua/prepared)</sub> | <sub>Fixed programs and geometric skills</sub> | <sub>Try a skill or choose among aligned programs with a learned selector.</sub> |
| <sub>[Online](instant_rua/memory.py)</sub> | <sub>Empty memory per task</sub> | <sub>Ask Fast-RUA on the first visit. Compile successful tool calls and match them on subsequent visits.</sub> |

Both controllers use [execution feedback](instant_rua/repair.py) to recover locally or [hand back control](instant_rua/controller.py) with the remaining action budget. The online controller uses no prepared library, handwritten task skills or fitted selector. Neither controller updates the language model.

## Results

**Prepared** uses a fixed program library and geometric skills across six suites. **Online** starts with empty memory for each of 24 task variants in LIBERO and LIBERO-PRO. All six visits count, including the first attempt and memory updates.

**Shared successes.** Each arrow reads reference → Instant-RUA. Time, model calls and robot steps are means over the starts both solved. Speedup compares their total wall times on those starts.

| <sub>Setting</sub> | <sub>Reference</sub> | <sub>Pairs</sub> | <sub>Time (s)</sub> | <sub>LM calls</sub> | <sub>Steps</sub> | <sub>Speedup</sub> | <sub>Cost ratio</sub> |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| <sub>Prepared</sub> | <sub>Fast-RUA</sub> | <sub>304</sub> | <sub>110.12 → 6.51</sub> | <sub>7.53 → 0.44</sub> | <sub>183.93 → 153.90</sub> | <sub><b>16.92×</b></sub> | <sub>11.58×</sub> |
| <sub>Prepared</sub> | <sub>Fast-RUA★</sub> | <sub>301</sub> | <sub>55.16 → 6.53</sub> | <sub>7.62 → 0.45</sub> | <sub>185.32 → 153.13</sub> | <sub><b>8.44×</b></sub> | <sub>6.23×</sub> |
| <sub>Online</sub> | <sub>Fast-RUA</sub> | <sub>137</sub> | <sub>93.48 → 12.96</sub> | <sub>6.56 → 1.18</sub> | <sub>140.42 → 140.53</sub> | <sub><b>7.21×</b></sub> | <sub>5.51×</sub> |
| <sub>Online</sub> | <sub>Fast-RUA★</sub> | <sub>137</sub> | <sub>48.00 → 12.96</sub> | <sub>6.61 → 1.18</sub> | <sub>140.48 → 140.53</sub> | <sub><b>3.70×</b></sub> | <sub>2.80×</sub> |

**All attempts.** Cost per success includes time spent on failures. The cost ratio above divides the reference cost by the Instant-RUA cost. “No LM” counts successes without a language model request.

| <sub>Setting</sub> | <sub>Method</sub> | <sub>Solved</sub> | <sub>Success</sub> | <sub>Failed</sub> | <sub>Failure time (s)</sub> | <sub>No LM</sub> | <sub>Cost (s)</sub> |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| <sub>Prepared</sub> | <sub>Fast-RUA</sub> | <sub>307/368</sub> | <sub>83.4%</sub> | <sub>61</sub> | <sub>41,246.0</sub> | <sub>0</sub> | <sub>244.34</sub> |
| <sub>Prepared</sub> | <sub>Fast-RUA★</sub> | <sub>304/368</sub> | <sub>82.6%</sub> | <sub>64</sub> | <sub>23,254.9</sub> | <sub>0</sub> | <sub>131.58</sub> |
| <sub>Prepared</sub> | <sub>Instant-RUA</sub> | <sub>353/368</sub> | <sub><b>95.9%</b></sub> | <sub>15</sub> | <sub>5,302.9</sub> | <sub>333</sub> | <sub>21.11</sub> |
| <sub>Online</sub> | <sub>Fast-RUA</sub> | <sub>138/144</sub> | <sub>95.8%</sub> | <sub>6</sub> | <sub>1,621.0</sub> | <sub>0</sub> | <sub>105.63</sub> |
| <sub>Online</sub> | <sub>Fast-RUA★</sub> | <sub>138/144</sub> | <sub>95.8%</sub> | <sub>6</sub> | <sub>758.7</sub> | <sub>0</sub> | <sub>53.68</sub> |
| <sub>Online</sub> | <sub>Instant-RUA</sub> | <sub>137/144</sub> | <sub>95.1%</sub> | <sub>7</sub> | <sub>852.4</sub> | <sub>112</sub> | <sub>19.18</sub> |

<sub>★ Fast-RUA with DFlash2 and within-episode prefix caching. Instant-RUA uses the same model service when needed. Timings use unpaced simulation and exclude offline preparation. The two settings use different task mixes.</sub>

<details>
<summary><b>Results by simulation suite and by visit</b></summary>

Fast-RUA★ → Instant-RUA. Solved counts include every start. Time, calls and speedup use shared successes.

| <sub>Suite</sub> | <sub>Starts</sub> | <sub>Solved</sub> | <sub>Pairs</sub> | <sub>Time (s)</sub> | <sub>LM calls</sub> | <sub>Speedup</sub> | <sub>Cost ratio</sub> |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| <sub>LIBERO</sub> | <sub>120</sub> | <sub>106 → 113</sub> | <sub>106</sub> | <sub>55.37 → 6.88</sub> | <sub>7.43 → 0.50</sub> | <sub><b>8.05×</b></sub> | <sub>3.16×</sub> |
| <sub>LIBERO-PRO</sub> | <sub>72</sub> | <sub>63 → 65</sub> | <sub>60</sub> | <sub>53.63 → 11.14</sub> | <sub>7.28 → 1.13</sub> | <sub><b>4.81×</b></sub> | <sub>2.30×</sub> |
| <sub>LIBERO-90</sub> | <sub>32</sub> | <sub>24 → 32</sub> | <sub>24</sub> | <sub>52.54 → 2.76</sub> | <sub>7.21 → 0.00</sub> | <sub><b>19.02×</b></sub> | <sub>65.57×</sub> |
| <sub>robosuite</sub> | <sub>64</sub> | <sub>49 → 63</sub> | <sub>49</sub> | <sub>48.59 → 3.36</sub> | <sub>6.86 → 0.00</sub> | <sub><b>14.46×</b></sub> | <sub>25.74×</sub> |
| <sub>MimicGen</sub> | <sub>48</sub> | <sub>48 → 48</sub> | <sub>48</sub> | <sub>69.51 → 6.26</sub> | <sub>10.10 → 0.27</sub> | <sub><b>11.10×</b></sub> | <sub>11.10×</sub> |
| <sub>Meta-World</sub> | <sub>32</sub> | <sub>14 → 32</sub> | <sub>14</sub> | <sub>38.41 → 2.66</sub> | <sub>5.36 → 0.00</sub> | <sub><b>14.44×</b></sub> | <sub>69.67×</sub> |

| <sub>Online</sub> | <sub>Starts</sub> | <sub>Solved</sub> | <sub>Pairs</sub> | <sub>Time (s)</sub> | <sub>LM calls</sub> | <sub>Speedup</sub> | <sub>Cost ratio</sub> |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| <sub>First visit</sub> | <sub>24</sub> | <sub>23 → 23</sub> | <sub>23</sub> | <sub>47.45 → 47.55</sub> | <sub>6.61 → 6.61</sub> | <sub><b>1.00×</b></sub> | <sub>1.00×</sub> |
| <sub>Visits 2–6</sub> | <sub>120</sub> | <sub>115 → 114</sub> | <sub>114</sub> | <sub>48.10 → 5.98</sub> | <sub>6.61 → 0.09</sub> | <sub><b>8.04×</b></sub> | <sub>4.39×</sub> |

</details>

- [Recompute the results](metrics/README.md) from paired records, including the placement overlap check.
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
  eprint = {2612.46283},
  archivePrefix = {arXiv},
  primaryClass = {cs.RO},
  url    = {https://arxiv.org/abs/2612.46283}
}
```

## Acknowledgments and license

We build on [Fast-RUA](https://github.com/roboterax/Fast-RUA), [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO) and [LIBERO-PRO](https://github.com/RLinf/LIBERO-PRO). Instant-RUA code is released under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for attribution and third-party terms.
