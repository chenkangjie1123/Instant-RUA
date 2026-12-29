# Rebuild the selector

The prepared controller ships with a fitted selector. To reproduce it from the supplied feedback, run these commands from the repository root with Python 3.12 in a separate environment.

```bash
python3.12 -m venv .fit
.fit/bin/python -m pip install numpy==1.26.4 scipy==1.17.1 scikit-learn==1.7.2
.fit/bin/python training/fit.py
```

The script compares the exported parameters of all 128 trees with the bundled model. To save another copy, use `--output new-model.json`. The script leaves language model weights untouched.

Each row of `feedback.csv.gz` represents a candidate run. The first four columns record success, action count, step budget and elapsed seconds. The remaining 29 columns follow `features()` in [options.py](../instant_rua/prepared/options.py), including its feature scaling. Shortened candidates use their parent geometry. The regressor predicts success minus penalties for steps and elapsed time.

Training used 52 LIBERO and LIBERO-PRO task variants at placements 6, 9, 10, 11 and 18. Of the 260 starts, 248 offered at least one candidate, yielding 1,313 scored executions. The file contains no evaluation rows. It preserves the original fitting order.
