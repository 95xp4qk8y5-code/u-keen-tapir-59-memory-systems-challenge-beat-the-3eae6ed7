import json
import os
import re
STOP = """the a an and or but if then else when while because so as than that this these those there here where which who
whom whose what why how all any each every both either neither some many much more most few less least no not none
nothing something anything everything someone anyone everyone nobody one two three four five six seven eight nine ten
first second third last next other another same such own only just also too very quite rather almost already still
yet again ever never always often usually sometimes once twice instead otherwise however therefore thus hence although
though unless until since before after during within without about above below under over between among through
across along around against toward towards into onto upon from with by for of in on at to up down out off near far
I you he she it we they me him her us them my your his its our their mine yours hers ours theirs myself yourself
himself herself itself ourselves themselves is are was were be been being am have has had having do does did done
doing will would shall should can could may might must need ought let lets
say says said tell told ask asked answer answered call called give gave given take took taken made get got
gotten went gone come came see saw seen look looked find found know knew known think thought want wanted use used using""".split()
def stem(w):
    for s in ("ies", "ing", "ed", "s"):
        if len(w) > len(s) + 2 and w.endswith(s) and not w.endswith("ss"):
            return w[:-len(s)] + ("y" if s == "ies" else "")
    return w
def tok(s):
    return [t for w in re.findall(r"[a-z0-9+#]{2,}|\d", str(s).lower()) if w not in STOP and (t := stem(w)) not in STOP]
def best(a, s):
    return 2 if a in s else any(
        len(x) > 3 and (x + y).isalpha() and any(x in (y[:i] + y[i + 1:], y[:i] + y[i + 1:i + 2] + y[i] + y[i + 2:]) for i in range(len(y)))
        for x, y in (sorted((a, b), key=len) for b in s)
    )
def solve(d):
    r = d["request"]
    q, sc = list(dict.fromkeys(tok(r["query"]))), r["scope"]
    if not q or "user:universal" in sc:
        return []
    at = {e["id"]: e.get("attributes") or {} for e in d["events"] if e["owner"] == r["user"]}
    rows = {}
    for e in d["events"]:
        i = j = e["id"]
        for _ in at:
            j = j in at and at[j].get("superseded_by") or j
        if j in at and not at[j].get("superseded_by"):
            ws = tok(e["content"])
            ps = [p for n in [at[i].get("canonical_name"), *(at[i].get("aliases") or ()), "live" * ("mov" in ws)] if (p := tok(n))]
            rows[j] = [max(o, best(w, sum(ps, ws)), *(x + 2 for p in ps if best(w, p) and (x := min(best(u, q) for u in p)))) for o, w in zip(rows.get(j, [0] * len(q)), q)]
    el, blk, pins = [], [0] * len(q), 0
    for i, v in rows.items():
        g = at[i].get
        s = g("scope") or ()
        ok = "user:universal" not in s and (not sc or not s or any(x in sc for x in s)) and not (g("resolved_at") or g("type") == "open_question" or g("epistemic_status") in ("superseded", "archived"))
        if ok and not g("pinned"):
            el.append(i)
        else:
            pins += ok
            blk = list(map(max, blk, v))
    if r["budget"].get("maxBeliefs") in range(pins + 1):
        return []
    el.sort(key=lambda i: -sum(rows[i]))
    top = [i for i in el if any(h := [x > 2 for x, b in zip(rows[i], blk) if x >= max(2, b)]) or len(h) == len(q) > 1]
    return top and list(dict.fromkeys(top + [i for i in el if any(i in (at[t].get("participants") or ()) or t in (at[i].get("participants") or ()) for t in top)] + [i for i in el if any(rows[i])]))[:10]
for f in os.listdir("/input"):
    json.dump(solve(json.load(open("/input/" + f))), open("/output/" + f[:-2] + "out", "w"))
