# Data sources and attribution

## Current-season schedule and results

The included `data/raw/cfb_schedules_2026.csv` is from [SportsDataverse cfbfastR-data](https://github.com/sportsdataverse/cfbfastR-data/blob/main/schedules/csv/cfb_schedules_2026.csv). SportsDataverse licenses its collection and processing rights under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Suggested credit: “Data: SportsDataverse (sportsdataverse.org), CC BY 4.0.” Source licensing does not grant rights held by original data providers, schools, or leagues.

## Official 2026 CFP bracket

The official bracket format and access rules are documented by the [College Football Playoff](https://collegefootballplayoff.com/sports/2024/5/29/12-team-format). The final 2026 team list, seeds, and first-round matchups used in this comparison were reported by [ESPN, syndicated by ABC7](https://abc7.com/post/going-playoff-cfp-committees-final-ranking-bracket/20125287/), and cross-checked against the [Associated Press final bracket report](https://apnews.com/article/b75f0708891943f090ef52d01bd226d0).

The CFP states that the 24-team format takes effect in 2027–28; see its [24-team format overview](https://collegefootballplayoff.com/sports/2026/11/9/24-team-format).

## Historical backtest sources

- 2016–2019 and 2022 game scores: [dalluram2011/cfb-scores-2002-2024](https://github.com/dalluram2011/cfb-scores-2002-2024). The source repository identifies MIT licensing; the backtest code downloads the source at runtime and attributes it.
- 2020–2025 game data: [jackwarfield/cfb_rankings](https://github.com/jackwarfield/cfb_rankings), which documents CollegeFootballData as its data source. The backtest code downloads the source at runtime.
- FBS team information, returning production, ESPN rosters, and player usage: [SportsDataverse datasets](https://github.com/sportsdataverse/sportsdataverse-data/releases). The historical script downloads these tables at runtime.
- Historical CFP committee rankings and fields used by the selection benchmark are stored in `data/raw/`; CFP rankings and bracket results are factual records. See official CFP sources linked above.

This repository does not include the full historical raw game, roster, or player-usage files. Running the backtest fetches them from their source repositories. Their own terms remain in effect.
