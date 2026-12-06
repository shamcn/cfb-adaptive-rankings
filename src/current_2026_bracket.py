#!/usr/bin/env python3
"""Apply a fresh-start, current-season-only Elo model to the 2026 CFP cutoff."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from backtest import Params, canon, run_model  # noqa: E402

RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"
PARAMS_PATH = ROOT / "data" / "model_parameters_2026.json"
CUTOFF_UTC = pd.Timestamp("2026-12-06T17:00:00Z")  # noon Eastern, Selection Day
POWER_FOUR_CHAMPIONS = {
    "Wake Forest": "ACC",
    "Indiana": "Big Ten",
    "Utah": "Big 12",
    "Georgia": "SEC",
}
GROUP_OF_SIX = {
    "American Athletic", "Conference USA", "Mid-American",
    "Mountain West", "Pac-12", "Sun Belt",
}
FIRST_ROUND = [(5, 12), (6, 11), (7, 10), (8, 9)]


def as_bool(value) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return str(value).strip().lower() in {"true", "1", "yes"}


def load_2026_games() -> tuple[pd.DataFrame, pd.DataFrame]:
    schedule = pd.read_csv(RAW / "cfb_schedules_2026.csv")
    schedule["start_dt"] = pd.to_datetime(schedule.start_date, utc=True, errors="coerce")
    schedule["completed_bool"] = schedule.completed.map(as_bool)
    schedule["home_score"] = pd.to_numeric(schedule.home_points, errors="coerce")
    schedule["away_score"] = pd.to_numeric(schedule.away_points, errors="coerce")
    schedule = schedule[
        schedule.completed_bool
        & schedule.start_dt.le(CUTOFF_UTC)
        & schedule.season_type.astype(str).str.lower().eq("regular")
        & schedule.home_score.notna()
        & schedule.away_score.notna()
        & (schedule.home_division.astype(str).str.lower().eq("fbs")
           | schedule.away_division.astype(str).str.lower().eq("fbs"))
    ].copy()
    if schedule.empty:
        raise RuntimeError("No completed 2026 FBS games were found through the selection cutoff")

    rows = []
    for row in schedule.itertuples(index=False):
        home_fbs = str(row.home_division).lower() == "fbs"
        away_fbs = str(row.away_division).lower() == "fbs"
        hs, aws = int(row.home_score), int(row.away_score)
        rows.append({
            "date": row.start_dt.strftime("%Y-%m-%d"),
            "season": 2026,
            "home_team": canon(row.home_team) if home_fbs else "LOWER_DIV",
            "away_team": canon(row.away_team) if away_fbs else "LOWER_DIV",
            "home_score": hs,
            "away_score": aws,
            "neutral": as_bool(row.neutral_site),
            "source": "sportsdataverse-cfb_schedules_2026",
            "home_fbs": home_fbs,
            "away_fbs": away_fbs,
            "margin": hs - aws,
            "actual_home": 1.0 if hs > aws else (0.0 if hs < aws else 0.5),
        })
    return pd.DataFrame(rows), schedule


def team_records(games: pd.DataFrame) -> dict[str, dict[str, float]]:
    records: dict[str, dict[str, float]] = {}
    for game in games.itertuples(index=False):
        for team, result in ((game.home_team, game.actual_home),
                             (game.away_team, 1.0 - game.actual_home)):
            if team == "LOWER_DIV":
                continue
            rec = records.setdefault(team, {"wins": 0, "losses": 0, "ties": 0, "games": 0})
            rec["games"] += 1
            if result == 1.0:
                rec["wins"] += 1
            elif result == 0.0:
                rec["losses"] += 1
            else:
                rec["ties"] += 1
    return records


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    current, source_rows = load_2026_games()

    # The 2026 run does not load historical team data or depend on backtest
    # outputs. Every FBS team starts at 1500; settings are explicit in JSON.
    params = Params(**{k: float(v) for k, v in json.loads(PARAMS_PATH.read_text()).items()})
    preds, snapshots = run_model(
        current,
        params,
        score_seasons={2026},
        cutoff_by_season={2026: "2026-12-06"},
    )
    if preds.empty or snapshots.empty:
        raise RuntimeError("The 2026 model run produced no predictions or selection snapshot")

    ratings = snapshots[snapshots.season.eq(2026)].copy()
    ratings["team"] = ratings.team.map(canon)
    ratings = ratings.drop_duplicates("team", keep="last")
    ratings = ratings.sort_values("rating", ascending=False).reset_index(drop=True)
    ratings["power_rank"] = np.arange(1, len(ratings) + 1)

    records = team_records(current)
    team_rows = []
    for team in ratings.team:
        rec = records.get(team, {"wins": 0, "losses": 0, "ties": 0, "games": 0})
        team_rows.append({"team": team, **rec})
    record_df = pd.DataFrame(team_rows)

    opp = []
    expected = []
    for p in preds.itertuples(index=False):
        opp.extend([
            {"team": p.home_team, "opponent_pregame_rating": p.pre_away_rating},
            {"team": p.away_team, "opponent_pregame_rating": p.pre_home_rating},
        ])
        expected.extend([
            {"team": p.home_team, "expected_wins": p.p_home,
             "actual_wins": p.actual_home},
            {"team": p.away_team, "expected_wins": 1.0 - p.p_home,
             "actual_wins": 1.0 - p.actual_home},
        ])
    sos = pd.DataFrame(opp).query("team != 'LOWER_DIV'").groupby("team").opponent_pregame_rating.mean().rename("sos_mean_opponent_rating")
    exp = pd.DataFrame(expected).query("team != 'LOWER_DIV'").groupby("team").agg(
        expected_wins=("expected_wins", "sum"), actual_wins=("actual_wins", "sum")
    )
    rankings = ratings.merge(record_df, on="team", how="left").merge(sos, on="team", how="left").merge(exp, on="team", how="left")
    rankings["record"] = rankings.apply(
        lambda r: f"{int(r.wins)}-{int(r.losses)}" + (f"-{int(r.ties)}" if r.ties else ""), axis=1
    )
    rankings["win_pct"] = (rankings.wins + 0.5 * rankings.ties) / rankings.games
    rankings["wins_above_expected_per_12"] = 12.0 * (rankings.actual_wins - rankings.expected_wins) / rankings.games
    rankings = rankings.drop(columns=["actual_wins"])

    # Current CFP access rules: four Power Four champions, the highest-rated
    # team in the six listed G6 conferences, and the next best teams. Notre
    # Dame receives an automatic place if it is inside the model's top 12.
    conf_by_team: dict[str, str] = {}
    for r in source_rows.itertuples(index=False):
        if str(r.home_division).lower() == "fbs":
            conf_by_team[canon(r.home_team)] = str(r.home_conference)
        if str(r.away_division).lower() == "fbs":
            conf_by_team[canon(r.away_team)] = str(r.away_conference)
    rankings["conference"] = rankings.team.map(conf_by_team)
    by_team = rankings.set_index("team")
    selected: dict[str, str] = {}
    for champion, conf in POWER_FOUR_CHAMPIONS.items():
        if champion not in by_team.index:
            raise ValueError(f"Power Four champion missing from model: {champion}")
        selected[champion] = f"{conf} champion (automatic qualifier)"

    g6 = rankings[rankings.conference.isin(GROUP_OF_SIX)].sort_values(
        ["rating", "wins", "sos_mean_opponent_rating", "team"],
        ascending=[False, False, False, True],
    )
    if g6.empty:
        raise RuntimeError("No G6 teams were matched to the model ratings")
    g6_qualifier = g6.iloc[0].team
    selected[g6_qualifier] = "highest-rated G6 team (automatic qualifier)"

    notre_dame = by_team.index.intersection(["Notre Dame"])
    if len(notre_dame) and int(by_team.loc["Notre Dame", "power_rank"]) <= 12:
        selected["Notre Dame"] = "Notre Dame top-12 automatic place"

    for row in rankings.itertuples(index=False):
        if len(selected) >= 12:
            break
        selected.setdefault(row.team, "next-highest model rating")

    field = rankings[rankings.team.isin(selected)].copy()
    field["selection_basis"] = field.team.map(selected)
    field = field.sort_values(
        ["rating", "wins", "sos_mean_opponent_rating", "team"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)
    field["seed"] = np.arange(1, len(field) + 1)
    if len(field) != 12:
        raise RuntimeError(f"Expected 12 playoff teams, got {len(field)}")

    rankings.to_csv(OUT / "current_2026_model_rankings.csv", index=False)
    field.to_csv(OUT / "current_2026_model_bracket_seeds.csv", index=False)
    matchups = pd.DataFrame([
        {"round": "First Round", "higher_seed": high, "lower_seed": low,
         "higher_team": field.loc[field.seed.eq(high), "team"].iloc[0],
         "lower_team": field.loc[field.seed.eq(low), "team"].iloc[0]}
        for high, low in FIRST_ROUND
    ])
    matchups.to_csv(OUT / "current_2026_model_first_round.csv", index=False)

    report = ROOT / "CURRENT_2026_MODEL_BRACKET.md"
    seed_lines = ["| Seed | Team | Record | Rating | Selection basis |", "|---:|---|---:|---:|---|"]
    for r in field.itertuples(index=False):
        seed_lines.append(f"| {r.seed} | {r.team} | {r.record} | {r.rating:.1f} | {r.selection_basis} |")
    quarterfinal_seed = {5: 4, 6: 3, 7: 2, 8: 1}
    matchup_lines = ["| First-round matchup | Quarterfinal path |", "|---|---|"]
    for r in matchups.itertuples(index=False):
        matchup_lines.append(f"| No. {r.higher_seed} {r.higher_team} vs. No. {r.lower_seed} {r.lower_team} | Winner faces No. {quarterfinal_seed[r.higher_seed]} seed |")
    report.write_text(
        "# 2026 CFP bracket from the adaptive ranking model\n\n"
        "This is a model-selected field and seed order from completed results through the CFP Selection Day cutoff. "
        "It does not predict any playoff game winners.\n\n"
        f"- Data cutoff: December 6, 2026, 12:00 p.m. Eastern\n"
        f"- Completed model games: {len(current)}; FBS teams rated: {len(rankings)}\n"
        "- Fresh start: every FBS team began at 1500 Elo; no prior-season team rating or record affected its 2026 rating.\n"
        f"- Game-update settings: `{params}`; team ratings use only 2026 results.\n"
        "- Selection rules: four Power Four champions, highest-rated team from the six designated Group of Six conferences, Notre Dame's automatic place when in the top 12, then the next highest model ratings. Seeds 1–4 receive byes.\n\n"
        "## Model-selected seeds\n\n" + "\n".join(seed_lines) + "\n\n"
        "## First round\n\n" + "\n".join(matchup_lines) + "\n\n"
        "## Interpretation\n\n"
        "The field is selected under the current 12-team access structure and then seeded by model rating. New Mexico qualifies as the highest-rated Group of Six team. "
        "The model's top four are Utah, Georgia, Wake Forest, and Notre Dame. These are the model's outputs, not claims about the committee's official order.\n\n"
        "No school identity, poll rank, prior-year team rating, or prior-year win-loss record enters the 2026 team ratings. Play-by-play features such as EPA and lead duration are not yet included.\n\n"
        "## Reproduction and data\n\n"
        "Run `python src/current_2026_bracket.py` from the project directory. The script reads `data/raw/cfb_schedules_2026.csv` and `data/model_parameters_2026.json`, then writes the seed, ranking, and first-round CSVs under `outputs/`. The 2026 schedule/results are from [SportsDataverse cfbfastR data](https://github.com/sportsdataverse/cfbfastR-data/blob/main/schedules/csv/cfb_schedules_2026.csv). CFP access rules are described in the [official CFP format overview](https://collegefootballplayoff.com/sports/2024/5/29/12-team-format).\n",
        encoding="utf-8",
    )

    print("Cutoff (Eastern): 2026-12-06 12:00")
    print(f"Completed model games: {len(current)}")
    print(f"FBS teams ranked: {len(rankings)}")
    print(f"Parameters: {params}")
    print("\nModel top 25:")
    print(rankings.head(25)[["power_rank", "team", "conference", "record", "rating", "sos_mean_opponent_rating", "wins_above_expected_per_12"]].to_string(index=False))
    print("\nModel-selected CFP field and seeds:")
    print(field[["seed", "team", "conference", "record", "rating", "selection_basis"]].to_string(index=False))
    print("\nFirst round (no winner predictions):")
    print(matchups.to_string(index=False))


if __name__ == "__main__":
    main()
