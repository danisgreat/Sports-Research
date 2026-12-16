# Test the sports models in another AI chat

## Competitions outside the fitted archive

Use `python -m ml.sport_models.lines request.txt --json` for read-only calculations or `python -m ml.sport_models.shadow preview request.txt evidence.json` for reviewed research. For a competition without a fit, set the evidence group to the sport and exact competition in the request, such as `Basketball/Korea KBL`. Append the best-of and surface for tennis, such as `|3|Hard`. Preserve the supplied participant names. The older snapshot commands retain their historical behavior.

Both current workflows prefer an exact fit. For an unseen group they report one of two research baselines, with decision **PASS**.

- `COMPETITION_PRIOR` uses at least 80 dated, complete score pairs from the local December 16 audit tables for KBL, B.LEAGUE PREMIER, B.LEAGUE ONE, B1 or J1. The reader verifies the CSV against the local SHA256.json. It keeps B1 separate from PREMIER and requires both half-time and regulation scores for J1. The data window runs from 16 December 2011 through 15 December 2026 using recorded calendar dates. Date-only scores are excluded from same-day forecasts.
- `SPORT_PRIOR` uses historical paths in the verified sport snapshot. Eligible competitions contribute equal weight. Tennis requires the same best-of and surface. T20 separates international and domestic archives. The output lists donor groups and warns if the gender category could not be matched.

Both baselines use a one-year half-life within each competition and preserve dependence by settling each supplied line on the same observed score path. Neither models the two participants or current venue. Treat these probabilities as unvalidated references. Check source dates and identities before use. Missing evidence, unclear settlement, unsupported formats and inconsistent lines still require review. Retrospective runs never count as prospective forecasts.

For an upcoming game in the local research workspace, follow the [reconciled comparison workflow](research/sport_models/reconciled_2026_12_14/README.md). Use `python -m ml.sport_models.shadow preview request.txt evidence.json` for a read-only estimate. Four sports have separate corrected research fits. The other six use the [original 14 December game logs](research/sport_models/refresh_2026_12_14/README.md). The older `log` command still runs the original fits.

Run `python -m ml.sport_models.refresh.portable` to verify the nine shareable December 14 fits. The AFL fit requires the original private workspace. The portable check below still tests the 12 December release.

The 12 December 2026 research release includes fitted models. You can run inference without the original training machine. Use a chat with repository access and a Python runtime. A chat with only a browser can review the [saved cricket results](research/sport_models/README.md).

## Prompt to paste

> Open https://github.com/danisgreat/Sports-Research on main and read MODEL_QUICKSTART.md. Tell me the commit you checked out. Run both verification commands and the hypothetical T20 test. Show the file counts, both predicted mean scores, all four joint probabilities from the form scenario and the decision. If you cannot execute Python or access the repository, say so and identify what you could verify. Do not treat the example as a live fixture.

## Run the check

Clone the repository or download and unpack the [main ZIP](https://github.com/danisgreat/Sports-Research/archive/refs/heads/main.zip). From the repository root, use Python 3.11 or newer in a separate environment.

```sh
python -m pip install -r ml/sport_models/requirements.txt
python -m ml.sport_models verify
python -m ml.form_model verify
python -m ml.sport_models t20 "Cricket/Men's T20I" Australia England 2026-12-15 --six 58.5 --twenty 192.5 --venue "Brisbane Cricket Ground"
```

The commands check **12 sport files** and **18 form files**. For the hypothetical example, Australia bats first with a full allocation. The form scenario should give mean runs of **48.77** after six overs and **166.20** after twenty. The joint probability for both unders is about **0.679279**. The decision is **PASS**. Matching this result checks reproducibility. Future accuracy requires independent testing.

## Use your own match

- For pasted match text, follow [Pasted requests and evidence](research/sport_models/README.md#pasted-requests-and-evidence). Verify event identity, start status, supplied markets, toss, lineups, conditions and timestamped news separately. Leave missing evidence unavailable. Keep the model's decision visible even when it passes.
- For other sports, see the [sport-specific commands](research/sport_models/README.md) and [game and card models](research/form_model/README.md). To list available T20 competitions use `python -m ml.sport_models groups cricket`.
- Use dates after the fit cutoff. Check the latest contributing games in the output. The snapshot does not update with live scores or news. The T20 model assumes the named side bats first and a full innings or all out. For a side that chases, or before the toss, use the batting order forecast with the [added inputs fit](research/sport_models/t20_inputs_2026_12_14/README.md). Do not apply either to shortened games.

## What is included

The [fitted tables](research/training_releases/models_2026_12_12/) contain coefficients, trees, historical state, scoring samples and summary statistics. T20 training used [Cricsheet](https://cricsheet.org/) data. The [CSV reader](ml/model_snapshot.py) restores nested model values by row number, parent, key and type. Export checks exact reconstruction. Each FILES.csv records SHA-256 hashes computed with LF line endings.

Verification covers the shipped tables. It cannot verify the original inputs, future performance or a fixture. Private AFL data and the fitted AFL model are excluded. Rebuilding the fits or replaying the full intake requires additional local sources. This release leaves live ranking and settlement unchanged.
