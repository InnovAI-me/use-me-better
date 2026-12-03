"""Baseline keyword classifier for the eight task domains.

It is transparent and reproducible, which suits a pilot. Validate it on a
hand-labeled sample (docs/labeling_guide.md) and report its accuracy; swap in an
LLM classifier for the full paper if accuracy is too low.
"""

from __future__ import annotations

import re

DOMAINS = [
    "coding",
    "data_analysis",
    "writing_editing",
    "communication",
    "research_learning",
    "business",
    "creative",
    "translation",
]

_RULES: dict[str, list[str]] = {
    "coding": [r"```", r"\bdef \w+\(", r"\bclass \w+", r"\bimport \w+", r"\bfunction\b",
               r"\bpython\b", r"\bjava(script)?\b", r"\btypescript\b", r"\bsql\b", r"\bcompile",
               r"\bbug\b", r"\bapi\b", r"\bregex\b", r"traceback", r"\bhtml\b", r"\bcss\b",
               r"\bc\+\+\b", r"\bsubroutine", r"\bassembly\b", r"\bprogram\b", r"\bscript\b",
               r"\balgorithm\b", r"\bsource code\b", r"\bcode\b"],
    "data_analysis": [r"\bdata ?set\b", r"\bcsv\b", r"\bexcel\b", r"\bspreadsheet\b",
                      r"\bregression\b", r"\bstatistic", r"\baverage\b", r"\bchart\b",
                      r"\banaly[sz]e (the |this )?data\b", r"\bpivot\b"],
    "writing_editing": [r"\brewrite\b", r"\bparaphrase\b", r"\bproofread\b", r"\bgrammar\b",
                        r"\bessay\b", r"\barticle\b", r"\bsummari[sz]e\b", r"\bedit (this|my)\b",
                        r"\bshorten\b", r"\bblog post\b"],
    "communication": [r"\bemail\b", r"\be-mail\b", r"\bletter\b", r"\breply to\b",
                      r"\bcover letter\b", r"\blinkedin\b", r"\bmessage to\b", r"\bwhatsapp\b"],
    "research_learning": [r"^\s*(what|why|how|who|when|explain)\b", r"\bexplain\b",
                          r"\bdifference between\b", r"\bhistory of\b", r"\bdefine\b",
                          r"\bhow does\b", r"\bteach me\b", r"\bquiz\b"],
    "business": [r"\bbusiness plan\b", r"\bmarketing\b", r"\bstrategy\b", r"\bswot\b",
                 r"\bpitch\b", r"\bstartup\b", r"\bproduct description\b", r"\bsales\b",
                 r"\bkpi\b", r"\bcustomers?\b"],
    "creative": [r"\bstory\b", r"\bpoem\b", r"\bfiction\b", r"\bcharacter\b", r"\broleplay\b",
                 r"\bscene\b", r"\bnovel\b", r"\blyrics\b", r"\bfanfic"],
    "translation": [r"\btranslat", r"\binto (english|french|spanish|german|chinese|russian|"
                    r"japanese|arabic|hindi|tamil)\b", r"\bin (english|french|spanish)\b"],
}

_COMPILED = {d: [re.compile(p, re.I | re.M) for p in ps] for d, ps in _RULES.items()}


def classify(conv: dict) -> str:
    user_text = "\n".join(t["content"] for t in conv["turns"] if t["role"] == "user")
    first = next((t["content"] for t in conv["turns"] if t["role"] == "user"), "")
    scores = {}
    for d, pats in _COMPILED.items():
        s = sum(1 for p in pats if p.search(user_text))
        s += sum(1 for p in pats if p.search(first))  # first request weighs double
        scores[d] = s
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "other"
