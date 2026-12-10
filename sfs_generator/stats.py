pass
import json
import os
import re

PRIORITY = {"实测": 4, "论文": 3, "推导": 2, "模型": 1, "占位": 0}
DIMS = (("半径", "BASE_DATA.radius"), ("重力", "BASE_DATA.gravity"),
        ("颜色", "BASE_DATA.mapColor"), ("起伏", "relief"),
        ("三轴", "AUX.triaxial_radii_km"))
SNAPSHOT = os.path.join("研究数据", "helio_snapshot.jsonl")
LEDGER = os.path.join("研究数据", "literature_values.json")


def prio(mark):
    pass
    return PRIORITY.get(str(mark or "").strip(), -1)


def _norm(x):
    return re.sub(r"[^0-9a-z]", "", str(x).lower())


def keys_of(name):
    pass
    out = set()
    txt = str(name or "").strip()
    m = re.match(r"\s*(\d+)\s", txt)
    if m:
        out.add(m.group(1))
    base = re.sub(r"\([^)]*\)", " ", txt)
    out.add(_norm(txt))
    out.add(_norm(re.sub(r"^\s*\d+\s*", "", base).strip()))
    for p in re.findall(r"\(([^)]*)\)", txt):
        p = p.strip()
        if len(p) >= 6 and re.search(r"[A-Za-z]", p) and re.search(r"\d", p):
            out.add(_norm(p))
    return {k for k in out if k}


def dataset(root):
    if not os.path.exists(os.path.join(root, SNAPSHOT)):
        raise RuntimeError("数据集快照不存在"
                           "（作者自用研究数据，未随开源版发布；stats 工具依赖它）")
    rows = []
    with open(os.path.join(root, SNAPSHOT), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def ledger(root):
    p = os.path.join(root, LEDGER)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def ledger_for(name, led):
    pass
    base = {}
    if name in led:
        base.update(led[name])
    kk = keys_of(name)
    for other, fields in led.items():
        if other == name:
            continue
        ok_ = keys_of(other)
        if not (ok_ and ok_ <= kk):
            continue
        for k, v in fields.items():
            cur = base.get(k)
            if cur is None or prio((v or {}).get("mark")) > prio((cur or {}).get("mark")):
                base[k] = v
    return base


def merged_fields(row, led):
    pass
    out = {}
    for k, v in (row.get("fields") or {}).items():
        if v and v.get("value") not in (None, "", []):
            out[k] = {"value": v.get("value"), "mark": v.get("mark")}
    for k, v in (ledger_for(row["name"], led) or {}).items():
        if not v or v.get("value") in (None, "", []):
            continue
        cur = out.get(k)
        if cur and prio(cur.get("mark")) >= prio(v.get("mark")):
            continue
        out[k] = {"value": v.get("value"), "mark": v.get("mark")}
    return out


def coverage(root):
    pass
    rows, led = dataset(root), ledger(root)
    table, marks = {}, set()
    for label, key in DIMS:
        c = {}
        for r in rows:
            f = merged_fields(r, led).get(key)
            mark = (f or {}).get("mark") or ("缺" if not f else "(无标记)")
            c[mark] = c.get(mark, 0) + 1
            marks.add(mark)
        table[label] = c
    for label, c in table.items():
        if sum(c.values()) != len(rows):
            raise ValueError("守恒自检失败：%s 计数 %d ≠ 天体总数 %d（口径漏算了）"
                             % (label, sum(c.values()), len(rows)))
    return {"bodies": len(rows), "marks": sorted(marks), "table": table,
            "scope": "数据集与台账（作者自用，未随包发布）"}


def parse_rule(rule):
    pass
    parts, exclude = rule.split("!"), set()
    if len(parts) == 2:
        exclude = {x.strip() for x in parts[1].split(",") if x.strip()}
    want = []
    for item in parts[0].split(";"):
        if not item.strip():
            continue
        key, _, mk = item.partition("=")
        allowed = {x.strip() for x in mk.split(",") if x.strip()}
        want.append((key.strip(), allowed))
    return want, exclude


def roster(root, rule, limit=20):
    pass
    want, exclude = parse_rule(rule)
    rows, led = dataset(root), ledger(root)
    ok, why = [], {}
    for r in rows:
        f = merged_fields(r, led)
        bad = []
        for key, allowed in want:
            v = f.get(key)
            mark = (v or {}).get("mark") or "缺"
            if mark in exclude or mark not in allowed:
                bad.append("%s=%s" % (key.split(".")[-1], mark))
        if bad:
            why[r["name"]] = "、".join(bad)
        else:
            ok.append(r["name"])
    return {"rule": rule, "total": len(rows), "count": len(ok),
            "names": ok[:limit], "truncated": len(ok) > limit,
            "excluded_sample": sorted(why.items())[:limit],
            "scope": "数据集 + 台账（合并口径与出包一致）"}
