# Adaptive College Football Ranking Model
## 2016–2025 historical backtest

### Result

The prototype predicts game winners better than a current-season-only Elo model and simple baselines. On the untouched 2024–2025 test seasons, it picked the winner in 72.4% of 1,853 games. Adding returning production raised accuracy to 73.2%, but did not improve Brier score. The gain is small and should be treated as a lead to investigate, not proof that roster continuity improves the model.

### Test results

| Model | Games | Brier (lower is better) | Log loss (lower is better) | Winner accuracy |
|---|---:|---:|---:|---:|
| Prior-season Elo + game updates + capped margin | 1,853 | **0.1743** | 0.5138 | 72.37% |
| Same + returning production | 1,853 | 0.1745 | **0.5137** | **73.18%** |
| Current-season-only Elo + capped margin | 1,853 | 0.1843 | 0.5410 | 71.34% |
| Same prior-season model, no margin signal | 1,853 | 0.1798 | 0.5287 | 70.91% |
| Training home-win-rate baseline | 1,853 | 0.2310 | 0.6547 | 63.90% |
| 50/50 baseline | 1,853 | 0.2500 | 0.6931 | 63.90% |

Across validation plus test (2023–2025, 2,763 games), returning production had Brier 0.1718 versus 0.1725 for the base model, log loss 0.5083 versus 0.5105, and winner accuracy 73.62% versus 72.93%.

2023 validation alone: base winner accuracy 74.07%, returning-production model 74.51%. The 2024–2025 test alone shows the more mixed result above. Since model parameters and feature weights were chosen using 2016–2022 only, the 2023 and 2024–2025 outcomes were not used for tuning.

### Ranking spot check

At the 2023 CFP selection cutoff, the returning-production model ranked eventual champion Michigan #1. In the held-out seasons it ranked eventual champion Ohio State #5 in 2024 and Indiana #5 in 2025. The base model ranked those champions #5 and #4. Two held-out champion observations are far too few to establish a reliable playoff-selection score.

The report's full 2016–2025 champion table is retained in `outputs/champion_ranks.csv`. Ranks for 2016–2022 are descriptive only because those seasons overlap parameter tuning; they are not a clean out-of-sample evaluation.

### Model

The rating system starts each season with a regression toward the FBS mean, carries forward 80% of the prior season's Elo difference, and adds the tuned returning-production signal:

```text
new rating = 1500 + 0.80 × (prior final rating − 1500)
             + 50 × returning-production z-score
```

The chosen player EPA weight is zero, so the prototype does not currently use player-level EPA as a predictive preseason adjustment. The preseason player-EPA feature remains in the data and parameter search so its value can be audited.

Before each game, win probability is computed from the two teams' current ratings, a 60-point home-field adjustment, and an Elo scale of 400. Ratings update from win/loss result and a log-scaled scoring-margin adjustment capped at 21 points, with K=40. Team ratings evolve through the schedule, so a result against a stronger opponent affects the winner and loser more than the same result against a weak opponent. Every game on a given date is forecast before any outcome from that date is applied.

This is the Moneyball application: start with measurable signals, ask whether each adds out-of-sample value, cap a stat that can be distorted by blowouts, and discard a fashionable feature when the evidence does not support it. The model excludes poll rank, conference prestige, recruiting reputation, and committee opinion.

### What remains untested

This prototype has not established a complete “best team” ranking policy or measured playoff fairness. It predicts regular-season game outcomes and supplies a strength rating. It does not yet test coach effects, injuries or player availability known at kickoff, defensive player value, transfer-adjusted role, or a causal leadership/team-lift effect. A future leadership signal should be included only if it can be operationally measured before games and improves chronological holdouts beyond team and player production.

A further limitation is that a purely mathematical system is only as neutral as its inputs. Coverage gaps, inconsistent team identifiers, player participation data, and the choice to value scoring margin can create systematic errors. The next phase should audit calibration by conference, independent/Group of Five status, season phase, and schedule strength; then run year-by-year nested tuning for ranking outcomes.

### Reproducibility

Run from the project directory:

```bash
python -m pip install -r requirements.txt
python src/backtest.py
```

The code downloads and caches source tables if they are not already present. Results and detailed prediction-level CSVs are in `outputs/`. See `README.md` for sources and file descriptions.

## Phase 2: committee and playoff-field benchmark

I added a second evaluation layer using final CFP committee rankings and actual playoff participants. Historical CFP media guides and official final ranking releases supply the committee top four for 2016–2023 and top 12 for 2024–2025. Actual playoff fields are tracked separately. This distinction matters because from 2024 the CFP expanded to 12 teams and uses conference-champion access rules, so the field can differ from the committee's top 12.

### Separate strength and résumé profiles

At each selection cutoff the project now reports four separate views:

- **Power rating:** the adaptive, opponent-linked Elo rating. This estimates how strong a team is in a game.
- **Record:** the team's wins, losses, ties, and winning percentage.
- **Schedule strength:** mean pregame rating of its opponents, including the lower-division baseline for FCS opponents.
- **Résumé overperformance:** actual wins minus expected wins from that model's pregame probabilities, divided by games played and scaled to a 12-game season.

The résumé score rewards beating expectations, including against difficult opponents, while power rating estimates overall strength. They are kept separate rather than blended with an arbitrary weight.

### CFP rank and actual-field overlap

| Benchmark | Base power model | Returning-production power model |
|---|---:|---:|
| Committee top-four overlap, 2016–2023 (training years are descriptive) | 3.13 of 4 per season | 3.13 of 4 per season |
| Committee top-12 overlap, 2024–2025 held-out seasons | 9.5 of 12 per season | 9.5 of 12 per season |
| Actual playoff participants captured, 2024–2025 held-out fields | **19 of 24 (79.2%)** | 18 of 24 (75.0%) |
| Actual playoff participants captured, 2023 validation field | 2 of 4 | 2 of 4 |

For actual 2024 and 2025 fields, returning production did not improve selection overlap. The résumé-overperformance ranking captured 7 of 24 held-out participants for either model. That is a useful result: résumé overperformance and team strength answer different questions, and a résumé metric on its own should not be treated as a playoff-selection formula.

The committee comparisons are benchmarks, not a target to imitate. The score weights were chosen from game-prediction data, not from committee rankings. The historical overlap for 2016–2022 is descriptive because those seasons were used for tuning. The 2023 results are validation, and 2024–2025 are the held-out tests. Only two expanded-field seasons are available, so the 12-team results are preliminary.

Official reference sources:

- [CFP historical media guide and week-by-week rankings](https://collegefootballplayoff.com/documents/download/2025/12/2/CFP_HISTORICAL_MEDIA_GUIDE_2025-1202.pdf)
- [2024 final CFP rankings](https://collegefootballplayoff.com/news/2024/12/8/cfp-rankings-241208)
- [2025 final CFP rankings](https://collegefootballplayoff.com/news/2025/12/7/cfp-rankings)
- [2024–25 playoff recap and bracket](https://collegefootballplayoff.com/sports/2025/3/20/cfp-recap-2425)
- [2025–26 playoff recap and bracket](https://collegefootballplayoff.com/sports/2026/1/27/cfp-recap-2526)

## Phase 3: coach, player-availability, and leadership feature audit

The next input audit found that the current local coach file contains career-level aggregates, including seasons after many historical ranking cutoffs. Those aggregates cannot be used as historical preseason features without future leakage. A public CC BY 4.0 source lists head-coach tenures and interim exceptions, but its team-stint data alone is not the complete season-by-season coach record needed to calculate a pre-season coach effect. No coach feature was added or scored.

The existing player features already include returning production and prior-year offensive EPA for players on the next season's roster. On held-out 2024–2025 games, adding returning production raised winner accuracy from 72.37% to 73.18%, while Brier score worsened slightly from 0.1743 to 0.1745. The training-selected EPA feature weight was zero. These results support continued testing of roster continuity, but do not establish value for individual-player availability or leadership.

SportsDataverse documents per-game rosters and per-play participants, which can support lagged player-use/value features. They do not provide a consistent pregame injury archive for the ten-year window: the documented ESPN college-football injury fixture is empty. Actual participation in the game being predicted and season-final roster totals would leak future information; they must not be used in pregame predictions. A verified timestamped pregame feed or a clearly labeled lagged participation proxy is required.

The proposed coach effect, player availability feature, and team-lift proxy are specified with leakage controls in `FEATURE_AUDIT_AND_NEXT_MODEL.md`. They remain hypotheses, not backtested improvements. Consistent with the Moneyball approach, each should enter the model only after an incremental gain survives chronological out-of-sample evaluation; an unsupported term receives zero weight.

## 2026 CFP Selection Day bracket application

The fresh-start model was applied to completed 2026 results through December 6, 2026, at noon Eastern. Every FBS team started at 1500 Elo; no prior-year team rating or record affected a 2026 rating. The run rated 138 FBS teams using 901 completed games. No playoff game winner was forecast. The model-selected bracket is in `CURRENT_2026_MODEL_BRACKET.md`, with machine-readable rankings, seeds, and first-round pairings under `outputs/current_2026_model_*.csv`.

The field follows the 12-team access structure: four Power Four champions, the highest-rated team from the six designated Group of Six conferences, Notre Dame's automatic place if it is in the model top 12, then the next highest-rated teams. Seeds are assigned by model rating, with the top four receiving byes. The model's top four are Georgia, Indiana, Utah, and Notre Dame; Boise State qualifies as the Group of Six automatic qualifier despite ranking outside the overall top 12.

This 2026 application retains globally calibrated game-update settings (K=40, home advantage=60, margin weight=0.4, lower-division baseline=1000), but sets season carryover to zero. Historical data calibrates these shared settings only; it does not supply any team's starting rating. No 2026 returning-production or play-by-play adjustment is included. This is therefore a fresh-start, current-results bracket, not a fully self-calibrated model: its general update settings still come from the prior chronological backtest.
