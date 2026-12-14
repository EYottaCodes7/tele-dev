"""Deterministic keyword categorisation (English + Amharic).

Intentionally simple and inspectable. It will be wrong sometimes: admins can override a
category (category_source='manual'), and an LLM classifier is a *later* option, not a
dependency. Amharic terms below should be reviewed by a native speaker.
"""
from __future__ import annotations

import re

# category -> patterns (case-insensitive). English uses word boundaries; Amharic is plain substring.
RULES: dict[str, list[str]] = {
    "internships": [r"\bintern(ship)?s?\b", r"\btrainee(ship)?\b", "ኢንተርንሺፕ", "ተለማማጅ"],
    "hackathons": [r"\bhackathon\b", r"\bdatathon\b", r"\bcodefest\b", r"\bhack ?day\b", "ሃካቶን", "ሀካቶን"],
    "jobs": [r"\bhiring\b", r"\bvacanc(y|ies)\b", r"\bjob (opening|opportunity|vacancy)s?\b", r"\bapply (now|before|by)\b",
             r"\bwe('re| are) looking for\b", r"\brecruit(ing|ment)?\b", r"\bcareers?\b", r"\bdeadline\b",
             "የስራ ማስታወቂያ", "ክፍት የስራ", "ክፍት ቦታ"],
    "freelance": [r"\bfreelanc(e|er|ers|ing)\b", r"\bcontract basis\b", r"\bgig\b", r"\bupwork\b", r"\bremote contract\b"],
    "events": [r"\bwebinar\b", r"\bmeetup\b", r"\bconference\b", r"\bsummit\b", r"\bworkshop\b", r"\btech talk\b",
               r"\bregister (now|here)\b", "ወርክሾፕ", "ዝግጅት", "ኮንፈረንስ"],
    "learning": [r"\bcourse\b", r"\btutorial\b", r"\bbootcamp\b", r"\broadmap\b", r"\bscholarship\b", r"\bcertificat(e|ion)\b",
                 r"\bcoursera\b", r"\budemy\b", r"\bfree (book|ebook|resource)s?\b", r"\blearn(ing)?\b", "ስልጠና", "ኮርስ", "ነፃ ትምህርት"],
    "ai-ml": [r"\bmachine learning\b", r"\bartificial intelligence\b", r"\bai\b", r"\bllm\b", r"\bchatgpt\b", r"\bgpt\b",
              r"\bdeep learning\b", r"\bneural\b", r"\bopenai\b", "ሰው ሰራሽ አስተውሎት", "ሰው ሠራሽ አስተውሎት", "ማሽን ለርኒንግ"],
    "programming": [r"\bpython\b", r"\bjavascript\b", r"\btypescript\b", r"\breact\b", r"\bnode(\.js|js)?\b", r"\bapi\b",
                    r"\bgithub\b", r"\bdocker\b", r"\bkubernetes\b", r"\bbackend\b", r"\bfrontend\b", r"\bopen[- ]source\b",
                    r"\brust\b", r"\bgolang\b", r"\bflutter\b", r"\blaravel\b", r"\bdjango\b", r"\bcoding\b", r"\bdeveloper\b",
                    r"\bsoftware\b", "ፕሮግራሚንግ", "ሶፍትዌር"],
    "news": [r"\bethio telecom\b", r"\bsafaricom\b", r"\btelebirr\b", r"\bnational bank\b", r"\bstartup\b", r"\bfunding\b",
             r"\binvest(ment|or|ors)\b", r"\bfintech\b", r"\be-?commerce\b", r"\blaunch(es|ed)?\b", r"\bannounce(s|d)?\b",
             "ኢትዮ ቴሌኮም", "ቴሌብር", "ስታርትአፕ"],
}
_COMPILED = {c: [re.compile(p, re.IGNORECASE) for p in pats] for c, pats in RULES.items()}

# Opportunities matter most to our users, so they win ties and count double.
_OPPORTUNITY = ("internships", "hackathons", "jobs", "freelance", "events")
_ORDER = list(RULES)


def categorize(text: str, default: str | None = None) -> tuple[str, bool]:
    """Return (category, matched_a_rule)."""
    best, best_score = None, 0
    for cat in _ORDER:
        hits = sum(1 for rx in _COMPILED[cat] if rx.search(text))
        score = hits * (2 if cat in _OPPORTUNITY else 1)
        if score > best_score:  # strict '>' keeps earlier (higher-priority) categories on ties
            best, best_score = cat, score
    if best:
        return best, True
    return (default or "other"), False
