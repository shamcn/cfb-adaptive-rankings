#!/usr/bin/env python3
"""Walk-forward backtest for an adaptive, schedule-aware FBS rating prototype."""
from __future__ import annotations

import itertools
import json
import math
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"
HIST_URL = "https://raw.githubusercontent.com/dalluram2011/cfb-scores-2002-2024/main/data/processed/games_for_tableau_clean.csv"
SEASON_URL = "https://raw.githubusercontent.com/jackwarfield/cfb_rankings/main/games{year}.csv"
TEAM_INFO_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/cfb_team_info/cfb_team_info_{year}.parquet"
RETURNING_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/cfb_returning_production/cfb_returning_production_{year}.parquet"
ROSTER_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_cfb_rosters/cfb_rosters_{year}.csv.gz"
PLAYER_USAGE_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_cfb_usage_players/usage_players_{year}.csv"
TRAIN = set(range(2016, 2023))
VALIDATION = {2023}
TEST = {2024, 2025}
CHAMPIONS = {
    2016: "Clemson", 2017: "Alabama", 2018: "Clemson", 2019: "LSU",
    2020: "Alabama", 2021: "Georgia", 2022: "Georgia", 2023: "Michigan",
    2024: "Ohio State", 2025: "Indiana",
}
SELECTION_CUTOFFS = {
    2016: "2016-12-04", 2017: "2017-12-03", 2018: "2018-12-02",
    2019: "2019-12-08", 2020: "2020-12-20", 2021: "2021-12-05",
    2022: "2022-12-04", 2023: "2023-12-03", 2024: "2024-12-08",
    2025: "2025-12-07",
}

ALIASES = {
    "Appalachian State": "App State", "Hawaii": "Hawai'i", "Hawai’i": "Hawai'i",
    "San Jose State": "San José State", "San José St.": "San José State",
    "Miami (FL)": "Miami", "Miami (OH)": "Miami (OH)",
    "Florida International": "Florida International", "FIU": "Florida International",
    "Massachusetts": "Massachusetts", "UMass": "Massachusetts",
    "UT San Antonio": "UTSA", "UTSA": "UTSA", "Texas-San Antonio": "UTSA",
    "Connecticut": "UConn", "UConn": "UConn", "USF": "South Florida",
    "South Florida": "South Florida", "UL-Lafayette": "Louisiana",
    "Louisiana-Lafayette": "Louisiana", "Louisiana Lafayette": "Louisiana",
    "UL-Monroe": "Louisiana Monroe", "UL Monroe": "Louisiana Monroe",
    "UAB": "UAB", "Southern Mississippi": "Southern Miss", "Southern Miss": "Southern Miss",
    "San Jose State": "San José State", "Sam Houston State": "Sam Houston",
    "Miami University": "Miami (OH)", "Pittsburgh": "Pittsburgh", "Pitt": "Pittsburgh",
    "Mississippi": "Ole Miss", "Ole Miss": "Ole Miss",
}


def canon(name: str) -> str:
    name = str(name).strip()
    return ALIASES.get(name, name)


def download(url: str, target: Path) -> None:
    if target.exists() and target.stat().st_size > 100:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "adaptive-cfb-backtest/0.1"})
    with urllib.request.urlopen(request, timeout=45) as response:
        target.write_bytes(response.read())


def download_many(items: list[tuple[str, Path]]) -> None:
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda item: download(item[0], item[1]), items))


def load_games() -> pd.DataFrame:
    downloads = [(HIST_URL, RAW / "historical_scores_2002_2024.csv")]
    downloads += [(SEASON_URL.format(year=year), RAW / f"games{year}.csv") for year in range(2020, 2026)]
    downloads += [(TEAM_INFO_URL.format(year=year), RAW / "team_info" / f"cfb_team_info_{year}.parquet") for year in range(2015, 2026)]
    download_many(downloads)
    team_infos = {}
    for year in range(2015, 2026):
        target = RAW / "team_info" / f"cfb_team_info_{year}.parquet"
        team_infos[year] = pd.read_parquet(target)

    def mappings(year: int):
        info = team_infos[year]
        id_to_school = {}
        name_to_school = {}
        fbs = set()
        for r in info.itertuples(index=False):
            school = canon(r.school)
            tid = int(r.team_id)
            id_to_school[tid] = school
            if str(r.classification).lower() == "fbs": fbs.add(school)
            for raw_name in [r.school, getattr(r, "alt_name1", None), getattr(r, "alt_name2", None), getattr(r, "alt_name3", None)]:
                if pd.notna(raw_name):
                    name_to_school[str(raw_name).strip().casefold()] = school
                    name_to_school[canon(raw_name).casefold()] = school
        return id_to_school, name_to_school, fbs

    maps = {year: mappings(year) for year in range(2015, 2026)}

    hist = pd.read_csv(RAW / "historical_scores_2002_2024.csv")
    hist = hist[hist.season.between(2015, 2019) | hist.season.eq(2022)].copy()
    hist = hist.rename(columns={
        "home_points": "home_score", "away_points": "away_score",
        "neutral_site": "neutral", "date": "date",
    })
    hist["home_team"] = hist.apply(lambda r: maps[int(r.season)][1].get(str(r.home_team).strip().casefold(), maps[int(r.season)][1].get(canon(r.home_team).casefold(), canon(r.home_team))), axis=1)
    hist["away_team"] = hist.apply(lambda r: maps[int(r.season)][1].get(str(r.away_team).strip().casefold(), maps[int(r.season)][1].get(canon(r.away_team).casefold(), canon(r.away_team))), axis=1)
    hist["source"] = "historical-score-file"

    modern = []
    fbs_by_year: dict[int, set[str]] = {}
    for year in range(2020, 2026):
        d = pd.read_csv(RAW / f"games{year}.csv", comment="#")
        if d.empty:
            continue
        d = d.dropna(subset=["home_points", "away_points"]).copy()
        d["home_team"] = d.home_team.map(canon)
        d["away_team"] = d.away_team.map(canon)
        fbs = set(d.loc[d.home_level.eq("fbs"), "home_team"]) | set(d.loc[d.away_level.eq("fbs"), "away_team"])
        fbs_by_year[year] = fbs
        d = d.rename(columns={"home_points": "home_score", "away_points": "away_score", "start_date": "date", "neutral_site": "neutral"})
        d["date"] = pd.to_datetime(d.date, utc=True).dt.strftime("%Y-%m-%d")
        d["source"] = f"season-file-{year}"
        d["season"] = year
        modern.append(d[["date", "season", "home_id", "home_team", "away_id", "away_team", "home_score", "away_score", "neutral", "source", "home_level", "away_level"]])

    # Historical FBS/FCS membership comes from year-specific team classifications.
    historical = []
    for row in hist.itertuples(index=False):
        y = int(row.season)
        members = maps[y][2]
        h, a = canon(row.home_team), canon(row.away_team)
        hf, af = h in members, a in members
        if not (hf or af):
            continue
        historical.append({
            "date": pd.Timestamp(row.date).strftime("%Y-%m-%d"), "season": y,
            "home_team": h if hf else "LOWER_DIV", "away_team": a if af else "LOWER_DIV",
            "home_score": float(row.home_score), "away_score": float(row.away_score),
            "neutral": bool(row.neutral), "source": "historical-score-file",
            "home_fbs": hf, "away_fbs": af,
        })
    hist_fbs = pd.DataFrame(historical)

    modern_df = pd.concat(modern, ignore_index=True)
    modern_rows = []
    for row in modern_df.itertuples(index=False):
        hf, af = row.home_level == "fbs", row.away_level == "fbs"
        if not (hf or af):
            continue
        id_to_school = maps[int(row.season)][0]
        h_id = int(row.home_id) if pd.notna(row.home_id) else -1
        a_id = int(row.away_id) if pd.notna(row.away_id) else -1
        modern_rows.append({
            "date": row.date, "season": int(row.season),
            "home_team": id_to_school.get(h_id, canon(row.home_team)) if hf else "LOWER_DIV",
            "away_team": id_to_school.get(a_id, canon(row.away_team)) if af else "LOWER_DIV",
            "home_score": float(row.home_score), "away_score": float(row.away_score),
            "neutral": bool(row.neutral), "source": row.source,
            "home_fbs": hf, "away_fbs": af,
        })
    modern_fbs = pd.DataFrame(modern_rows)
    games = pd.concat([hist_fbs, modern_fbs], ignore_index=True)
    games["date"] = pd.to_datetime(games.date, errors="coerce").dt.strftime("%Y-%m-%d")
    games = games.dropna(subset=["date", "home_score", "away_score"])
    games = games[games.season.between(2015, 2025)].copy()
    games["home_score"] = games.home_score.astype(int)
    games["away_score"] = games.away_score.astype(int)
    games["margin"] = games.home_score - games.away_score
    games["actual_home"] = (games.margin > 0).astype(float) + (games.margin == 0).astype(float) * 0.5
    games = games.drop_duplicates(["season", "date", "home_team", "away_team", "home_score", "away_score"])
    games = games.sort_values(["season", "date", "home_team", "away_team"]).reset_index(drop=True)
    RAW.mkdir(parents=True, exist_ok=True)
    games.to_csv(RAW / "model_games_2015_2025.csv", index=False)
    return games


def load_preseason_features() -> pd.DataFrame:
    """Build season-start roster features from prior-year player production and season roster."""
    downloads = []
    for season in range(2016, 2026):
        downloads += [
            (RETURNING_URL.format(year=season), ROOT / "data" / "player" / f"cfb_returning_production_{season}.parquet"),
            (ROSTER_URL.format(year=season), ROOT / "data" / "player" / f"cfb_rosters_{season}.csv.gz"),
            (PLAYER_USAGE_URL.format(year=season - 1), ROOT / "data" / "player" / f"usage_players_{season-1}.csv"),
        ]
    download_many(downloads)
    rows = []
    for season in range(2016, 2026):
        info_path = RAW / "team_info" / f"cfb_team_info_{season}.parquet"
        info = pd.read_parquet(info_path)
        info = info[info.classification.astype(str).str.lower().eq("fbs")].copy()
        id_to_school = {int(r.team_id): canon(r.school) for r in info.itertuples(index=False)}
        returning_path = ROOT / "data" / "player" / f"cfb_returning_production_{season}.parquet"
        roster_path = ROOT / "data" / "player" / f"cfb_rosters_{season}.csv.gz"
        usage_path = ROOT / "data" / "player" / f"usage_players_{season-1}.csv"
        ret = pd.read_parquet(returning_path)
        ret["team_id"] = pd.to_numeric(ret.team_id, errors="coerce").astype("Int64")
        ret = ret[ret.team_id.isin(set(id_to_school))]
        rp = ret.set_index("team_id").overall_returning.to_dict()

        roster = pd.read_csv(roster_path, compression="gzip", low_memory=False)
        roster["team_id"] = pd.to_numeric(roster.team_id, errors="coerce").astype("Int64")
        roster["athlete_id"] = pd.to_numeric(roster.athlete_id, errors="coerce").astype("Int64")
        roster = roster[roster.division.astype(str).str.lower().eq("fbs") & roster.team_id.isin(set(id_to_school))].dropna(subset=["athlete_id"])
        usage = pd.read_csv(usage_path)
        usage["player_id"] = pd.to_numeric(usage.player_id, errors="coerce").astype("Int64")
        usage["epa"] = pd.to_numeric(usage.epa, errors="coerce").fillna(0.0)
        usage = usage.dropna(subset=["player_id"]).groupby("player_id", as_index=False).epa.sum()
        joined = roster[["team_id", "athlete_id"]].merge(usage, left_on="athlete_id", right_on="player_id", how="left")
        joined["epa"] = joined.epa.fillna(0.0)
        player_value = joined.groupby("team_id").epa.sum().to_dict()

        for team_id, school in id_to_school.items():
            rows.append({
                "season": season, "team_id": team_id, "team": school,
                "overall_returning": float(rp.get(team_id, np.nan)) if pd.notna(rp.get(team_id, np.nan)) else np.nan,
                "roster_player_epa": float(player_value.get(team_id, 0.0)),
                "matched_prior_players": int(joined.loc[joined.team_id.eq(team_id) & joined.epa.ne(0), "athlete_id"].nunique()),
            })
    features = pd.DataFrame(rows)
    for col, zcol in [("overall_returning", "returning_z"), ("roster_player_epa", "player_epa_z")]:
        features[col] = features.groupby("season")[col].transform(lambda x: x.fillna(x.mean()))
        features[zcol] = features.groupby("season")[col].transform(lambda x: (x - x.mean()) / (x.std(ddof=0) or 1.0))
        features[zcol] = features[zcol].replace([np.inf, -np.inf], 0.0).fillna(0.0)
    features.to_csv(ROOT / "data" / "player" / "preseason_features_2016_2025.csv", index=False)
    return features


@dataclass(frozen=True)
class Params:
    k: float
    carry: float
    home: float
    margin_weight: float
    lower_rating: float


def win_prob(diff: float) -> float:
    return 1.0 / (1.0 + 10.0 ** (-diff / 400.0))


def margin_multiplier(margin: int, weight: float) -> float:
    if weight <= 0 or margin == 0:
        return 1.0
    # Capped to reduce incentives for running up the score.
    m = min(abs(int(margin)), 21)
    return min(2.5, 1.0 + weight * math.log1p(m))


def prepare_schedule(games: pd.DataFrame):
    day_groups = []
    for (season, date), day in games.groupby(["season", "date"], sort=True):
        day_groups.append((int(season), date, list(day.itertuples(index=False))))
    teams_by_season = {}
    for season, _, rows in day_groups:
        teams = teams_by_season.setdefault(season, set())
        for row in rows:
            if row.home_team != "LOWER_DIV": teams.add(row.home_team)
            if row.away_team != "LOWER_DIV": teams.add(row.away_team)
    return day_groups, teams_by_season


def run_model(games: pd.DataFrame, params: Params, score_seasons: set[int] | None = None,
              cutoff_by_season: dict[int, str] | None = None, prepared=None,
              through_season: int | None = None, feature_map=None,
              returning_weight: float = 0.0, player_weight: float = 0.0):
    ratings: dict[str, float] = {}
    predictions: list[dict] = []
    snapshots: list[dict] = []
    if prepared is None:
        prepared = prepare_schedule(games)
    day_groups, teams_by_season = prepared
    all_seasons = sorted(teams_by_season)
    prior_final: dict[str, float] = {}
    for season in all_seasons:
        if through_season is not None and season > through_season:
            break
        teams = teams_by_season[season]
        ratings = {}
        for t in teams:
            r_z, p_z = (feature_map or {}).get((season, t), (0.0, 0.0))
            ratings[t] = 1500.0 + params.carry * (prior_final.get(t, 1500.0) - 1500.0) + returning_weight * r_z + player_weight * p_z
        games_played = {t: 0 for t in teams}
        lower = params.lower_rating
        # Predict all games on the same calendar date before applying any result from that date.
        for day_season, date, day in day_groups:
            if day_season != season:
                continue
            date_predictions = []
            for row in day:
                h, a = row.home_team, row.away_team
                rh = ratings.get(h, lower) if h != "LOWER_DIV" else lower
                ra = ratings.get(a, lower) if a != "LOWER_DIV" else lower
                home_edge = 0.0 if bool(row.neutral) else params.home
                p = win_prob(rh - ra + home_edge)
                date_predictions.append({
                    "season": int(season), "date": date, "home_team": h, "away_team": a,
                    "home_score": int(row.home_score), "away_score": int(row.away_score),
                    "actual_home": float(row.actual_home), "p_home": p,
                    "pre_home_rating": rh, "pre_away_rating": ra,
                    "home_games_before": games_played.get(h, 0), "away_games_before": games_played.get(a, 0),
                    "source": row.source,
                })
            if score_seasons is None or season in score_seasons:
                predictions.extend(date_predictions)
            for row, pred in zip(day, date_predictions):
                h, a = row.home_team, row.away_team
                actual, p = float(row.actual_home), pred["p_home"]
                mult = margin_multiplier(row.margin, params.margin_weight)
                delta = params.k * mult * (actual - p)
                if h != "LOWER_DIV":
                    ratings[h] = ratings.get(h, 1500.0) + delta
                if a != "LOWER_DIV":
                    ratings[a] = ratings.get(a, 1500.0) - delta
                if h != "LOWER_DIV":
                    games_played[h] = games_played.get(h, 0) + 1
                if a != "LOWER_DIV":
                    games_played[a] = games_played.get(a, 0) + 1
            if cutoff_by_season and season in cutoff_by_season and date <= cutoff_by_season[season]:
                snapshots = [r for r in snapshots if r["season"] != int(season)]
                for team, rating in ratings.items():
                    snapshots.append({"season": int(season), "date": date, "team": team, "rating": rating})
        prior_final = ratings.copy()
    return pd.DataFrame(predictions), pd.DataFrame(snapshots)


def metrics(pred: pd.DataFrame) -> dict:
    if pred.empty:
        return {"n": 0, "brier": None, "log_loss": None, "accuracy": None}
    y = pred.actual_home.to_numpy(dtype=float)
    p = np.clip(pred.p_home.to_numpy(dtype=float), 1e-8, 1 - 1e-8)
    correct = ((p >= 0.5) == (y >= 0.5))
    return {
        "n": int(len(pred)),
        "brier": float(np.mean((p - y) ** 2)),
        "log_loss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))),
        "accuracy": float(correct.mean()),
        "mean_predicted_home_win": float(p.mean()),
        "actual_home_win_rate": float(y.mean()),
    }


def param_grid():
    for k, carry, home, margin_weight, lower in itertools.product(
        [16.0, 24.0, 32.0, 40.0, 48.0, 56.0],
        [0.20, 0.40, 0.60, 0.80, 1.00],
        [40.0, 60.0, 80.0],
        [0.0, 0.20, 0.40, 0.60],
        [900.0, 1000.0, 1100.0],
    ):
        yield Params(k, carry, home, margin_weight, lower)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    games = load_games()
    feature_df = load_preseason_features()
    feature_map = {
        (int(r.season), r.team): (float(r.returning_z), float(r.player_epa_z))
        for r in feature_df.itertuples(index=False)
    }
    if not (set(range(2016, 2026)) <= set(games.season.unique())):
        raise RuntimeError("One or more target seasons have no loaded games")
    prepared = prepare_schedule(games)

    search = []
    for i, p in enumerate(param_grid(), 1):
        pred, _ = run_model(games, p, score_seasons=TRAIN, prepared=prepared, through_season=2022)
        met = metrics(pred)
        search.append({**p.__dict__, **met})
    search_df = pd.DataFrame(search).sort_values(["brier", "log_loss"]).reset_index(drop=True)
    search_df.to_csv(OUT / "parameter_search_base.csv", index=False)
    best_base = Params(**{k: float(search_df.iloc[0][k]) for k in Params.__dataclass_fields__})

    # Select preseason roster-effect weights using only the training seasons.
    feature_search = []
    for returning_weight, player_weight in itertools.product([-100.0, -50.0, 0.0, 50.0, 100.0], repeat=2):
        pred, _ = run_model(games, best_base, score_seasons=TRAIN, prepared=prepared, through_season=2022,
                            feature_map=feature_map, returning_weight=returning_weight, player_weight=player_weight)
        feature_search.append({"returning_weight": returning_weight, "player_weight": player_weight, **metrics(pred)})
    feature_search_df = pd.DataFrame(feature_search).sort_values(["brier", "log_loss", "returning_weight", "player_weight"]).reset_index(drop=True)
    feature_search_df.to_csv(OUT / "roster_parameter_search.csv", index=False)
    best_returning = float(feature_search_df.iloc[0].returning_weight)
    best_player = float(feature_search_df.iloc[0].player_weight)

    # Refit the Elo dynamics with the training-selected roster weights, then
    # reselect those weights once with the refined dynamics. Test seasons remain untouched.
    refinement = []
    for p in param_grid():
        pred, _ = run_model(games, p, score_seasons=TRAIN, prepared=prepared, through_season=2022,
                            feature_map=feature_map, returning_weight=best_returning, player_weight=best_player)
        refinement.append({**p.__dict__, **metrics(pred)})
    refinement_df = pd.DataFrame(refinement).sort_values(["brier", "log_loss"]).reset_index(drop=True)
    refinement_df.to_csv(OUT / "parameter_search.csv", index=False)
    best = Params(**{k: float(refinement_df.iloc[0][k]) for k in Params.__dataclass_fields__})
    feature_search = []
    for returning_weight, player_weight in itertools.product([-100.0, -50.0, 0.0, 50.0, 100.0], repeat=2):
        pred, _ = run_model(games, best, score_seasons=TRAIN, prepared=prepared, through_season=2022,
                            feature_map=feature_map, returning_weight=returning_weight, player_weight=player_weight)
        feature_search.append({"returning_weight": returning_weight, "player_weight": player_weight, **metrics(pred)})
    feature_search_df = pd.DataFrame(feature_search).sort_values(["brier", "log_loss", "returning_weight", "player_weight"]).reset_index(drop=True)
    feature_search_df.to_csv(OUT / "roster_parameter_search.csv", index=False)
    best_returning = float(feature_search_df.iloc[0].returning_weight)
    best_player = float(feature_search_df.iloc[0].player_weight)

    # Walk-forward validation and test sets use parameters selected only on 2016–2022.
    dyn, _ = run_model(games, best_base, score_seasons=VALIDATION | TEST, prepared=prepared)
    roster_dyn, _ = run_model(games, best, score_seasons=VALIDATION | TEST, prepared=prepared,
                              feature_map=feature_map, returning_weight=best_returning, player_weight=best_player)
    returning_only, _ = run_model(games, best, score_seasons=VALIDATION | TEST, prepared=prepared,
                                  feature_map=feature_map, returning_weight=best_returning, player_weight=0.0)
    player_only, _ = run_model(games, best, score_seasons=VALIDATION | TEST, prepared=prepared,
                               feature_map=feature_map, returning_weight=0.0, player_weight=best_player)
    zero_prior = Params(best_base.k, 0.0, best_base.home, best_base.margin_weight, best_base.lower_rating)
    current_only, _ = run_model(games, zero_prior, score_seasons=VALIDATION | TEST, prepared=prepared)
    no_margin_params = Params(best_base.k, best_base.carry, best_base.home, 0.0, best_base.lower_rating)
    no_margin, _ = run_model(games, no_margin_params, score_seasons=VALIDATION | TEST, prepared=prepared)

    # Home-field-only probability is learned from training games and kept fixed.
    train_games, _ = run_model(games, best_base, score_seasons=TRAIN, prepared=prepared, through_season=2022)
    train_home_rate = float(train_games.actual_home.mean())
    home_baseline = dyn.copy()
    home_baseline["p_home"] = train_home_rate
    outcome_baseline = dyn.copy()
    outcome_baseline["p_home"] = 0.5

    def add_model(df: pd.DataFrame, name: str) -> pd.DataFrame:
        z = df.copy(); z["model"] = name; return z

    predictions = pd.concat([
        add_model(dyn, "adaptive_prior_margin"),
        add_model(roster_dyn, "adaptive_returning_production"),
        add_model(returning_only, "returning_production_only"),
        add_model(player_only, "returning_player_epa_only"),
        add_model(current_only, "current_season_only_margin"),
        add_model(no_margin, "adaptive_prior_no_margin"),
        add_model(home_baseline, "training_home_rate"),
        add_model(outcome_baseline, "coin_flip"),
    ], ignore_index=True)
    predictions.to_csv(OUT / "game_predictions.csv", index=False)

    metrics_rows = []
    for split, years in [("validation_2023", VALIDATION), ("test_2024_2025", TEST), ("all_held_out", VALIDATION | TEST)]:
        for model, sub in predictions[predictions.season.isin(years)].groupby("model"):
            metrics_rows.append({"split": split, "model": model, **metrics(sub)})
    metric_df = pd.DataFrame(metrics_rows)
    metric_df.to_csv(OUT / "metrics.csv", index=False)

    phase_rows = []
    for model, sub in predictions[predictions.model.isin(["adaptive_prior_margin", "adaptive_returning_production", "returning_production_only", "returning_player_epa_only", "current_season_only_margin", "adaptive_prior_no_margin"]) & predictions.season.isin(TEST)].groupby("model"):
        sub = sub.copy()
        sub["avg_team_games_before"] = (sub.home_games_before + sub.away_games_before) / 2
        sub["experience_band"] = pd.cut(
            sub.avg_team_games_before, bins=[-0.01, 3, 7, 100], labels=["early: 0–3", "middle: 4–7", "late: 8+"]
        )
        for band, part in sub.groupby("experience_band", observed=True):
            phase_rows.append({"model": model, "phase": str(band), **metrics(part)})
    phase_df = pd.DataFrame(phase_rows)
    phase_df.to_csv(OUT / "phase_metrics.csv", index=False)

    _, snapshots_base = run_model(games, best_base, cutoff_by_season=SELECTION_CUTOFFS, prepared=prepared)
    _, snapshots_roster = run_model(games, best, cutoff_by_season=SELECTION_CUTOFFS, prepared=prepared,
                                    feature_map=feature_map, returning_weight=best_returning, player_weight=best_player)
    snapshots_base["model"] = "adaptive_prior_margin"
    snapshots_roster["model"] = "adaptive_returning_production"
    snapshots = pd.concat([snapshots_base, snapshots_roster], ignore_index=True)
    if snapshots.empty:
        raise RuntimeError("No ranking snapshots were produced")
    snapshots["rank"] = snapshots.groupby(["model", "season"]).rating.rank(method="min", ascending=False).astype(int)
    records = []
    for row in snapshots.itertuples(index=False):
        played = games[(games.season.eq(row.season)) & (games.date.le(row.date)) & ((games.home_team.eq(row.team)) | (games.away_team.eq(row.team)))]
        wins = losses = ties = 0
        for game in played.itertuples(index=False):
            is_home = game.home_team == row.team
            result = game.actual_home if is_home else 1.0 - game.actual_home
            if result == 1.0: wins += 1
            elif result == 0.5: ties += 1
            else: losses += 1
        records.append(f"{wins}-{losses}" + (f"-{ties}" if ties else ""))
    snapshots["record"] = records
    snapshots.to_csv(OUT / "selection_day_ratings.csv", index=False)
    snapshots[(snapshots.model.eq("adaptive_returning_production")) & snapshots["rank"].le(25)].sort_values(["season", "rank"]).to_csv(OUT / "selection_day_top25.csv", index=False)
    champion_rows = []
    for model in ["adaptive_prior_margin", "adaptive_returning_production"]:
        for year, champion in CHAMPIONS.items():
            s = snapshots[snapshots.season.eq(year) & snapshots.model.eq(model)].copy()
            row = s[s.team.eq(canon(champion))]
            if row.empty:
                champion_rows.append({"model": model, "season": year, "champion": champion, "rank": None, "rating": None, "cutoff": SELECTION_CUTOFFS[year], "evaluation_period": "training-era descriptive" if year <= 2022 else ("validation" if year == 2023 else "held-out test")})
            else:
                x = row.iloc[0]
                champion_rows.append({"model": model, "season": year, "champion": champion, "rank": int(x["rank"]), "rating": float(x.rating), "cutoff": x.date, "evaluation_period": "training-era descriptive" if year <= 2022 else ("validation" if year == 2023 else "held-out test")})
    champion_df = pd.DataFrame(champion_rows)
    champion_df.to_csv(OUT / "champion_ranks.csv", index=False)

    config = {
        "selected_parameters": best.__dict__,
        "base_comparison_parameters": best_base.__dict__,
        "selected_roster_weights_elo_points_per_season_z_score": {"returning_production": best_returning, "returning_player_epa": best_player},
        "training_seasons": sorted(TRAIN), "validation_seasons": sorted(VALIDATION),
        "test_seasons": sorted(TEST), "training_home_win_rate": train_home_rate,
        "champion_rank_evaluation_note": "Ranks for 2016–2022 are descriptive because their seasons overlap the parameter-tuning period; only 2023 is validation and 2024–2025 are held-out tests.",
        "game_rows_by_season": {str(y): int(n) for y, n in games.groupby("season").size().items()},
        "tested_feature_set": ["prior-season final rating", "current-season win/loss", "home/neutral venue", "capped score margin", "current-roster returning production", "prior-year EPA of current-roster players"],
        "not_tested_yet": ["player availability at kickoff", "coach identity and adjusted coaching effect", "measured leadership/team lift", "defensive player EPA attribution"],
    }
    (OUT / "metrics.json").write_text(json.dumps({"configuration": config, "metrics": metrics_rows, "phase_metrics": phase_rows, "champion_ranks": champion_rows}, indent=2))
    print(json.dumps(config, indent=2))
    print("\nHeld-out metrics:\n", metric_df.to_string(index=False))
    print("\nChampion ranks:\n", champion_df.to_string(index=False))
    print("\nTest metrics by season phase:\n", phase_df.to_string(index=False))
    print("\nSelected roster weights:\n", best_returning, best_player)


if __name__ == "__main__":
    main()
