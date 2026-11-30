import json
import math
import os
import re
from collections import defaultdict

STOP = set(("""the a an and or but if then else when while because so as than that this these those there here where which who
whom whose what why how all any each every both either neither some many much more most few less least no not none
nothing something anything everything someone anyone everyone nobody one two three four five six seven eight nine ten
first second third last next other another same such own only just also too very quite rather almost already still
yet again ever never always often usually sometimes once twice instead otherwise however therefore thus hence although
though unless until since before after during within without about above below under over between among through
across along around against toward towards into onto upon from with by for of in on at to up down out off near far
I you he she it we they me him her us them my your his its our their mine yours hers ours theirs myself yourself
himself herself itself ourselves themselves is are was were be been being am have has had having do does did done
doing will would shall should can could may might must need ought let lets
say says said tell told ask asked answer answered call called give gave given take took taken make made get got
gotten go went gone come came see saw seen look looked find found know knew known think thought want wanted use used"""
+ " wonder explain suggest summarize summary overview status option choice pending open unresolved preference"
" routine workflow setup config configuration stack codebase architecture component layer pattern strategy approach").lower().split())

SYN = {"city": ("moved", "live", "based"), "live": ("moved", "based", "home"), "where": ("moved", "live", "based")}


def stem(w):
    for suf, n, rep in (("ies", 5, "y"), ("ing", 5, ""), ("ed", 4, "")):
        if len(w) > n and w.endswith(suf):
            return w[:-len(suf)] + rep
    if len(w) > 4 and w.endswith("es") and not w.endswith(("ses", "xes", "zes")):
        return w[:-1]
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def tok(s):
    return [w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and stem(w) not in STOP and (len(w) > 1 or w.isdigit())]


def sim(a, b):
    if a == b or stem(a) == stem(b):
        return 1.0
    la, lb = len(a), len(b)
    if not (a.isalpha() and b.isalpha()) or min(la, lb) < 4 or abs(la - lb) > 1:
        return 0.0
    if la == lb:
        d = [i for i in range(la) if a[i] != b[i]]
        if len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]]:
            return 0.85
        return 0.8 if len(d) == 1 and la >= 6 and a[0] == b[0] else 0.0
    if la > lb:
        a, b, la, lb = b, a, lb, la
    return 0.85 if any(b[:i] + b[i + 1:] == a for i in range(lb)) else 0.0


def solve(data):
    req, evs = data.get("request") or {}, data.get("events") or []
    q, user, rsc = (req.get("query") or "").strip(), req.get("user"), set(req.get("scope") or [])
    bud = req.get("budget") or {}
    k = bud.get("top_k", 10)
    if not q or "user:universal" in rsc or k <= 0:
        return []
    by = {e["id"]: e for e in evs}
    at = lambda e: e.get("attributes") or {}

    def ok(e):
        a = at(e)
        sc = a.get("scope")
        ss = {sc} if isinstance(sc, str) else set(sc or [])
        return (
            e.get("owner") == user
            and a.get("epistemic_status") not in ("superseded", "archived", "retracted", "deprecated")
            and not a.get("superseded_by")
            and not a.get("resolved_at")
            and "user:universal" not in ss
            and (not rsc or not ss or bool(ss & rsc))
        )

    mb = bud.get("maxBeliefs")
    if mb is not None and mb <= sum(1 for e in evs if ok(e) and at(e).get("pinned")):
        return []
    el = lambda e: ok(e) and not at(e).get("pinned") and at(e).get("type") != "open_question"
    els = [e for e in evs if el(e)]
    if not els:
        return []

    xp, xt = defaultdict(list), defaultdict(list)
    for e in evs:
        a, c, sn = at(e), at(e).get("superseded_by"), {e["id"]}
        while c in by and c not in sn:
            sn.add(c)
            nxt = at(by[c]).get("superseded_by")
            if not nxt:
                break
            c = nxt
        if c in by:
            if a.get("canonical_name"):
                xp[c].append(a["canonical_name"].replace("_", " "))
            xp[c].extend(a.get("aliases") or [])
            if e.get("content"):
                xt[c].append(e["content"])

    qt = tok(q)
    sy = [w for x in re.findall(r"[a-z0-9]+", q.lower()) for w in SYN.get(x, ())]
    if not qt and not sy:
        return []

    ue = [e for e in evs if e.get("owner") == user and not at(e).get("superseded_by")]
    df, dc = defaultdict(int), {}
    for e in ue:
        a, eid = at(e), e["id"]
        ps = ([a["canonical_name"].replace("_", " ")] if a.get("canonical_name") else []) + (a.get("aliases") or []) + xp[eid]
        pl = [t for p in ps if (t := tok(p))]
        vc = set(tok(" ".join([e.get("content") or ""] + xt[eid]))).union(*pl)
        for w in vc:
            df[stem(w)] += 1
        dc[eid] = (pl, list(vc))

    idf = lambda w: math.log(1.0 + max(len(ue), 1) / (0.5 + df[stem(w)]))
    sc, mq, fa = {}, {}, {}
    for e in ue:
        eid = e["id"]
        pl, vc = dc[eid]
        s, ms, hf = 0.0, set(), False
        for pt in pl:
            m = [(max(((sim(qw, pw), i) for i, qw in enumerate(qt)), default=(0.0, -1)), pw) for pw in pt]
            if all(v > 0 for (v, _), _ in m):
                hf = True
                s += 2.0 * sum(v * idf(pw) for (v, _), pw in m)
                ms.update(i for (_, i), _ in m)
        for i, qw in enumerate(qt):
            b = max((sim(qw, dw) for dw in vc), default=0.0)
            if b > 0:
                s += b * idf(qw)
                ms.add(i)
        if e.get("role") != "fact" and any(sim(sw, dw) > 0 for sw in sy for dw in vc):
            s += 2.2
        sc[eid], mq[eid], fa[eid] = s, ms, hf

    iq, mi = set(), 0.0
    for e in ue:
        if not el(e):
            v = sc[e["id"]]
            mi = max(mi, v)
            if v >= 1.5:
                iq.update(mq[e["id"]])

    eids = {e["id"] for e in els}
    gt = [(sc[e["id"]], e["id"]) for e in els if sc[e["id"]] >= 2.1 and (fa[e["id"]] or (mq[e["id"]] - iq) or mi < sc[e["id"]] * 0.9)]
    if not gt:
        return []

    out = [i for _, i in sorted(gt, reverse=True)]
    for i in list(out):
        for p in at(by[i]).get("participants") or []:
            if p in eids and p not in out:
                out.append(p)
    for e in els:
        if e["id"] not in out and any(p in out for p in at(e).get("participants") or []):
            out.append(e["id"])
    for _, i in sorted(((sc[e["id"]], e["id"]) for e in els if sc[e["id"]] >= 1.4), reverse=True):
        if i not in out:
            out.append(i)
    return out[:k]


in_dir, out_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input"), os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(out_dir, exist_ok=True)
for fn in sorted(os.listdir(in_dir)):
    if fn.endswith(".in"):
        with open(os.path.join(in_dir, fn), encoding="utf-8") as f:
            res = solve(json.load(f))
        with open(os.path.join(out_dir, fn[:-3] + ".out"), "w", encoding="utf-8") as f:
            json.dump(res, f)
