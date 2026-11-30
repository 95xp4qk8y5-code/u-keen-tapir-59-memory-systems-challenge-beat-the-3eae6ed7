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
    return [t for w in re.findall(r"[a-z0-9+#]{2,}|\d", s.lower()) if w not in STOP and (t := stem(w)) not in STOP]
def best(a, words):
    return 2 if a in words else any(
        len(x) > 3 and (x + y).isalpha() and any(
            x in (y[:i] + y[i + 1:], y[:i] + y[i + 1:i + 2] + y[i] + y[i + 2:])
            for i in range(len(y))
        )
        for x, y in (sorted((a, b), key=len) for b in words)
    )
def solve(data):
    req = data["request"]
    q, scope, bud = list(dict.fromkeys(tok(req["query"]))), req["scope"], req["budget"]
    if not q or "user:universal" in scope:
        return []
    at = {e["id"]: e.get("attributes") or {} for e in data["events"] if e["owner"] == req["user"]}
    rows, term = {}, {}
    for e in data["events"]:
        i = j = e["id"]
        for _ in at:
            j = j in at and at[j].get("superseded_by") or j
        if j in at and not at[j].get("superseded_by"):
            term[i], t, a = j, e["content"], at[i]
            ps = [p for n in [a.get("canonical_name") or "", *(a.get("aliases") or ()), "live" * ("moved" in t)] if (p := tok(n))]
            words = set(tok(t)).union(*ps)
            rows[j] = [max([r, best(w, words)] + [x + 2 for p in ps if best(w, p) and (x := min(best(u, q) for u in p))]) for r, w in zip(rows.get(j, [0] * len(q)), q)]
    el, blk, pins = [], [0] * len(q), 0
    for i, r in rows.items():
        a = at[i]
        s = a.get("scope") or ()
        ok = "user:universal" not in s and (not scope or not s or any(x in scope for x in s)) and not (a.get("resolved_at") or a.get("type") == "open_question" or a.get("epistemic_status") in ("superseded", "archived"))
        if ok and not a.get("pinned"):
            el.append(i)
        else:
            pins += ok
            blk = list(map(max, blk, r))
    if bud.get("maxBeliefs") in range(pins + 1):
        return []
    ranked = [i for i in sorted(el, key=lambda i: -sum(rows[i])) if any(rows[i])]
    top = [i for i in ranked if max((h := [x for x, b in zip(rows[i], blk) if x >= max(2, b)]), default=0) > 2 or len(h) == len(q) > 1]
    pts = lambda i: [term.get(p, p) for p in at[i].get("participants") or ()]
    rel = [i for i in el if any(i in pts(t) or t in pts(i) for t in top)]
    return top and list(dict.fromkeys(top + rel + ranked))[:bud["top_k"]]
for f in os.listdir("/input"):
    json.dump(solve(json.load(open("/input/" + f))), open("/output/" + f[:-2] + "out", "w"))
