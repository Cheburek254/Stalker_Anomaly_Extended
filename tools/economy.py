"""Read local 1.5.3 configs. Keep game-derived stock data in ignored build/."""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import json
import math
import re
import statistics

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build"
AREAS = {"agroprom", "bar", "darkvalley", "deadcity", "escape", "marsh",
         "military", "pripyat2", "yantar", "dynamic", "red_forest", "jupiter"}

def parse(path):
    sections = {}
    row = None
    for raw in path.read_text("cp1251", errors="replace").splitlines():
        line = raw.partition(";")[0].strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            name, _, tail = line[1:].partition("]")
            row = sections[name] = {"_parents": tail.lstrip(" :").replace(" ", "").split(",")}
        elif row is not None:
            k, _, v = line.partition("=")
            row[k.strip()] = v.strip()
    return sections

def lookup(sections, name, key, seen=()):
    if name not in sections or name in seen:
        return None
    row = sections[name]
    if key in row:
        return row[key]
    for parent in reversed(row["_parents"]):
        value = lookup(sections, parent, key, (*seen, name))
        if value is not None:
            return value
    return None

def reward_pools(game):
    samples = defaultdict(list)
    for area in sorted(AREAS):
        for name, row in parse(game / f'configs/misc/task/tm_{area}.ltx').items():
            if name.startswith("drx_sl_") or row.get("storyline")=="true" or row.get("precondition")=="false":
                continue
            if area!="dynamic" and int(row.get("repeat_timeout",0))<=0:
                continue
            if area=="pripyat2" and not ("monolith" in name or "haron" in name):
                continue
            m = re.search(r"=reward_(random_)?money\((\d+)(?::(\d+))?\)",row.get("on_complete",""))
            if not m:
                continue
            reward = int(m[2])*1.25
            if m[1]:
                reward = (math.ceil(reward/50)+math.ceil(int(m[3])*1.25/50))*25
            samples[area].append(reward)
    return dict(samples)

def rewards(game):
    return {k:dict(n=len(v),mean=round(statistics.mean(v),2)) for k,v in reward_pools(game).items()}

def catalog(game):
    data = game/"configs/items"
    trade = data/"trade"
    preset = parse(trade/"presets/trade_presets.ltx")
    discounts = parse(trade/"presets/trade_discounts.ltx")
    items = {}
    for folder in ("items","weapons","outfits"):
        for path in sorted((data/folder).rglob("*.ltx")):
            for name,row in parse(path).items():
                if name not in items or "cost" in row:
                    items[name] = row
    with (ROOT/"data/traders.csv").open(encoding="utf-8-sig",newline="") as src:
        traders=list(csv.DictReader(src,delimiter=";"))
    profiles={}
    missing=set()
    for profile in sorted({t["profile"] for t in traders}):
        sections = {**preset, **parse(trade/(profile+".ltx"))}
        trader=sections["trader"]
        tier=trader["buy_supplies"].split(",")[-1].strip()
        disc=discounts[trader["discounts"]]
        stock=profiles[profile]={}
        for item,qty in sections[tier].items():
            if item=="_parents" or not qty:
                continue
            parts=qty.split(",")
            count=float(parts[0])
            if not count.is_integer():
                missing.add(item)
                continue
            count=int(count)
            chance=float(parts[1]) if len(parts)>1 else 1
            base=lookup(items,item,"cost")
            if not base or not re.fullmatch(r"\d+(\.\d+)?",base):
                missing.add(item)
                continue
            if float(base)<=0 or count<=0 or chance<=0:
                continue
            def factor(side):
                entry=lookup(sections,trader[side+"_condition"],item)
                if entry=="":
                    return 0
                # utils_item.script uses tonumber(value[1]) or 1 for malformed entries.
                try:
                    multiplier = float(entry.split(",")[0]) if entry else 1
                except ValueError:
                    multiplier = 1
                return float(disc[side])*multiplier
            sell,buy=factor("sell"),factor("buy")
            if sell<=0:
                continue
            stock[item]=dict(base=int(float(base)),target=max(1,math.floor(count*chance+0.5)),
                             ask=sell,bid=buy,rolls=count,chance=chance)
    return dict(traders=[dict(id=t["npc_id"],name=t["name"],area=t["level"],profile=t["profile"]) for t in traders],
                profiles=profiles, missing=sorted(missing),rewards=rewards(game))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    facts=catalog(args.game)
    OUT.mkdir(exist_ok=True)
    (OUT/"stock153.json").write_text(json.dumps(facts,ensure_ascii=False,indent=2),"utf8")
    print(len(facts["traders"]),"traders,",len(facts["profiles"]),"profiles,",
          sum(len(facts["profiles"][t["profile"]]) for t in facts["traders"]),"pairs,",
          len({k for p in facts["profiles"].values() for k in p}),"items,",
          len(facts["missing"]),"unpriced sections")
    print(facts["rewards"])

if __name__=="__main__":
    main()
