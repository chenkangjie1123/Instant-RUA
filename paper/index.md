# Instant-RUA: Less Reasoning through Skill and Program Reuse

Kangjie Chen, Xiangyu Li, Boyi Sun, Wenxuan Zeng, Choo Sin Wai, Dake Zhong, Puyi Wang, Jinlong Wang, Dongbin Zhang, Yu Zhang, Xianming Liu, Boyang Wang

Preprint, 2026. [arXiv:2612.46283](https://arxiv.org/abs/2612.46283) · [Full text](https://arxiv.org/pdf/2612.46283) · [Code](https://github.com/chenkangjie1123/Instant-RUA)

[Instant RUA project page](https://chenkangjie1123.github.io/Instant-RUA/) · [Hugging Face Papers](https://huggingface.co/papers/2612.46283)

The project is also written as InstantRUA. Its published title uses the hyphenated spelling Instant-RUA.

## Abstract

Robot-use agents (RUAs) reduce latency through speculative decoding or by overlapping inference with motion. Yet they may still plan the same task from scratch each time. Instant-RUA shifts the focus from faster reasoning to less reasoning. It reuses successful programs by aligning each contact independently and calls a language model when transfer or local repair fails. With a fixed library and geometric skills, it achieves 4.81×–19.02× speedups over Fast-RUA⋆ across six simulation suites (8.44× pooled) and raises success from 82.6% to 95.9%. On LIBERO, it delivers 2.70×–32.14× speedups over nine RUA baselines while maintaining task success comparable to the state of the art. In a separate test, the robot builds its library online. Including first visits, it achieves a 3.70× speedup over Fast-RUA⋆ with only a slight drop in success from 95.8% to 95.1%. Speedups use wall time on shared successes. We will release our code at https://github.com/chenkangjie1123/Instant-RUA.

## Interpreting the results

Fast-RUA⋆ uses DFlash2 and within-episode prefix caching. Success counts every initial state. Speedup divides mean baseline wall time by mean Instant-RUA wall time on the same initial states where all compared methods succeeded.

The prepared controller runs 8.44× faster than Fast-RUA⋆ on 301 shared successes across six suites. Success rises from 82.6% to 95.9% across all 368 initial states. Timing excludes offline preparation.

The online controller starts with an empty library for each of 24 task variants in LIBERO and LIBERO-PRO. Including first visits and memory updates, it runs 3.70× faster than Fast-RUA⋆ on 137 shared successes. Success goes from 95.8% to 95.1% across all 144 initial states. The two settings use different task mixes.

## Sources

- [Synchronized demonstrations and results](https://chenkangjie1123.github.io/Instant-RUA/#results)
- [Evaluation records and reproduction instructions](https://github.com/chenkangjie1123/Instant-RUA/tree/main/metrics)
- [BibTeX](https://arxiv.org/bibtex/2612.46283)
- [RIS](https://chenkangjie1123.github.io/Instant-RUA/paper/citation.ris)
- [CSL JSON](https://chenkangjie1123.github.io/Instant-RUA/paper/citation.json)
