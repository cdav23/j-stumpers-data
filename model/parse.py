import re, html, json, sys, os

def txt(s):
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def lev(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        c = [i]
        for j, y in enumerate(b, 1):
            c.append(min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (x != y)))
        p = c
    return p[-1]

def fix_typos(resp, comment, name):
    m = re.search(r"\[To " + re.escape(name) + r"\](.*?)(?=\[To |$)", comment)
    if not m:
        return resp, None
    words = re.findall(r"[A-Za-z][A-Za-z'\-]{3,}", m.group(1))
    out, fixed = resp, None
    for w in re.findall(r"[A-Za-z][A-Za-z'\-]{4,}", resp):
        for cw in words:
            d = lev(w.lower(), cw.lower())
            if 0 < d <= 1 and w[0].lower() == cw[0].lower():
                out = out.replace(w, cw)
                fixed = (w, cw)
                break
    return out, fixed

SHRUG = "¯\\_(ツ)_/¯"


def clean_response(r):
    """Drop shout-outs ("Hi Mom!"), hearts and initials; keep the actual guess."""
    r = r.replace(SHRUG, "")
    r = r.split("♡")[0].split("♥")[0]
    r = re.sub(r"\b[Hh]i,? +[A-Za-z][\w.']*(?: *(?:&|and|\+|,) *[A-Z][\w.']*)*!*", "", r)
    if "?" in r:
        r = r[: r.index("?")]
    r = re.sub(r"\s+", " ", r).strip(" .,!")
    guess = re.sub(r"^(?:who|what|where|when)\s+(?:is|are|was|were)\b", "", r, flags=re.I).strip(" .,!")
    if not guess:
        return "(blank)"
    return r


def parse(page):
    t = page
    m = re.search(r"Show #(\d+), aired (\d{4}-\d{2}-\d{2})", t)
    if not m:
        return None
    show, aired = m.group(1), m.group(2)
    i = t.find('id="final_jeopardy_round"')
    if i < 0:
        return None
    fj = t[i:]
    cat = re.search(r'class="category_name">(.*?)</td>', fj, re.S)
    clue = re.search(r'id="clue_FJ" class="clue_text">(.*?)</td>', fj, re.S)
    ans = re.search(r'<em class="correct_response">(.*?)</em>', fj, re.S)
    r = re.search(r'id="clue_FJ_r"[^>]*>(.*?)<em class="correct_response">', fj, re.S)
    if not (cat and clue and ans and r):
        return None
    body = r.group(1)
    comment = txt(re.sub(r"<table.*", "", body, flags=re.S))
    players = []
    for pm in re.finditer(r'<td class="(right|wrong)">([^<]*)</td><td rowspan="2" valign="top">(.*?)</td></tr><tr><td>([^<]*)</td>', body, re.S):
        res, name, resp, wager = pm.group(1), txt(pm.group(2)), txt(pm.group(3)), txt(pm.group(4))
        resp2, fixed = fix_typos(clean_response(resp), comment, name)
        players.append({"name": name, "response": resp2, "wager": wager, "right": res == "right", **({"fixed": list(fixed)} if fixed else {})})
    note = re.search(r'id="game_comments">(.*?)</div>', t, re.S)
    return {"show": int(show), "aired": aired, "category": txt(cat.group(1)), "clue": txt(clue.group(1)),
            "answer": txt(ans.group(1)), "players": players, "comment": comment,
            "note": txt(note.group(1)) if note else ""}

def is_stumper(g):
    return g and len(g["players"]) == 3 and not any(p["right"] for p in g["players"])

