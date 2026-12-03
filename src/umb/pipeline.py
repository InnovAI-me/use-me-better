"""End-to-end analysis: domains, pattern detection, Inefficiency Index,
recommendation choice, and summary statistics."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .domains import classify
from .patterns import (PATTERNS, RECOMMENDATIONS, conversation_cost_usd, detect,
                       p6_cross_session_repeats, prepare, waste_usd)
from .text import TOKENIZER
from .trends import recommend_process


def inefficiency_index(waste_tokens: float, total_tokens: int) -> float:
    """Share of a session's tokens attributed to detected inefficiency, 0-1."""
    if total_tokens <= 0:
        return 0.0
    return float(min(1.0, waste_tokens / total_tokens))


def choose_recommendation(hits) -> str | None:
    """One tip per session: the pattern with the most waste. More than one tip
    at a time reads as nagging and lowers acceptance."""
    if not hits:
        return None
    quantified = [h for h in hits if h.quantified and h.waste_tokens > 0]
    pool = quantified or hits
    return max(pool, key=lambda h: h.waste_tokens).pattern


def analyze(convs: list[dict], config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    pricing = config["pricing_usd_per_million_tokens"]
    for c in convs:
        prepare(c)
    p6 = p6_cross_session_repeats(convs, config["patterns"]["P6_cross_session_repeat"])

    conv_rows, hit_rows = [], []
    for c in convs:
        hits = detect(c, config) + p6.get(c["id"], [])
        domain = classify(c)
        total = int(sum(c["_tok"]))
        waste = float(sum(h.waste_tokens for h in hits if h.quantified))
        rec = choose_recommendation(hits)
        proc = recommend_process(rec) if rec else None
        n_user = sum(1 for t in c["turns"] if t["role"] == "user")
        conv_rows.append({
            "id": c["id"], "user": c.get("user"), "model": c.get("model"), "domain": domain,
            "user_turns": n_user, "total_tokens": total, "cost_usd": conversation_cost_usd(c, pricing),
            "waste_tokens": waste, "waste_usd": float(sum(waste_usd(c, h, pricing) for h in hits if h.quantified)),
            "inefficiency_index": inefficiency_index(waste, total),
            "patterns": ",".join(sorted({h.pattern for h in hits}, key=lambda p: int(p[1:]))),
            "recommendation": rec, "recommendation_text": RECOMMENDATIONS.get(rec, ""),
            "recommendation_process": proc.name if proc else None,
            "recommendation_process_repo": proc.implementations[0]["full_name"] if proc else None,
        })
        for h in hits:
            hit_rows.append({"id": c["id"], "domain": domain, **h.to_dict(),
                             "waste_usd": waste_usd(c, h, pricing)})
    return pd.DataFrame(conv_rows), pd.DataFrame(hit_rows)


def _user_cluster_bootstrap(conv_df: pd.DataFrame, n_boot: int = 1000, seed: int = 42) -> dict:
    """User-cluster bootstrap 95% confidence intervals (resampling users with
    replacement to account for within-user correlation across sessions)."""
    if len(conv_df) == 0:
        return {}
    df = conv_df.copy()
    df["_user_key"] = df["user"].fillna(df["id"]).astype(str)
    df["_any"] = (df["patterns"] != "").astype(float)
    grp = df.groupby("_user_key", sort=True).agg(
        n=("id", "count"),
        any_sum=("_any", "sum"),
        waste_sum=("waste_tokens", "sum"),
        tok_sum=("total_tokens", "sum"),
        idx_sum=("inefficiency_index", "sum"),
    )
    u_n = grp["n"].to_numpy(dtype=float)
    u_any = grp["any_sum"].to_numpy(dtype=float)
    u_waste = grp["waste_sum"].to_numpy(dtype=float)
    u_tok = grp["tok_sum"].to_numpy(dtype=float)
    u_idx = grp["idx_sum"].to_numpy(dtype=float)
    m = len(u_n)
    if m < 2:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(n_boot, m))
    tot_n = u_n[idx].sum(axis=1)
    tot_tok = np.maximum(1.0, u_tok[idx].sum(axis=1))
    b_any = u_any[idx].sum(axis=1) / tot_n
    b_waste = u_waste[idx].sum(axis=1) / tot_tok
    b_idx = u_idx[idx].sum(axis=1) / tot_n
    return {
        "n_resamples": n_boot,
        "method": "user_cluster_bootstrap",
        "share_with_any_pattern": [float(np.percentile(b_any, 2.5)), float(np.percentile(b_any, 97.5))],
        "token_waste_share": [float(np.percentile(b_waste, 2.5)), float(np.percentile(b_waste, 97.5))],
        "mean_inefficiency_index": [float(np.percentile(b_idx, 2.5)), float(np.percentile(b_idx, 97.5))],
    }


def summarize(conv_df: pd.DataFrame, hit_df: pd.DataFrame) -> dict:
    n = len(conv_df)
    any_hit = (conv_df["patterns"] != "").mean() if n else 0.0
    prevalence = {}
    for p in PATTERNS:
        ids = set(hit_df.loc[hit_df["pattern"] == p, "id"]) if len(hit_df) else set()
        prevalence[p] = len(ids) / n if n else 0.0
    by_domain = (conv_df.groupby("domain").agg(conversations=("id", "count"),
                                                mean_index=("inefficiency_index", "mean"),
                                                waste_share=("waste_tokens", "sum"),
                                                tokens=("total_tokens", "sum"))
                 if n else pd.DataFrame())
    if n:
        by_domain["waste_share"] = by_domain["waste_share"] / by_domain["tokens"].replace(0, np.nan)
        u_df = conv_df.copy()
        u_df["_user_key"] = u_df["user"].fillna(u_df["id"]).astype(str)
        u_df["_any"] = (u_df["patterns"] != "").astype(float)
        u_grp = u_df.groupby("_user_key").agg(
            any_rate=("_any", "mean"),
            any_flag=("_any", "max"),
            mean_idx=("inefficiency_index", "mean"),
        )
        user_level = {
            "share_users_with_any_pattern": float(u_grp["any_flag"].mean()),
            "mean_user_any_pattern_share": float(u_grp["any_rate"].mean()),
            "mean_user_inefficiency_index": float(u_grp["mean_idx"].mean()),
        }
        proc_counts = conv_df["recommendation_process"].dropna()
        proc_counts = proc_counts[proc_counts != ""].value_counts().to_dict() if len(proc_counts) else {}
    else:
        user_level = {}
        proc_counts = {}
    return {
        "tokenizer": TOKENIZER,
        "conversations": int(n),
        "users": int(conv_df["user"].nunique()) if n else 0,
        "total_tokens": int(conv_df["total_tokens"].sum()) if n else 0,
        "share_with_any_pattern": float(any_hit),
        "token_waste_share": float(conv_df["waste_tokens"].sum() / max(1, conv_df["total_tokens"].sum())) if n else 0.0,
        "mean_inefficiency_index": float(conv_df["inefficiency_index"].mean()) if n else 0.0,
        "median_inefficiency_index": float(conv_df["inefficiency_index"].median()) if n else 0.0,
        "total_cost_usd": float(conv_df["cost_usd"].sum()) if n else 0.0,
        "total_waste_usd": float(conv_df["waste_usd"].sum()) if n else 0.0,
        "bootstrap_ci_95": _user_cluster_bootstrap(conv_df) if n else {},
        "user_level": user_level,
        "process_recommendations": {str(k): int(v) for k, v in proc_counts.items()},
        "prevalence": prevalence,
        "by_domain": json.loads(by_domain.reset_index().to_json(orient="records")) if n else [],
        "top_recommendation": (conv_df["recommendation"].dropna().value_counts().idxmax()
                               if n and conv_df["recommendation"].notna().any() else None),
    }


def write_outputs(conv_df, hit_df, summary, out_dir: str | Path) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    conv_df.to_csv(out / "conversations.csv", index=False)
    hit_df.to_csv(out / "hits.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
