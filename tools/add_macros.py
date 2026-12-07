#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fat and carbs on every plate, from the composition table.

Added 7 December 2026, when Jon's targets moved to muscle gain: ~2,200 kcal,
170g protein, ~70g fat, ~220g carbs. Until then the planner only carried kcal,
protein, fibre and salt, so nothing knew what a plate's fat or carbs were.

A plate's kcal is the figure everything else is built on, so fat and carbs are
taken as that plate's share of the batch: batch fat x plate kcal / batch kcal.
Mixes (the smoothies and breakfasts weighed per person) are costed directly,
which is what check.py holds them to. Bought things with no ingredient list
carry label or best-estimate figures in BOUGHT below.

Run after adding or changing a recipe or a fixed item; it is safe to re-run.

    python3 tools/add_macros.py
"""
import json, io, re, os

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P = lambda n: os.path.join(BASE, n)
COMP = json.load(io.open(P("composition.json"), encoding="utf-8"))["items"]
DATA = json.load(io.open(P("recipes.json"), encoding="utf-8"))
PLAN = io.open(P("plan.html"), encoding="utf-8").read()

# the shopping line counts these in units, the table is per 100ml or 100g
UNIT = {"Huel Black ready-to-drink": 500, "Milbona high-protein drink (Lidl)": 330,
        "Huel protein bar": 51}
EQUIV = {"Skyr": "Plain Skyr", "Skyr, plain or raspberry": "Plain Skyr",
         "Whey": "Whey protein powder", "Vanilla protein powder": "Whey protein powder",
         "Milk": "Semi-skimmed milk", "Reduced-fat milk": "Semi-skimmed milk",
         "Porridge oats": "Rolled oats", "Whole roasted almonds": "Whole almonds",
         "Frozen cherries, pitted": "Frozen cherries", "Walnuts or almonds": "Walnuts",
         "Walnuts, chopped": "Walnuts", "Cinnamon, a pinch": "Ground cinnamon",
         "Blueberries, for the jam": "Frozen blueberries", "High-protein wrap": "High-protein wraps"}
SKIPPED = set()

def canon(n):
    if n in EQUIV: return EQUIV[n]
    if n.startswith("Banana"): return "Bananas"
    return n

def cost(rows):
    """rows of (item, grams) -> kcal, fat, carbs; anything not in the table is skipped"""
    t = {"kcal": 0.0, "fat": 0.0, "carbs": 0.0}
    for n, g in rows:
        c = COMP.get(canon(n))
        if not c: SKIPPED.add(n); continue
        g = float(g) * UNIT.get(canon(n), 1)   # one bottle is 500ml, not 1ml
        for k in t: t[k] += c.get(k, 0) * g / 100.0
    return t

def scaled(batch, kcal):
    if not batch["kcal"]: return None
    f = kcal / batch["kcal"]
    return round(batch["fat"] * f, 1), round(batch["carbs"] * f, 1)

def put(d, fc):
    """fat and carbs straight after protein, so the figures read in the usual order"""
    if not fc: return d
    # Fat that renders out and is poured away (the duck) is in the batch and not on the
    # plate. When the figures miss the plate's kcal by more than 12%, fat is the residual.
    p, (f, c) = d.get("protein", 0), fc
    if d.get("kcal") and abs((4 * p + 4 * c + 9 * f) / d["kcal"] - 1) > 0.12:
        fc = (round(max(0, (d["kcal"] - 4 * p - 4 * c) / 9), 1), c)
    out = {}
    for k, v in d.items():
        if k in ("fat", "carbs"): continue
        out[k] = v
        if k == "protein": out["fat"], out["carbs"] = fc
    return out

# ------------------------------------------------------------------ recipes.json
for r in DATA["recipes"]:
    batch = cost((i["item"], i["grams"]) for i in r["ingredients"])
    for who in ("jon", "cheryl"):
        p = r["plates"].get(who)
        if isinstance(p, dict) and p.get("kcal"):
            r["plates"][who] = put(p, scaled(batch, p["kcal"]))
        lp = ((r.get("leftover") or {}).get("portions") or {}).get(who)
        if isinstance(lp, dict) and lp.get("kcal"):
            new = put(lp, scaled(batch, lp["kcal"]))
            if isinstance(lp.get("overBand"), dict) and lp["overBand"].get("kcal"):
                new["overBand"] = put(lp["overBand"], scaled(batch, lp["overBand"]["kcal"]))
            r["leftover"]["portions"][who] = new
io.open(P("recipes.json"), "w", encoding="utf-8").write(
    json.dumps(DATA, ensure_ascii=False, indent=2) + "\n")

# ------------------------------------------------------------------ plan.html FIXED
MIX = dict(re.findall(r'FIXED\["([a-z0-9-]+)"\]\.mix = (\[.*?\]);', PLAN, re.S))
ING = {}
for rid, body in re.findall(r'FIXED\["([a-z0-9-]+)"\]\.ing\s*=\s*\{(.*?)\};', PLAN, re.S):
    ING[rid] = {who: re.findall(r'I\("([^"]+)",\s*([\d.]+)', part)
                for who, part in re.findall(r'(jon|cheryl|household):\s*(\[.*?\])', body, re.S)}
rows = lambda s: re.findall(r'\["([^"]+)",\s*([\d.]+)', s)

# A Sunday plate, per the card: 180g cooked meat, 200g roast potatoes, 280g veg, 60ml gravy.
ROAST_MEAT = {"beef": ("Beef roasting joint", 0.68), "pork": ("Pork roasting joint", 0.7),
              "chicken": ("Chicken breast, home-roasted", 1.0), "turkey": ("Turkey crown", 0.7),
              "lamb": ("Lamb roasting joint", 0.65), "ham": ("Gammon or roast ham joint", 0.75)}
def roast_rows(cut):
    meat, yl = ROAST_MEAT[cut]
    meat = meat if meat in COMP else "Beef roasting joint"
    yl = COMP.get(meat, {}).get("cookedYield") or yl
    return [(meat, 180 / yl), ("Potatoes, floury (Maris Piper or King Edward)", 200 / 0.78),
            ("Olive oil", 5), ("Carrots", 100), ("Broccoli", 100), ("Savoy cabbage", 80),
            ("Gravy granules", 6)]

# label figures or best estimates for one portion, as Jon eats it
BOUGHT = {
    "ms-bought":   {"jon": (24.0, 22.0)},   # M&S salmon and a Caesar box
    "prawns-pear": {"jon": (2.0, 21.0)},    # king prawns and a large pear
    "work-pizza":  {"jon": (30.0, 85.0)},   # a few slices, estimated
}

def jon_rows(rid):
    if rid in MIX: return rows(MIX[rid])
    if rid in ING and "jon" in ING[rid]: return ING[rid]["jon"]
    if rid.startswith("roast-"): return roast_rows(rid[6:])
    if rid == "sunday-roast": return roast_rows("beef")
    return None

def figures(rid, who, kcal):
    if rid in BOUGHT: return BOUGHT[rid].get(who)
    if who == "cheryl" and rid in ING and "cheryl" in ING[rid]:
        return scaled(cost(ING[rid]["cheryl"]), kcal)
    rs = jon_rows(rid)
    if not rs: return None
    b = cost(rs)
    if rid in MIX and who == "jon":   # weighed per person: costed as is
        return round(b["fat"], 1), round(b["carbs"], 1)
    return scaled(b, kcal)

def fix_obj(rid, who, body):
    kv = dict(re.findall(r"(\w+):([\d.]+)", body))
    kcal = float(kv.get("kcal", 0))
    body = re.sub(r",\s*(fat|carbs):[\d.]+", "", body)
    if not kcal: return re.sub(r"(protein:[\d.]+)", r"\1,fat:0,carbs:0", body)
    fc = figures(rid, who, kcal)
    if fc is None and who == "cheryl":   # her portion of Jon's, by calories
        j = re.search(r'"%s":\s*\{name:.*?jon:\{([^}]+)\}' % rid, PLAN, re.S).group(1)
        jk = float(dict(re.findall(r"(\w+):([\d.]+)", j)).get("kcal", 0))
        jf = jk and figures(rid, "jon", jk)
        if jf: fc = (round(jf[0] * kcal / jk, 1), round(jf[1] * kcal / jk, 1))
    if fc is None: print("no figures for", rid, who); return body
    return re.sub(r"(protein:[\d.]+)", r"\1,fat:%g,carbs:%g" % fc, body)

start, end = PLAN.index("const FIXED = {"), PLAN.index("const SMOOTHIE_DAYS")
block = PLAN[start:end]
parts = re.split(r'(\n\s*"[a-z0-9-]+":\s*\{name:)', block)
out, rid = parts[0], None
for p in parts[1:]:
    m = re.match(r'\n\s*"([a-z0-9-]+)":', p)
    if m: rid = m.group(1); out += p; continue
    for who in ("jon", "cheryl"):
        p = re.sub(r"(%s:\{)([^}]*)(\})" % who,
                   lambda mm: mm.group(1) + fix_obj(rid, who, mm.group(2)) + mm.group(3), p, count=1)
    out += p
PLAN = PLAN[:start] + out + PLAN[end:]
io.open(P("plan.html"), "w", encoding="utf-8").write(PLAN)
print("fat and carbs written")
if SKIPPED: print("not in the table, so not counted:", ", ".join(sorted(SKIPPED)))
