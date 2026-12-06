# Adaptive College Football Rankings

A transparent, opponent-aware rating prototype for FBS football. The project tests a Moneyball-style question: which measurable game signals add useful information, and which should be discarded? It does not use school names, poll position, recruiting reputation, or committee opinions as rating inputs.

> Research prototype. The 2026 bracket is an experimental model result, not an official CFP ranking and not a prediction of playoff winners.

## 2026 bracket comparison

![Official CFP bracket compared with the fresh-start model bracket](assets/2026-cfp-vs-model.png)

For social sharing, use the photo-forward [2026 CFP comparison graphic](assets/2026-cfp-photo-comparison.png) (1080 × 1350 PNG). It uses an AI-generated illustrative stadium background; the bracket entries and paths come from the cited data. Regenerate it with `python scripts/build_photo_comparison.py`.

The fresh-start 2026 model selects 9 of the official bracket's 12 teams. It elevates Texas Tech from the committee's No. 10 to model seed No. 5, and selects New Mexico as its highest-rated Group of Six team. The full seed lists and paths are in [`results/actual_cfp_bracket_2026.csv`](results/actual_cfp_bracket_2026.csv), [`results/current_2026_model_bracket_seeds.csv`](results/current_2026_model_bracket_seeds.csv), and [`results/2026_bracket_comparison.csv`](results/2026_bracket_comparison.csv).

The 2026–27 season is the last under the 12-team format. The CFP has announced a 24-team format for 2027–28; this comparison intentionally applies the 2026 rules to the 2026 field.

## 2026 fresh-start model

Every FBS team starts at 1500 Elo. Prior-year ratings, records, school identity, rankings, and reputation do not enter 2026 team ratings. The model updates using only completed 2026 games through Selection Day, December 6, 2026 at noon Eastern.

For a game between teams *i* and *j*:

```text
P(i wins) = 1 / (1 + 10 ^ (-(R_i - R_j + H) / 400))
R_i,new  = R_i + K × g(|score margin|) × (result_i - P(i wins))
```

`H` is 60 Elo points for the home team and zero at a neutral site. `K=40`. The margin adjustment is `g(m)=min(2.5, 1 + 0.4 × ln(1 + min(m, 21)))`. The lower-division opponent baseline is 1000. The same update in reverse is applied to the opponent.

For bracket selection, the model uses the 2026 CFP access structure: the ACC, Big Ten, Big 12, and SEC champions; the highest-rated team among the designated Group of Six conferences; Notre Dame if it is in the model top 12; and the next-highest model ratings to fill the field. The selected field is seeded by model rating. The four highest seeds receive byes. No playoff winners are projected.

### 2026 seeds

| Seed | Team | Record | Model rating |
|---:|---|---:|---:|
| 1 | Utah | 13–0 | 1810.6 |
| 2 | Georgia | 12–1 | 1807.5 |
| 3 | Wake Forest | 12–1 | 1782.9 |
| 4 | Notre Dame | 11–1 | 1759.7 |
| 5 | Texas Tech | 11–2 | 1718.6 |
| 6 | New Mexico | 11–2 | 1717.6 |
| 7 | Tennessee | 10–2 | 1715.2 |
| 8 | Miami | 11–2 | 1714.4 |
| 9 | Iowa | 10–2 | 1712.6 |
| 10 | Indiana | 11–2 | 1708.2 |
| 11 | Georgia Southern | 9–4 | 1688.5 |
| 12 | UTSA | 11–2 | 1686.8 |

## Run the 2026 model

Requires Python 3.10+.

```bash
python -m pip install -r requirements.txt
python src/current_2026_bracket.py
```

The script reads the included 2026 schedule/results file and `data/model_parameters_2026.json`. It writes current ratings, seeds, first-round matchups, and a Markdown bracket report under `outputs/` and the project root.

To regenerate the comparison graphic:

```bash
python scripts/build_bracket_comparison.py
```

## Historical backtest

The project also contains the chronological 2016–2025 backtest. Its original model uses season-to-season team carryover and is a different variant from the fresh-start bracket above. Training seasons are 2016–2022, 2023 is validation, and 2024–2025 are held out. The reported 72.37% winner accuracy is for that tested base model on 1,853 held-out games; it does **not** validate the fresh-start 2026 bracket as a playoff-selection policy. See [`results/BACKTEST_REPORT.md`](results/BACKTEST_REPORT.md).

To fetch source data and reproduce the historical backtest:

```bash
python src/backtest.py
python src/selection_benchmark.py
```

Those scripts download their source tables into `data/`. The source data has separate attribution and licensing terms; see [`DATA_SOURCES.md`](DATA_SOURCES.md).

## Limits and next research

The 2026 application uses final scores, venue, and the schedule network. It does not yet include play-by-play EPA, drive-level performance, time spent leading, player availability, coach effects, or a measured leadership/team-lift feature. The Texas Tech–Utah game makes a strong case to test drive/play measures, but one vivid game must not determine a feature's weight. Any added signal should be compared in chronological holdouts and retained only if it adds measurable value.

The current power rating, win-loss record, schedule strength, and wins above expectation are separate outputs. They answer different questions; this prototype does not yet establish a validated, complete CFP selection policy.

## Sources and rights

See [`DATA_SOURCES.md`](DATA_SOURCES.md) for data credits, CFP bracket sources, and this repository's reuse status.

The code is public for inspection. No open-source license is granted at this time; public visibility does not itself grant permission to reuse or redistribute the code.
