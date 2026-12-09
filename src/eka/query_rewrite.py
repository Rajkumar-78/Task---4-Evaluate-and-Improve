"""Bonus: optional query rewriting.

Rule-based by default (offline, deterministic): strips chit-chat, expands abbreviations and maps employee slang
to the vocabulary used in the policies. If an `llm_fn(prompt)->str` is supplied it is used first and the rule-based
rewrite is the fallback if the LLM fails.
"""
from __future__ import annotations
import re

EXPAND = {
    r"\bpto\b": "paid time off annual leave", r"\bvacation\b": "annual leave", r"\bholiday days?\b": "annual leave",
    r"\bwfh\b": "work from home remote work", r"\bpaternity\b": "parental leave secondary caregiver",
    r"\bmaternity\b": "parental leave primary caregiver", r"\bsev ?1\b": "SEV1 critical incident",
    r"\bmfa\b": "multi-factor authentication", r"\bdpo\b": "data protection officer",
    r"\bpo\b": "purchase order", r"\bwifi\b": "Wi-Fi", r"\bhq\b": "headquarters Austin",
    r"\bboss\b": "manager", r"\bfired\b": "termination", r"\bsick day(s)?\b": "sick leave",
}
FILLER = re.compile(r"^(hi|hello|hey|please|can you tell me|could you tell me|i want to know|i would like to know|tell me|quick question[:,]?)\s+", re.I)


def rule_rewrite(q: str) -> str:
    out = q.strip()
    prev = None
    while prev != out:
        prev, out = out, FILLER.sub("", out)
    out = out.rstrip("?! .")
    additions = []
    for pat, rep in EXPAND.items():
        if re.search(pat, out, re.I):
            additions.append(rep)
    return (out + " " + " ".join(additions)).strip() if additions else out


PROMPT = ("Rewrite the user question as a short search query for a company knowledge base. Keep all names, numbers "
          "and product codes. Expand abbreviations. Output only the query.\n\nQuestion: {q}\nQuery:")


def rewrite_query(q: str, llm_fn=None) -> str:
    if llm_fn is not None:
        try:
            r = (llm_fn(PROMPT.format(q=q)) or "").strip().splitlines()[0].strip(' "')
            if 3 <= len(r) <= 300:
                return r
        except Exception:
            pass
    return rule_rewrite(q)
