"""Detectors for the twelve inefficiency patterns (P1-P12).

Each detector returns a list of ``Hit`` objects. ``waste_tokens`` is an estimate
of tokens that a better practice would have avoided; patterns whose harm is to
reliability or speed rather than tokens (P9-P12) are flagged with
``quantified=False`` and contribute to prevalence, not to token waste.

Waste is measured on each turn's own tokens (user = input, assistant = output).
Chat products also resend earlier context on every turn, so these estimates are
conservative lower bounds.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime

from .text import containment, count_tokens, has_code_block, shingles, words

PATTERNS = {
    "P1": "Re-pasting context",
    "P2": "Correction loop",
    "P3": "Vague first request",
    "P4": "Pasting everything for a narrow question",
    "P5": "Piecemeal building, no brief",
    "P6": "Repeating work across sessions",
    "P7": "Premium model for a simple task",
    "P8": "Regenerating everything for a small edit",
    "P9": "Ignoring built-in features",
    "P10": "Facts without sources",
    "P11": "Calculations in chat",
    "P12": "Unstructured learning",
}

RECOMMENDATIONS = {
    "P1": "Attach this material once as a file or project context instead of pasting it again.",
    "P2": "Share the full error, your environment and the steps to reproduce it in one message.",
    "P3": "Start with a short brief: goal, audience, constraints and the format you want.",
    "P4": "Send only the section your question is about.",
    "P5": "Write the complete requirements first, then ask for the result in one pass.",
    "P6": "Save this as a template, custom instruction or project so you do not start over.",
    "P7": "A smaller, faster model handles this kind of task equally well.",
    "P8": "Ask for only the changed part or a diff, not the whole output again.",
    "P9": "Upload the file or use the assistant's built-in tools instead of pasting content.",
    "P10": "Ask for sources with the answer so you can verify it without asking again.",
    "P11": "Ask the assistant to run code for the calculation; it is faster and more accurate.",
    "P12": "Ask for a structured study plan or a quiz instead of separate one-off questions.",
}


@dataclass
class Hit:
    pattern: str
    turns: list[int] = field(default_factory=list)
    waste_tokens: float = 0.0
    waste_usd: float = 0.0
    quantified: bool = True
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- lexicons
_ERROR_RE = re.compile(
    r"(traceback|exception|error:|\berror\b|stack ?trace|not working|doesn'?t work|does not work|"
    r"still (wrong|not|the same|broken|failing)|same (error|issue|problem)|didn'?t work|try again|"
    r"that'?s (wrong|not right|incorrect)|not what i (asked|wanted)|incorrect)",
    re.I,
)
_CORRECTION_RE = re.compile(
    r"(\bno,? i meant\b|\bi meant\b|\bactually\b|not what i (asked|wanted|meant)|\binstead\b|"
    r"\bthat'?s not\b|\bwrong\b|\bi said\b|\bplease (re)?do\b)",
    re.I,
)
_REQUIREMENT_RE = re.compile(
    r"^\s*(now|also|and|next|then|additionally|plus)\b|\b(can you also|could you also|now add|"
    r"also add|add (a|an|the|some)|make it (more|less|shorter|longer|formal)|include (a|an|the))\b",
    re.I,
)
_REGEN_RE = re.compile(
    r"\b(full|whole|entire|complete) (code|text|essay|email|answer|script|article|version)\b|"
    r"\b(again|once more) (in full|completely)\b|\brewrite (it|the whole|everything|all)\b|"
    r"\bsend (it|the code) again\b|\bshow (me )?(the )?(full|whole|entire)\b",
    re.I,
)
_SIMPLE_TASK_RE = re.compile(
    r"^\s*(translate|correct|fix (the )?(grammar|spelling)|proofread|paraphrase|rephrase|"
    r"what is|what'?s|who is|define|convert|format|capitali[sz]e|spell)\b",
    re.I,
)
_SOURCE_REQ_RE = re.compile(r"\b(source|sources|cite|citation|reference|references|link|links)\b", re.I)
_VERIFY_RE = re.compile(
    r"(are you sure|is (that|this) (true|correct|right)|really\?|source\?|where did you get|"
    r"that'?s not (true|correct)|can you (verify|confirm)|fact[- ]check)",
    re.I,
)
_FACT_Q_RE = re.compile(r"^\s*(who|what|when|where|which|how many|how much|is it true)\b", re.I)
_CALC_RE = re.compile(
    r"\b(calculate|compute|sum|total|average|mean|percentage|percent|multiply|divide|how much is)\b",
    re.I,
)
_EXPLAIN_RE = re.compile(r"^\s*(explain|what is|what are|how does|how do|why does|why do|define|describe)\b", re.I)
_NUMBER_RE = re.compile(r"(?<![\w.])-?\d+(?:[.,]\d+)?(?![\w.])")
_URL_RE = re.compile(r"https?://\S+")


# ---------------------------------------------------------------- helpers
def _user_idx(conv: dict) -> list[int]:
    return [i for i, t in enumerate(conv["turns"]) if t["role"] == "user"]


def _next_assistant(conv: dict, i: int) -> int | None:
    for j in range(i + 1, len(conv["turns"])):
        if conv["turns"][j]["role"] == "assistant":
            return j
        if conv["turns"][j]["role"] == "user":
            return None
    return None


def _tok(conv: dict, i: int) -> int:
    return conv["_tok"][i]


def prepare(conv: dict) -> dict:
    """Attach per-turn token counts once (cached under ``_tok``)."""
    if "_tok" not in conv:
        conv["_tok"] = [count_tokens(t["content"]) for t in conv["turns"]]
    return conv


# ---------------------------------------------------------------- P1
def p1_repasted_context(conv: dict, cfg: dict) -> list[Hit]:
    hits, seen = [], []
    k = cfg["shingle_size"]
    for i in _user_idx(conv):
        if _tok(conv, i) < cfg["min_block_tokens"]:
            continue
        sh = shingles(conv["turns"][i]["content"], k)
        for j, prev in seen:
            ov = containment(sh, prev)
            if ov >= cfg["min_overlap"]:
                hits.append(Hit("P1", [j, i], waste_tokens=_tok(conv, i) * ov,
                                note=f"overlap={ov:.2f}"))
                break
        seen.append((i, sh))
    return hits


# ---------------------------------------------------------------- P2
def p2_correction_loop(conv: dict, cfg: dict) -> list[Hit]:
    hits, run = [], []
    for i in _user_idx(conv) + [None]:
        if i is not None and _ERROR_RE.search(conv["turns"][i]["content"]):
            run.append(i)
            continue
        if len(run) >= cfg["min_consecutive_turns"]:
            waste = 0.0
            for u in run[1:]:
                waste += _tok(conv, u)
                a = _next_assistant(conv, u)
                if a is not None:
                    waste += _tok(conv, a)
            hits.append(Hit("P2", list(run), waste_tokens=waste, note=f"run={len(run)}"))
        run = []
    return hits


# ---------------------------------------------------------------- P3
def p3_vague_first_request(conv: dict, cfg: dict) -> list[Hit]:
    users = _user_idx(conv)
    if len(users) < 2 or _tok(conv, users[0]) >= cfg["max_first_prompt_tokens"]:
        return []
    for u in users[1 : 1 + cfg["correction_window_turns"]]:
        if _CORRECTION_RE.search(conv["turns"][u]["content"]):
            a0 = _next_assistant(conv, users[0])
            waste = (_tok(conv, a0) if a0 is not None else 0) + _tok(conv, u)
            return [Hit("P3", [users[0], u], waste_tokens=waste)]
    return []


# ---------------------------------------------------------------- P4
def _content_lines(text: str) -> list[str]:
    return [ln.strip().lower() for ln in text.splitlines() if len(ln.strip()) > 20]


def p4_paste_everything(conv: dict, cfg: dict) -> list[Hit]:
    hits = []
    for i in _user_idx(conv):
        if _tok(conv, i) < cfg["min_paste_tokens"]:
            continue
        a = _next_assistant(conv, i)
        if a is None:
            continue
        lines = _content_lines(conv["turns"][i]["content"])
        if not lines:
            continue
        reply = conv["turns"][a]["content"].lower()
        reply_words = set(words(reply))
        used = sum(1 for ln in lines if ln in reply or
                   (len(set(words(ln))) > 3 and len(set(words(ln)) & reply_words) / len(set(words(ln))) > 0.8))
        frac = used / len(lines)
        if frac < cfg["max_used_fraction"]:
            hits.append(Hit("P4", [i], waste_tokens=_tok(conv, i) * (1 - frac),
                            note=f"used_fraction={frac:.2f}"))
    return hits


# ---------------------------------------------------------------- P5
def p5_piecemeal_building(conv: dict, cfg: dict) -> list[Hit]:
    users = _user_idx(conv)
    if len(users) < cfg["min_user_turns"]:
        return []
    req = [u for u in users[1:] if _REQUIREMENT_RE.search(conv["turns"][u]["content"])]
    if len(req) < cfg["min_requirement_turns"]:
        return []
    assistants = [i for i, t in enumerate(conv["turns"]) if t["role"] == "assistant"]
    # Upper-bound estimate: a single brief would need only the final answer.
    waste = sum(_tok(conv, a) for a in assistants[:-1])
    return [Hit("P5", req, waste_tokens=waste, note="upper-bound estimate")]


# ---------------------------------------------------------------- P7
def _price(model: str, pricing: dict) -> dict | None:
    for tier in ("premium", "standard"):
        if pricing[tier]["match"] in (model or "").lower():
            return pricing[tier]
    return None


def p7_premium_simple_task(conv: dict, cfg: dict, pricing: dict) -> list[Hit]:
    if pricing["premium"]["match"] not in (conv.get("model") or "").lower():
        return []
    users = _user_idx(conv)
    if len(users) > cfg["max_user_turns"]:
        return []
    utok = sum(_tok(conv, u) for u in users)
    if utok > cfg["max_user_tokens"] or not _SIMPLE_TASK_RE.search(conv["turns"][users[0]]["content"]):
        return []
    prem, std = pricing["premium"], pricing["standard"]
    atok = sum(_tok(conv, i) for i, t in enumerate(conv["turns"]) if t["role"] == "assistant")
    usd = (utok * (prem["input"] - std["input"]) + atok * (prem["output"] - std["output"])) / 1e6
    # Token-equivalent waste: share of premium cost a standard model would avoid.
    prem_cost = (utok * prem["input"] + atok * prem["output"]) / 1e6
    tok_equiv = (utok + atok) * (usd / prem_cost) if prem_cost else 0.0
    return [Hit("P7", users, waste_tokens=tok_equiv, waste_usd=usd, note="cost-equivalent tokens")]


# ---------------------------------------------------------------- P8
def p8_full_regeneration(conv: dict, cfg: dict) -> list[Hit]:
    hits, prev_a = [], None
    for i, t in enumerate(conv["turns"]):
        if t["role"] == "assistant":
            prev_a = i
            continue
        if prev_a is None or not _REGEN_RE.search(t["content"]):
            continue
        a = _next_assistant(conv, i)
        if a is None:
            continue
        k = cfg["shingle_size"]
        unchanged = containment(shingles(conv["turns"][a]["content"], k),
                                shingles(conv["turns"][prev_a]["content"], k))
        if unchanged >= cfg["min_unchanged_fraction"]:
            hits.append(Hit("P8", [i, a], waste_tokens=_tok(conv, a) * unchanged,
                            note=f"unchanged={unchanged:.2f}"))
    return hits


# ---------------------------------------------------------------- P9-P12 (not token-quantified)
_CODE_LINE_RE = re.compile(
    r"^\s*(//|#|;|/\*|\*|import |from |def |class |return |if |for |while |"
    r"public |private |const |let |var |\.[A-Z]+|\d{2}:\d{2}:\d{2}[,.]\d{3}\s*-->)",
)
_FENCED_CODE_RE = re.compile(r"```.*?```", re.S)


def _table_like_lines(text: str) -> int:
    """Count lines that look like pasted CSV/TSV/Markdown tables rather than
    normal multi-comma prose paragraphs or indented source/assembly code."""
    cleaned = _FENCED_CODE_RE.sub("", text)
    by_delim = {"|": 0, "\t": 0, ",": 0}
    for ln in cleaned.splitlines():
        s = ln.strip()
        if not s or len(s) > 300 or ln.startswith("\t") or _CODE_LINE_RE.match(ln):
            continue
        if s.count("|") >= 3:
            by_delim["|"] += 1
        elif s.count("\t") >= 2 and ";" not in s:
            parts = [p.strip() for p in s.split("\t") if p.strip()]
            if len(parts) >= 3 and sum(len(p) for p in parts) / len(parts) <= 30:
                by_delim["\t"] += 1
        elif s.count(",") >= 2 and not any(ch in s for ch in ";(){}"):
            parts = [p.strip() for p in s.split(",")]
            if len(parts) >= 3:
                avg_len = sum(len(p) for p in parts) / len(parts)
                avg_words = sum(len(p.split()) for p in parts) / len(parts)
                if avg_len <= 22 and avg_words <= 3.5:
                    by_delim[","] += 1
    return max(by_delim.values())


def p9_unused_builtin_feature(conv: dict, cfg: dict) -> list[Hit]:
    for i in _user_idx(conv):
        text = conv["turns"][i]["content"]
        if _table_like_lines(text) >= cfg["min_table_lines"]:
            return [Hit("P9", [i], quantified=False, note="pasted tabular data")]
        if len(_URL_RE.findall(text)) >= 1 and _tok(conv, i) >= 1000:
            return [Hit("P9", [i], quantified=False, note="pasted web content")]
    return []


def p10_facts_without_sources(conv: dict, cfg: dict) -> list[Hit]:
    users = _user_idx(conv)
    if not users:
        return []
    first = conv["turns"][users[0]]["content"]
    if not _FACT_Q_RE.search(first) or _SOURCE_REQ_RE.search(first):
        return []
    for u in users[1:]:
        if _VERIFY_RE.search(conv["turns"][u]["content"]):
            a = _next_assistant(conv, u)
            waste = _tok(conv, u) + (_tok(conv, a) if a is not None else 0)
            return [Hit("P10", [users[0], u], waste_tokens=waste, note="re-check exchange")]
    return []


def p11_calculation_in_chat(conv: dict, cfg: dict) -> list[Hit]:
    for i in _user_idx(conv):
        text = conv["turns"][i]["content"]
        if len(_NUMBER_RE.findall(text)) >= cfg["min_numbers"] and _CALC_RE.search(text):
            a = _next_assistant(conv, i)
            if a is not None and not has_code_block(conv["turns"][a]["content"]):
                return [Hit("P11", [i, a], quantified=False, note="arithmetic without code")]
    return []


def p12_unstructured_learning(conv: dict, cfg: dict) -> list[Hit]:
    ex = [u for u in _user_idx(conv) if _EXPLAIN_RE.search(conv["turns"][u]["content"])]
    if len(ex) >= cfg["min_explain_turns"]:
        return [Hit("P12", ex, quantified=False)]
    return []


# ---------------------------------------------------------------- P6 (corpus level)
def p6_cross_session_repeats(convs: list[dict], cfg: dict) -> dict[str, list[Hit]]:
    """Flag a later conversation whose first request closely matches an earlier
    conversation of the same user within ``max_days_apart`` days."""
    from collections import defaultdict

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    by_user: dict[str, list[dict]] = defaultdict(list)
    for c in convs:
        if c.get("user") and c.get("timestamp") and _user_idx(c):
            by_user[c["user"]].append(c)

    out: dict[str, list[Hit]] = defaultdict(list)
    for user_convs in by_user.values():
        if len(user_convs) < 2:
            continue
        user_convs.sort(key=lambda c: c["timestamp"])
        firsts = [c["turns"][_user_idx(c)[0]]["content"] for c in user_convs]
        try:
            m = TfidfVectorizer(ngram_range=(1, 2), min_df=1).fit_transform(firsts)
        except ValueError:  # empty vocabulary
            continue
        sim = cosine_similarity(m)
        times = [datetime.fromisoformat(str(c["timestamp"]).replace("Z", "+00:00")) for c in user_convs]
        for b in range(1, len(user_convs)):
            for a in range(b):
                days = abs((times[b] - times[a]).total_seconds()) / 86400
                if days <= cfg["max_days_apart"] and sim[a, b] >= cfg["min_similarity"]:
                    c = prepare(user_convs[b])
                    u0 = _user_idx(c)[0]
                    a0 = _next_assistant(c, u0)
                    waste = _tok(c, u0) + (_tok(c, a0) if a0 is not None else 0)
                    out[c["id"]].append(Hit("P6", [u0], waste_tokens=waste,
                                            note=f"repeats {user_convs[a]['id']} sim={sim[a, b]:.2f}"))
                    break
    return out


# ---------------------------------------------------------------- run all
def detect(conv: dict, config: dict) -> list[Hit]:
    """Run P1-P5 and P7-P12 on one conversation (P6 runs at corpus level)."""
    prepare(conv)
    p = config["patterns"]
    pricing = config["pricing_usd_per_million_tokens"]
    hits: list[Hit] = []
    hits += p1_repasted_context(conv, p["P1_repasted_context"])
    hits += p2_correction_loop(conv, p["P2_correction_loop"])
    hits += p3_vague_first_request(conv, p["P3_vague_first_request"])
    hits += p4_paste_everything(conv, p["P4_paste_everything"])
    hits += p5_piecemeal_building(conv, p["P5_piecemeal_building"])
    hits += p7_premium_simple_task(conv, p["P7_premium_model_simple_task"], pricing)
    hits += p8_full_regeneration(conv, p["P8_full_regeneration"])
    hits += p9_unused_builtin_feature(conv, p["P9_unused_builtin_feature"])
    hits += p10_facts_without_sources(conv, p["P10_facts_without_sources"])
    hits += p11_calculation_in_chat(conv, p["P11_calculation_in_chat"])
    hits += p12_unstructured_learning(conv, p["P12_unstructured_learning"])
    return hits


def conversation_cost_usd(conv: dict, pricing: dict) -> float:
    price = _price(conv.get("model", ""), pricing)
    if price is None:
        return 0.0
    prepare(conv)
    tin = sum(_tok(conv, i) for i, t in enumerate(conv["turns"]) if t["role"] == "user")
    tout = sum(_tok(conv, i) for i, t in enumerate(conv["turns"]) if t["role"] == "assistant")
    return (tin * price["input"] + tout * price["output"]) / 1e6


def waste_usd(conv: dict, hit: Hit, pricing: dict) -> float:
    """USD value of a hit's token waste at the conversation's own model price."""
    if hit.waste_usd:
        return hit.waste_usd
    price = _price(conv.get("model", ""), pricing)
    if price is None or not hit.waste_tokens:
        return 0.0
    blended = (price["input"] + price["output"]) / 2  # waste mixes input and output tokens
    return hit.waste_tokens * blended / 1e6
