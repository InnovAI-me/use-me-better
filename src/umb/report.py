"""Figures, LaTeX tables and LaTeX result macros for the paper."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .domains import DOMAINS  # noqa: E402
from .patterns import PATTERNS  # noqa: E402

plt.rcParams.update({"font.size": 8, "font.family": "serif", "figure.dpi": 150,
                     "axes.spines.top": False, "axes.spines.right": False})
COL = 3.45  # IEEE single-column width, inches


def _pct(x: float) -> str:
    return f"{100 * x:.1f}\\%"


def fig_prevalence_heatmap(conv_df, hit_df, out: Path) -> None:
    doms = [d for d in DOMAINS + ["other"] if d in set(conv_df["domain"])]
    pats = list(PATTERNS)
    counts = conv_df["domain"].value_counts()
    mat = pd.DataFrame(0.0, index=pats, columns=doms)
    if len(hit_df):
        u = hit_df.drop_duplicates(["id", "pattern"])
        for (p, d), n in u.groupby(["pattern", "domain"]).size().items():
            if d in mat.columns:
                mat.loc[p, d] = n / counts[d]
    fig, ax = plt.subplots(figsize=(COL * 2, 3.2))
    im = ax.imshow(mat.values * 100, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(doms)), [d.replace("_", " ") for d in doms], rotation=30, ha="right")
    ax.set_yticks(range(len(pats)), [f"{p} {PATTERNS[p]}" for p in pats])
    for i in range(len(pats)):
        for j in range(len(doms)):
            v = mat.values[i, j] * 100
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6.5,
                    color="white" if v > mat.values.max() * 60 else "black")
    fig.colorbar(im, ax=ax, label="% of conversations in domain")
    ax.set_title("Pattern prevalence by domain")
    fig.tight_layout()
    fig.savefig(out / "fig_prevalence_heatmap.pdf", bbox_inches="tight")
    fig.savefig(out / "fig_prevalence_heatmap.png", bbox_inches="tight")
    plt.close(fig)


def fig_index_distribution(conv_df, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(COL, 2.2))
    flagged = conv_df.loc[conv_df["inefficiency_index"] > 0, "inefficiency_index"]
    ax.hist(flagged, bins=20, range=(0, 1), color="#3b6ea8", edgecolor="white")
    ax.set_xlabel("Inefficiency Index (conversations with quantified waste)")
    ax.set_ylabel("Conversations")
    fig.tight_layout()
    fig.savefig(out / "fig_index_distribution.pdf", bbox_inches="tight")
    fig.savefig(out / "fig_index_distribution.png", bbox_inches="tight")
    plt.close(fig)


_SHORT_LABELS = {
    "P1": "P1 Re-pasting context",
    "P2": "P2 Correction loop",
    "P3": "P3 Vague first request",
    "P4": "P4 Pasting everything",
    "P5": "P5 Piecemeal building",
    "P6": "P6 Repeating across sessions",
    "P7": "P7 Premium model, simple task",
    "P8": "P8 Full regeneration",
    "P9": "P9 Unused built-in features",
    "P10": "P10 Facts without sources",
    "P11": "P11 Calculations in chat",
    "P12": "P12 Unstructured learning",
}


def fig_waste_by_pattern(hit_df, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(COL * 1.35, 2.3))
    w = (hit_df[hit_df["quantified"]].groupby("pattern")["waste_tokens"].sum()
         if len(hit_df) else pd.Series(dtype=float))
    w = w.reindex([p for p in PATTERNS if p in w.index]).sort_values()
    vals = w.values / 1e3
    bars = ax.barh([_SHORT_LABELS.get(p, p) for p in w.index], vals, color="#3b6ea8")
    max_v = float(vals.max()) if len(vals) else 1.0
    ax.set_xlim(0, max_v * 1.22)
    for bar, v in zip(bars, vals):
        ax.text(v + max_v * 0.02, bar.get_y() + bar.get_height() / 2,
                f"{v:,.1f}k", va="center", ha="left", fontsize=7)
    ax.set_xlabel("Estimated wasted tokens (thousands)")
    fig.tight_layout()
    fig.savefig(out / "fig_waste_by_pattern.pdf", bbox_inches="tight")
    fig.savefig(out / "fig_waste_by_pattern.png", bbox_inches="tight")
    plt.close(fig)


def table_prevalence(summary: dict, hit_df, out: Path) -> None:
    w = hit_df[hit_df["quantified"]].groupby("pattern")["waste_tokens"].sum() if len(hit_df) else {}
    rows = []
    for p, name in PATTERNS.items():
        wt = f"{w.get(p, 0) / 1e3:,.1f}" if p in getattr(w, "index", []) else "--"
        rows.append(f"{p} & {name} & {_pct(summary['prevalence'][p])} & {wt} \\\\")
    body = "\n".join(rows)
    (out / "table_prevalence.tex").write_text(
        "\\begin{tabular}{llrr}\n\\toprule\n"
        "ID & Pattern & Conv. (\\%) & Waste (k tok.) \\\\\n\\midrule\n"
        f"{body}\n\\bottomrule\n\\end{{tabular}}\n")


def table_dataset(summary: dict, conv_df, out: Path) -> None:
    rows = []
    for r in summary["by_domain"]:
        rows.append(f"{r['domain'].replace('_', ' ')} & {r['conversations']:,} & "
                    f"{r['mean_index']:.3f} & {_pct(r['waste_share'] or 0)} \\\\")
    (out / "table_domains.tex").write_text(
        "\\begin{tabular}{lrrr}\n\\toprule\n"
        "Domain & Conv. & Mean index & Waste share \\\\\n\\midrule\n"
        + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")


def macros(summary: dict, out: Path) -> None:
    top = summary["top_recommendation"]
    ci = summary.get("bootstrap_ci_95") or {}
    ul = summary.get("user_level") or {}
    procs = summary.get("process_recommendations") or {}
    n_conv = max(1, summary["conversations"])
    p_mem = procs.get("Persistent context / session memory", 0)
    p_spec = procs.get("Spec-driven development", 0)

    def _ci_pct(key: str) -> str:
        vals = ci.get(key)
        return f"[{100 * vals[0]:.1f}\\%, {100 * vals[1]:.1f}\\%]" if vals else "--"

    def _ci_num(key: str) -> str:
        vals = ci.get(key)
        return f"[{vals[0]:.3f}, {vals[1]:.3f}]" if vals else "--"

    m = {
        "NConv": f"{summary['conversations']:,}",
        "NUsers": f"{summary['users']:,}",
        "TotalTokens": f"{summary['total_tokens']:,}",
        "AnyPatternShare": _pct(summary["share_with_any_pattern"]),
        "TokenWasteShare": _pct(summary["token_waste_share"]),
        "MeanIndex": f"{summary['mean_inefficiency_index']:.3f}",
        "MedianIndex": f"{summary['median_inefficiency_index']:.3f}",
        "TotalWasteUSD": f"\\${summary['total_waste_usd']:,.2f}",
        "TopPattern": f"{top} ({PATTERNS[top]})" if top else "--",
        "Tokenizer": summary["tokenizer"].replace("_", "\\_"),
        "AnyPatternCI": _ci_pct("share_with_any_pattern"),
        "WasteShareCI": _ci_pct("token_waste_share"),
        "MeanIndexCI": _ci_num("mean_inefficiency_index"),
        "UserMeanIndex": f"{ul['mean_user_inefficiency_index']:.3f}" if "mean_user_inefficiency_index" in ul else "--",
        "UserAnyShare": _pct(ul["share_users_with_any_pattern"]) if "share_users_with_any_pattern" in ul else "--",
        "ProcessPersistentN": f"{p_mem:,}",
        "ProcessPersistentPct": _pct(p_mem / n_conv),
        "ProcessSpecN": f"{p_spec:,}",
        "ProcessSpecPct": _pct(p_spec / n_conv),
    }
    lines = ["% Auto-generated by scripts/03_report.py -- do not edit by hand."]
    lines += [f"\\renewcommand{{\\{k}}}{{{v}}}" for k, v in m.items()]
    (out / "results_macros.tex").write_text("\n".join(lines) + "\n")


def build_all(results_dir: str | Path, paper_dir: str | Path) -> None:
    res = Path(results_dir)
    conv_df = pd.read_csv(res / "conversations.csv", keep_default_na=False,
                          na_values={"recommendation": [""]})
    hit_df = pd.read_csv(res / "hits.csv") if (res / "hits.csv").stat().st_size > 1 else pd.DataFrame(
        columns=["id", "domain", "pattern", "waste_tokens", "quantified"])
    if len(hit_df):
        hit_df["quantified"] = hit_df["quantified"].astype(str).str.lower() == "true"
    summary = json.loads((res / "summary.json").read_text())
    figs = Path(paper_dir) / "figures"
    gen = Path(paper_dir) / "generated"
    figs.mkdir(parents=True, exist_ok=True)
    gen.mkdir(parents=True, exist_ok=True)
    fig_prevalence_heatmap(conv_df, hit_df, figs)
    fig_index_distribution(conv_df, figs)
    fig_waste_by_pattern(hit_df, figs)
    table_prevalence(summary, hit_df, gen)
    table_dataset(summary, conv_df, gen)
    macros(summary, gen)
