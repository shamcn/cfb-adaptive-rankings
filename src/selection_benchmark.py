#!/usr/bin/env python3
"""Compare selection-time power and résumé profiles with official CFP top-N ranks."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest import ROOT, OUT, RAW, SELECTION_CUTOFFS, Params, canon, run_model

CFP_TOPN = RAW / "cfp_committee_topn_2016_2025.csv"
CFP_FIELD = RAW / "cfp_playoff_fields_2016_2025.csv"


def main() -> None:
    games = pd.read_csv(RAW / "model_games_2015_2025.csv")
    games["date"] = pd.to_datetime(games.date).dt.strftime("%Y-%m-%d")
    feature_path = ROOT / "data" / "player" / "preseason_features_2016_2025.csv"
    feature_df = pd.read_csv(feature_path)
    feature_map = {
        (int(r.season), r.team): (float(r.returning_z), float(r.player_epa_z))
        for r in feature_df.itertuples(index=False)
    }
    config = json.loads((OUT / "metrics.json").read_text())["configuration"]
    p_base = Params(**config["base_comparison_parameters"])
    p_roster = Params(**config["selected_parameters"])
    weights = config["selected_roster_weights_elo_points_per_season_z_score"]
    models = {
        "adaptive_prior_margin": (p_base, None, 0.0, 0.0),
        "adaptive_returning_production": (p_roster, feature_map, float(weights["returning_production"]), float(weights["returning_player_epa"])),
    }
    prediction_frames = []
    snapshot_frames = []
    for name, (params, fmap, rw, pw) in models.items():
        pred, snap = run_model(
            games, params, cutoff_by_season=SELECTION_CUTOFFS,
            feature_map=fmap, returning_weight=rw, player_weight=pw,
        )
        pred["model"] = name
        snap["model"] = name
        prediction_frames.append(pred)
        snapshot_frames.append(snap)
    predictions = pd.concat(prediction_frames, ignore_index=True)
    snapshots = pd.concat(snapshot_frames, ignore_index=True)

    # Profile every team from the same prediction-time model. WAE is the sum of
    # actual minus expected wins; SOS is mean opponent pregame rating.
    profile_rows = []
    for model, pred in predictions.groupby("model"):
        for season, season_games in pred.groupby("season"):
            cutoff = SELECTION_CUTOFFS.get(int(season))
            if cutoff is None:
                continue
            season_games = season_games[season_games.date.le(cutoff)]
            agg: dict[str, dict] = {}
            for g in season_games.itertuples(index=False):
                p_home = float(g.p_home)
                sides = [
                    (g.home_team, g.away_team, float(g.actual_home), p_home, float(g.pre_away_rating)),
                    (g.away_team, g.home_team, 1.0 - float(g.actual_home), 1.0 - p_home, float(g.pre_home_rating)),
                ]
                for team, opponent, outcome, expected, opp_rating in sides:
                    if team == "LOWER_DIV":
                        continue
                    row = agg.setdefault(team, {"wins": 0.0, "losses": 0, "ties": 0, "expected_wins": 0.0, "sos_sum": 0.0, "games": 0})
                    row["wins"] += float(outcome == 1.0)
                    row["losses"] += int(outcome == 0.0)
                    row["ties"] += int(outcome == 0.5)
                    row["expected_wins"] += expected
                    row["sos_sum"] += opp_rating
                    row["games"] += 1
            rates = snapshots[(snapshots.model.eq(model)) & snapshots.season.eq(int(season))].copy()
            rates["power_rank"] = rates.rating.rank(method="min", ascending=False).astype(int)
            rate_map = rates.set_index("team")["rating"].to_dict()
            for team, values in agg.items():
                game_count = int(values["games"])
                wins = int(values["wins"])
                ties = int(values["ties"])
                pct = (values["wins"] + 0.5 * ties) / game_count
                profile_rows.append({
                    "season": int(season), "date": cutoff, "model": model, "team": team,
                    "record": f"{wins}-{values['losses']}" + (f"-{ties}" if ties else ""),
                    "games": game_count, "win_pct": pct,
                    "power_rating": float(rate_map.get(team, np.nan)),
                    "strength_of_schedule": values["sos_sum"] / game_count,
                    "wins_above_expectation": values["wins"] + 0.5 * ties - values["expected_wins"],
                    "resume_overperformance_12_game_equivalent": 12.0 * (values["wins"] + 0.5 * ties - values["expected_wins"]) / game_count,
                })
    profiles = pd.DataFrame(profile_rows)
    profiles["power_rank"] = profiles.groupby(["season", "model"]).power_rating.rank(method="min", ascending=False).astype(int)
    profiles["record_rank"] = profiles.groupby(["season", "model"]).win_pct.rank(method="min", ascending=False).astype(int)
    profiles["sos_rank"] = profiles.groupby(["season", "model"]).strength_of_schedule.rank(method="min", ascending=False).astype(int)
    profiles["resume_rank"] = profiles.groupby(["season", "model"]).resume_overperformance_12_game_equivalent.rank(method="min", ascending=False).astype(int)
    profiles.to_csv(OUT / "selection_day_profiles.csv", index=False)

    official = pd.read_csv(CFP_TOPN)
    official["team_key"] = official.team.map(canon)
    profiles["team_key"] = profiles.team.map(canon)
    comparisons = []
    for season, committee in official.groupby("season"):
        n = int(committee.committee_rank.max())
        for model, model_rows in profiles[profiles.season.eq(int(season))].groupby("model"):
            joined = committee.merge(model_rows, on=["season", "team_key"], how="left", suffixes=("_cfp", "_model"))
            missing = joined[joined.power_rank.isna()].team_cfp.tolist()
            if missing:
                raise ValueError(f"No team mapping for {season}: {missing}")
            model_power_top = set(model_rows.nsmallest(n, "power_rank").team_key)
            model_resume_top = set(model_rows.nsmallest(n, "resume_rank").team_key)
            committee_set = set(joined.team_key)
            power_ranks = joined.power_rank.astype(float)
            resume_ranks = joined.resume_rank.astype(float)
            cfp_ranks = joined.committee_rank.astype(float)
            comparisons.append({
                "season": int(season), "selection_size": n, "model": model,
                "power_topn_matches": len(committee_set & model_power_top),
                "power_topn_recall": len(committee_set & model_power_top) / n,
                "power_topn_spearman": cfp_ranks.corr(power_ranks, method="spearman"),
                "power_mean_absolute_rank_error_on_committee_topn": float((cfp_ranks - power_ranks).abs().mean()),
                "resume_topn_matches": len(committee_set & model_resume_top),
                "resume_topn_recall": len(committee_set & model_resume_top) / n,
                "resume_topn_spearman": cfp_ranks.corr(resume_ranks, method="spearman"),
                "resume_mean_absolute_rank_error_on_committee_topn": float((cfp_ranks - resume_ranks).abs().mean()),
            })
    detail = pd.DataFrame(comparisons)
    detail.to_csv(OUT / "committee_topn_comparison.csv", index=False)
    detail["era"] = np.where(detail.season.le(2023), "four-team era", "12-team era")
    summary = detail.groupby(["era", "model"], as_index=False).agg(
        seasons=("season", "count"), selection_size=("selection_size", "mean"),
        power_topn_matches_avg=("power_topn_matches", "mean"),
        power_topn_recall_avg=("power_topn_recall", "mean"),
        power_topn_spearman_avg=("power_topn_spearman", "mean"),
        resume_topn_matches_avg=("resume_topn_matches", "mean"),
        resume_topn_recall_avg=("resume_topn_recall", "mean"),
        resume_topn_spearman_avg=("resume_topn_spearman", "mean"),
    )
    summary.to_csv(OUT / "committee_comparison_summary.csv", index=False)

    # Actual playoff participants are a separate target from committee top-N
    # rank, particularly after the field expanded and conference-champion
    # access rules began changing who qualifies.
    field = pd.read_csv(CFP_FIELD)
    field["team_key"] = field.team.map(canon)
    field_rows = []
    for season, entrants in field.groupby("season"):
        n = len(entrants)
        for model, model_rows in profiles[profiles.season.eq(int(season))].groupby("model"):
            joined = entrants.merge(model_rows, on=["season", "team_key"], how="left", suffixes=("_field", "_model"))
            missing = joined[joined.power_rank.isna()].team_field.tolist()
            if missing:
                raise ValueError(f"No playoff team mapping for {season}: {missing}")
            actual_set = set(joined.team_key)
            power_top = set(model_rows.nsmallest(n, "power_rank").team_key)
            resume_top = set(model_rows.nsmallest(n, "resume_rank").team_key)
            field_rows.append({
                "season": int(season), "field_size": n, "model": model,
                "evaluation_period": "training-era descriptive" if season <= 2022 else ("validation" if season == 2023 else "held-out test"),
                "power_field_matches": len(actual_set & power_top),
                "power_field_recall": len(actual_set & power_top) / n,
                "power_omissions": "; ".join(sorted(actual_set - power_top)),
                "power_extra_teams": "; ".join(sorted(power_top - actual_set)),
                "resume_field_matches": len(actual_set & resume_top),
                "resume_field_recall": len(actual_set & resume_top) / n,
                "resume_omissions": "; ".join(sorted(actual_set - resume_top)),
                "resume_extra_teams": "; ".join(sorted(resume_top - actual_set)),
            })
    field_detail = pd.DataFrame(field_rows)
    field_detail.to_csv(OUT / "playoff_field_comparison.csv", index=False)
    field_summary = field_detail.groupby(["evaluation_period", "model"], as_index=False).agg(
        seasons=("season", "count"), entrants=("field_size", "sum"),
        power_matches=("power_field_matches", "sum"), power_recall=("power_field_recall", "mean"),
        resume_matches=("resume_field_matches", "sum"), resume_recall=("resume_field_recall", "mean"),
    )
    field_summary.to_csv(OUT / "playoff_field_summary.csv", index=False)
    print("Season-by-season committee top-N comparison:\n", detail.to_string(index=False))
    print("\nSummary:\n", summary.to_string(index=False))
    print("\nActual playoff field comparison:\n", field_detail.to_string(index=False))
    print("\nPlayoff field summary:\n", field_summary.to_string(index=False))
    print("\nOutputs written: selection_day_profiles.csv, committee_topn_comparison.csv, committee_comparison_summary.csv, playoff_field_comparison.csv, playoff_field_summary.csv")


if __name__ == "__main__":
    main()
