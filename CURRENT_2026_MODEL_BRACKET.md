# 2026 CFP bracket from the adaptive ranking model

This is a model-selected field and seed order from completed results through the CFP Selection Day cutoff. It does not predict any playoff game winners.

- Data cutoff: December 6, 2026, 12:00 p.m. Eastern
- Completed model games: 901; FBS teams rated: 138
- Fresh start: every FBS team began at 1500 Elo; no prior-season team rating or record affected its 2026 rating.
- Game-update settings: `Params(k=40.0, carry=0.0, home=60.0, margin_weight=0.4, lower_rating=1000.0)`; team ratings use only 2026 results.
- Selection rules: four Power Four champions, highest-rated team from the six designated Group of Six conferences, Notre Dame's automatic place when in the top 12, then the next highest model ratings. Seeds 1–4 receive byes.

## Model-selected seeds

| Seed | Team | Record | Rating | Selection basis |
|---:|---|---:|---:|---|
| 1 | Utah | 13-0 | 1810.6 | Big 12 champion (automatic qualifier) |
| 2 | Georgia | 12-1 | 1807.5 | SEC champion (automatic qualifier) |
| 3 | Wake Forest | 12-1 | 1782.9 | ACC champion (automatic qualifier) |
| 4 | Notre Dame | 11-1 | 1759.7 | Notre Dame top-12 automatic place |
| 5 | Texas Tech | 11-2 | 1718.6 | next-highest model rating |
| 6 | New Mexico | 11-2 | 1717.6 | highest-rated G6 team (automatic qualifier) |
| 7 | Tennessee | 10-2 | 1715.2 | next-highest model rating |
| 8 | Miami | 11-2 | 1714.4 | next-highest model rating |
| 9 | Iowa | 10-2 | 1712.6 | next-highest model rating |
| 10 | Indiana | 11-2 | 1708.2 | Big Ten champion (automatic qualifier) |
| 11 | Georgia Southern | 9-4 | 1688.5 | next-highest model rating |
| 12 | UTSA | 11-2 | 1686.8 | next-highest model rating |

## First round

| First-round matchup | Quarterfinal path |
|---|---|
| No. 5 Texas Tech vs. No. 12 UTSA | Winner faces No. 4 seed |
| No. 6 New Mexico vs. No. 11 Georgia Southern | Winner faces No. 3 seed |
| No. 7 Tennessee vs. No. 10 Indiana | Winner faces No. 2 seed |
| No. 8 Miami vs. No. 9 Iowa | Winner faces No. 1 seed |

## Interpretation

The field is selected under the current 12-team access structure and then seeded by model rating. New Mexico qualifies as the highest-rated Group of Six team. The model's top four are Utah, Georgia, Wake Forest, and Notre Dame. These are the model's outputs, not claims about the committee's official order.

No school identity, poll rank, prior-year team rating, or prior-year win-loss record enters the 2026 team ratings. Play-by-play features such as EPA and lead duration are not yet included.

## Reproduction and data

Run `python src/current_2026_bracket.py` from the project directory. The script reads `data/raw/cfb_schedules_2026.csv` and `data/model_parameters_2026.json`, then writes the seed, ranking, and first-round CSVs under `outputs/`. The 2026 schedule/results are from [SportsDataverse cfbfastR data](https://github.com/sportsdataverse/cfbfastR-data/blob/main/schedules/csv/cfb_schedules_2026.csv). CFP access rules are described in the [official CFP format overview](https://collegefootballplayoff.com/sports/2024/5/29/12-team-format).
