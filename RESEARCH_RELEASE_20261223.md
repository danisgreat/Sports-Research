# Sports Research • 23 December 2026

**Later update, 25 December 2026:** data gaps filled and all ten no-odds models retrained. See [what changed](research/model_boost_2026_12_17/UPDATE_20261225.md).

## Which files to use

The consolidated research release includes the December per-sport predictors, their fitted assets, the newer cricket source reader and the reconciled project files. Extract the release into an empty folder. The nine older change archives require a matching base and omit unchanged files. Keep those archives for provenance.

The [qualification folder](https://drive.google.com/drive/folders/14zqOaF5-cVKX4GG0lXVn7x8FKdvD2SwD) controls registration, timing and the frozen baseline and primary selector. This release runs separate research experiments. No model promotion, betting return or prospective improvement is established. Opening and closing prices must stay out of prediction, selection and calibration.

## Reproduce the research comparison

Use Python 3.14 with the dependencies in `research/requirements.txt` and `ml/requirements.txt`. The Windows replay used Python 3.14.6, NumPy 2.5.2, SciPy 1.18.1, pandas 3.0.5, PyArrow 25.0.1 and scikit-learn 1.9.1. The supplied ML requirements pin scikit-learn 1.10.0 for refitting. No refit was performed.

```sh
python -m ml.boost fresh/example_request.txt --free --json
python -m ml.boost fresh/example_request.txt --free --raw-pairs --json
```

Both commands return the raw per-line probabilities and all eligible pairs supported by a joint distribution. The first ranks by the supplied record adjustment. The second ranks by raw probability of at least one win, then both wins, then stable leg labels. It preserves the same predictions and candidate pairs. Neither command runs the qualification selector. A missing joint distribution leaves the pair empty. Treat manual identity, date and team warnings as unresolved until verified.

The record correction uses a slope of 0.4301 on non-winner log odds conditional on no push. Its earliest allowed date is 15 December 2026. Earlier replays omit the correction and leave record selection unavailable. Choose raw ranking explicitly for those dates. The [December review](https://drive.google.com/file/d/1ydvNJ6gXbh8BEPWsQi-CJ6kFQkOuxy_G/view) found that applying this correction across the historical sample increased average log loss. Evaluate the two methods separately on unseen games before changing a default.

To reproduce the archived exercise, set `EXAM_OUT` to a new directory and run `python harness/exam_final.py price Basketball` once per sport, replacing Basketball with the sport name and using underscores for spaces. Then run `python -m harness.compare_replay REPLAY_DIR`. Negative differences favour the candidate over its bundled comparison model. This check uses model-generated lines and previously inspected outcomes. Each game has equal weight. The scorer rejects duplicated identities and missing cricket sides. Retain refusals even when no line could be priced.

## Source integrity

The cricket live reader saves the first receipt and uses distinct names on retries. It records completion time and keeps information observed after the start out of the enriched request. Live checks are incompatible with a historical cutoff. Live network availability and real-time waiting still need an observed match. Pitch and weather remain context only.

The MLB recorder in `research/model_boost_2026_12_17/baseball/improve_data/record_pregame.py` accepts only preview games with a future first pitch. It checks time again after the weather request. No historical MLB capture data was found. Historical outcome pages do not supply that evidence.

Private replay inputs come from the [training bundles](https://drive.google.com/drive/folders/1lJsJAcCTp4MfGcFjecAVLCuM_4me4sJh). Keep the directory structure under `~/sports_private_data` for a replay account. No local credentials, settings, caches or older backup archives are part of the release. Preserve the originals while comparing later versions.
