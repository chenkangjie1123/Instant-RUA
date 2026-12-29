<div align="left">

<h3><img src="assets/bolt.svg" width="32" alt="⚡" valign="middle"> <strong>Instant-RUA:</strong> <small>Less Reasoning through Skill and Program Reuse for Robot-Use Agents</small></h3>

<sub>
<a href="https://github.com/chenkangjie1123" title="Kangjie Chen"><img src="assets/authors/kangjie-chen.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Kangjie&nbsp;Chen</strong></a><sup>1*</sup>&nbsp; <a href="#profile-xiangyu-li" title="Xiangyu Li · Profile pending"><img src="assets/authors/xiangyu-li.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Xiangyu&nbsp;Li</strong></a><sup>1*</sup>&nbsp; <a href="#profile-boyi-sun" title="Boyi Sun · Profile pending"><img src="assets/authors/boyi-sun.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Boyi&nbsp;Sun</strong></a><sup>2</sup>&nbsp; <a href="#profile-wenxuan-zeng" title="Wenxuan Zeng · Profile pending"><img src="assets/authors/wenxuan-zeng.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Wenxuan&nbsp;Zeng</strong></a><sup>3</sup>&nbsp; <a href="https://scholar.google.com/citations?user=XM2n3scAAAAJ&amp;hl=en" title="Choo Sin Wai"><img src="assets/authors/choo-sin-wai.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Choo&nbsp;Sin&nbsp;Wai</strong></a><sup>3</sup>&nbsp; <a href="#profile-dake-zhong" title="Dake Zhong · Profile pending"><img src="assets/authors/dake-zhong.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Dake&nbsp;Zhong</strong></a><sup>3</sup><br>
<a href="https://wangpuyi.github.io/" title="Puyi Wang"><img src="assets/authors/puyi-wang.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Puyi&nbsp;Wang</strong></a><sup>4</sup>&nbsp; <a href="#profile-jinlong-wang" title="Jinlong Wang · Profile pending"><img src="assets/authors/jinlong-wang.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Jinlong&nbsp;Wang</strong></a><sup>5</sup>&nbsp; <a href="https://eastbeanzhang.github.io/" title="Dongbin Zhang"><img src="assets/authors/dongbin-zhang.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Dongbin&nbsp;Zhang</strong></a><sup>1</sup>&nbsp; <a href="#profile-yu-zhang" title="Yu Zhang · Profile pending"><img src="assets/authors/yu-zhang.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Yu&nbsp;Zhang</strong></a><sup>1</sup>&nbsp; <a href="https://scholar.google.com/citations?user=697UEEIAAAAJ&amp;hl=en" title="Xianming Liu"><img src="assets/authors/xianming-liu.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Xianming&nbsp;Liu</strong></a><sup>1</sup>&nbsp; <a href="#profile-boyang-wang" title="Boyang Wang · Profile pending"><img src="assets/authors/boyang-wang.svg" width="18" height="18" alt="" valign="middle">&nbsp;<strong>Boyang&nbsp;Wang</strong></a><sup>1&dagger;</sup>
</sub>

<sub><strong>¹ XPENG &nbsp; ² UCAS &nbsp; ³ THU &nbsp; ⁴ CUHK &nbsp; ⁵ PKU</strong> &nbsp; · &nbsp; * Equal contribution &nbsp; † Corresponding author</sub>

[![Project Page](assets/project.svg)](https://chenkangjie1123.github.io/Instant-RUA/)
[![Paper PDF](assets/paper.svg)](https://chenkangjie1123.github.io/Instant-RUA/assets/instant-rua.pdf)
[![35 Demos](assets/demos.svg)](https://chenkangjie1123.github.io/Instant-RUA/?demo=n021#demos)
[![GPU Setup](assets/gpu.svg)](docs/LIBERO.md)

<a href="https://chenkangjie1123.github.io/Instant-RUA/?demo=n021#demos"><img src="assets/transfer.gif" width="100%" alt="Instant-RUA finishes two RoboDojo towers and two LIBERO tasks while Fast-RUA is still waiting for a model response. Both agents eventually succeed."></a>

<sub>Four matched starts, one clock per pair. Both agents succeed. Each clip stops when Instant-RUA finishes. RoboDojo shows control time. LIBERO uses recorded event times with motion interpolated within commands. <a href="https://chenkangjie1123.github.io/Instant-RUA/#demos">Watch the full trials →</a></sub>

</div>

**From faster reasoning to less reasoning.** A robot that has already moved a bowl onto a stove knows the order of actions. When the bowl moves, Instant-RUA updates the grasp and keeps the release point on the stove. It checks each motion and hands control back to Fast-RUA if local repair fails.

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

| Setting | Initial experience | What happens on a new visit |
| --- | --- | --- |
| [Prepared](instant_rua/prepared) | Fixed programs and geometric skills | Try a skill or choose among aligned programs with a learned selector. |
| [Online](instant_rua/memory.py) | Empty memory per task | Ask Fast-RUA on the first visit. Compile successful tool calls and match them on subsequent visits. |

Both controllers use [execution feedback](instant_rua/repair.py) to recover locally or [hand back control](instant_rua/controller.py) with the remaining action budget. The online controller uses no prepared library, handwritten task skills or fitted selector. Neither controller updates the language model.

## ⚡ Results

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
  url    = {https://github.com/chenkangjie1123/Instant-RUA}
}
```

## Acknowledgments and license

We build on [Fast-RUA](https://github.com/roboterax/Fast-RUA), [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO) and [LIBERO-PRO](https://github.com/RLinf/LIBERO-PRO). Instant-RUA code is released under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for attribution and third-party terms.
