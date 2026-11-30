#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cash-races · 台账管理（增改 / 事实 / 改口 / 从 v4 导入 / 统计）。

用法：
  python scripts/bank.py data/deals.json --init
  python scripts/bank.py data/deals.json --add --name "某赛" --organizer "某主办" \
      --kind race --organizer-type bigtech --url https://... --currency CNY \
      --cash-max 100000 --ladder "冠军:100000:1:0.005,亚军:50000:3:0.02" \
      --hours 20 --deadline-reg 2026-12-01 --deadline-sub 2026-12-20 \
      --gate proprietary_stack:convertible:16 --payout "赛后30天发放"
  python scripts/bank.py data/deals.json --add --name "某悬赏" --kind bounty \
      --unit-price 800 --units 5 --accept-prob 0.6 --cash-max 800 --hours 6
  python scripts/bank.py data/deals.json --add --name "某课题" --kind grant \
      --grant 300000 --accept-prob 0.1 --cash-max 300000 --hours 80
  python scripts/bank.py data/deals.json --fact --id 3 --field cash_max --value 80000 --tier A --source "官方页"
  python scripts/bank.py data/deals.json --correct --id 3 --field cash_max --old 60000 --new 80000 --basis "二等奖档位" --tier A
  python scripts/bank.py data/deals.json --import-v4 ../contest-scout/data/contests.json
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dates
import schema

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

NV = schema.NOT_VERIFIED


def die(msg, code=1):
    print("[错误] " + msg, file=sys.stderr)
    sys.exit(code)


# 覆盖台账匹配别名：检索员写的源名/URL 与台账 id 对不上时用
SOURCE_ALIASES = {
    "chinachallenge": ["中国创新挑战赛", "challenge.chinatorch"],
    "chinatorch-ts": ["chinatorch", "火炬中心"],
    "miit-ts": ["工信部", "miit.gov.cn"],
    "zj-kjt-ts": ["kjt.zj.gov.cn", "浙江省科技厅", "尖兵", "领雁"],
    "gd-kjt": ["gdstc", "广东省科技厅"],
    "js-kjt": ["jiangsu", "江苏省科技厅"],
    "sh-kjj": ["stcsm", "上海市科委"],
    "bj-kw": ["kw.beijing", "北京市科委"],
    "cast-kc": ["cast.org.cn", "科创中国"],
    "huawei-challenge": ["chaspark", "华为难题揭榜", "火花奖"],
    "butian": ["butian"],
    "vulbox": ["vulbox"],
    "hackerone": ["hackerone"],
    "bugcrowd": ["bugcrowd"],
    "algora": ["algora"],
    "issuehunt": ["issuehunt"],
    "gitcoin": ["gitcoin"],
    "ospp": ["开源之夏", "ospp", "summer-ospp"],
    "juejin-camp": ["juejin", "掘金"],
    "csdn-blog": ["csdn"],
    "tencent-cloud-write": ["腾讯云开发者社区", "cloud.tencent"],
    "infoq-write": ["infoq"],
    "aliyun-write": ["developer.aliyun", "阿里云开发者"],
    "wechat-mp": ["微信公众号", "mp.weixin"],
    "xhs-creator": ["小红书"],
    "bilibili-creator": ["bilibili"],
    "zhihu": ["知乎"],
    "shipinhao": ["视频号"],
    "oschina": ["oschina"],
    "nowcoder": ["nowcoder", "牛客"],
    "competehub": ["competehub"],
    "ai-contest-radar": ["ai-contest-radar"],
    "saikr": ["saikr", "赛氪"],
    "cnchuangsai": ["cnchuangsai", "创赛网"],
    "cchccc": ["cchccc", "创成汇"],
    "supermatch": ["supermatch"],
    "v2ex-ai-contest": ["v2ex"],
    "tianchi": ["tianchi"],
    "aliyun-dev": ["developer.aliyun", "阿里云开发者社区"],
    "tencent-cloud": ["cloud.tencent"],
    "huawei-dev": ["developer.huaweicloud"],
    "volcengine": ["volcengine"],
    "coze-cn": ["coze"],
    "baidu-aistudio": ["aistudio", "飞桨"],
    "alipay-tbox": ["aipay", "支付宝百宝箱"],
    "xfyun": ["xfyun", "讯飞"],
    "modelscope": ["modelscope", "魔搭"],
    "juejin": ["juejin"],
    "xhs": ["小红书"],
    "bilibili": ["bilibili"],
    "mlh": ["mlh"],
}


def _source_matches(src, key):
    sid = str(src.get("id") or "").lower()
    name = str(src.get("name") or "").lower()
    k = str(key).lower()
    if sid and sid == k:
        return True
    for alias in SOURCE_ALIASES.get(sid, []):
        if alias.lower() in k:
            return True
    if name and name in k:
        return True
    url = str(src.get("url") or "").lower()
    if url:
        host = url.split("//")[-1].split("/")[0]
        host = host[4:] if host.startswith("www.") else host
        if host and host in k:
            return True
    return False


def now_iso():
    return datetime.now(dates.CST).isoformat(timespec="seconds")





def load(path):
    if not os.path.exists(path):
        die("文件不存在：%s（先 --init 或 --import-v4）" % path)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {"items": data}
    data.setdefault("items", [])
    return data


def save(path, data):
    data["version"] = schema.VERSION
    data["updated_at"] = now_iso()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    print("已保存：%s（%d 条）" % (path, len(data["items"])))


def norm(s):
    t = str(s or "").lower()
    for a, b in (("（", "("), ("）", ")"), ("：", ":"), ("，", ",")):
        t = t.replace(a, b)
    return re.sub(r"[\s\-_·、,。.!?《》<>【】\[\]\"'“”‘’/\\|]+", "", t)


def dedup_key(name, organizer):
    return "%s@@%s" % (norm(name), norm(organizer))


def find(data, idv):
    for it in data["items"]:
        if it.get("id") == idv:
            return it
    return None


def parse_ladder(spec):
    rows = []
    for part in str(spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        bits = [b.strip() for b in part.split(":")]
        if len(bits) < 2:
            die("--ladder 格式：名称:金额:名额:概率，收到 %r" % part)
        try:
            rows.append({"tier": bits[0], "amount": float(bits[1]),
                         "slots": int(bits[2]) if len(bits) > 2 and bits[2] else 1,
                         "prob": float(bits[3]) if len(bits) > 3 and bits[3] else None})
        except ValueError:
            die("--ladder 数值解析失败：%r" % part)
    return rows


def parse_gates(specs):
    out = []
    for s in specs or []:
        bits = [b.strip() for b in str(s).split(":")]
        code = schema.canonical_gate(bits[0])
        if not code:
            die("未知门槛码 %r。可选：%s" % (bits[0], "、".join(schema.GATE_CODES)))
        base = schema.GATES[code]
        sev = bits[1] if len(bits) > 1 and bits[1] else base["severity"]
        if sev not in ("hard", "convertible", "unknown"):
            die("严重度只能是 hard/convertible/unknown：%r" % sev)
        cost = float(bits[2]) if len(bits) > 2 and bits[2] else base["cost_hours"]
        out.append({"gate": code, "severity": sev, "resolve": base["resolve"], "cost_hours": cost})
    return out


def empty_item(new_id):
    return {
        "id": new_id, "key": "", "name": "", "organizer": NV, "organizer_type": "other",
        "kind": "race", "url": "", "official_sources": [], "status": "discovered",
        "grade": "N", "currency": "CNY",
        "cash_max": 0.0, "cash_pool": 0.0, "cash_equiv": "", "noncash": "",
        "cash_structure": [], "cash_structure_text": "",
        "ev_model": "missing", "ev": None, "ev_basis": "",
        "unit_price": None, "units": None, "accept_prob": None, "grant_amount": None,
        "hours": None,
        "deadline_registration": NV, "deadline_submission": NV,
        "deadline_conflicts": [], "deadline_note": "",
        "gates": [], "track": NV, "topic": NV, "eligibility": NV, "payout": NV,
        "evidence": NV, "perennial": False,
        "certainty": None, "certainty_basis": "",
        "media_need": "none", "notes": "", "facts": [], "corrections": [],
        "decision_locked": None, "added_at": now_iso(), "verified_at": "",
        "last_checked_at": "",
    }


def apply_fields(it, args):
    if args.organizer is not None:
        it["organizer"] = args.organizer
    if args.organizer_type:
        if args.organizer_type not in ("bigtech", "gov", "community", "overseas", "other"):
            die("organizer-type 只能是 bigtech/gov/community/overseas/other")
        it["organizer_type"] = args.organizer_type
    if args.kind:
        if args.kind not in schema.KINDS:
            die("kind 只能是 %s" % "、".join(schema.KINDS))
        it["kind"] = args.kind
    if args.url is not None:
        it["url"] = args.url
        if args.url and args.url not in it["official_sources"]:
            it["official_sources"].append(args.url)
    if args.status:
        if args.status not in schema.STATUSES:
            die("非法 status=%r，可选：%s" % (args.status, "、".join(schema.STATUSES)))
        it["status"] = args.status
    if args.currency:
        if args.currency.upper() not in schema.CURRENCIES:
            die("未知币种 %r，可选：%s" % (args.currency, "、".join(schema.CURRENCIES)))
        it["currency"] = args.currency.upper()
    for attr, key in (("cash_max", "cash_max"), ("cash_pool", "cash_pool")):
        v = getattr(args, attr, None)
        if v is not None:
            if float(v) < 0:
                die("--%s 不能为负" % attr.replace("_", "-"))
            it[key] = float(v)
    for attr, key in (("cash_equiv", "cash_equiv"), ("noncash", "noncash"),
                      ("structure_text", "cash_structure_text"),
                      ("track", "track"), ("topic", "topic"),
                      ("eligibility", "eligibility"), ("payout", "payout"),
                      ("evidence", "evidence"), ("certainty_basis", "certainty_basis"),
                      ("deadline_note", "deadline_note")):
        v = getattr(args, attr, None)
        if v is not None:
            it[key] = v or NV
    if args.evidence and args.evidence not in schema.EVIDENCE_TIERS:
        die("--evidence 只能是 A/B/C/D")
    if args.certainty is not None:
        it["certainty"] = float(args.certainty)
    if args.ladder:
        it["cash_structure"] = parse_ladder(args.ladder)
    if args.unit_price is not None:
        it["unit_price"] = float(args.unit_price)
    if args.units is not None:
        it["units"] = float(args.units)
    if args.accept_prob is not None:
        it["accept_prob"] = float(args.accept_prob)
    if args.grant is not None:
        it["grant_amount"] = float(args.grant)
    if args.hours is not None:
        if float(args.hours) <= 0:
            die("--hours 必须 > 0")
        it["hours"] = float(args.hours)
    if args.deadline_reg is not None:
        it["deadline_registration"] = args.deadline_reg or NV
    if args.deadline_sub is not None:
        it["deadline_submission"] = args.deadline_sub or NV
    if args.deadline is not None:
        it["deadline_registration"] = args.deadline
    if args.conflict:
        for spec in args.conflict:
            bits = [b.strip() for b in spec.split("@")]
            it["deadline_conflicts"].append({
                "value": bits[0] if bits else "", "source": bits[1] if len(bits) > 1 else "",
                "tier": bits[2] if len(bits) > 2 else "C",
                "checked_at": bits[3] if len(bits) > 3 else now_iso()[:10]})
    if args.gate:
        it["gates"] = parse_gates(args.gate)
    elif args.gate_set is not None:
        it["gates"] = parse_gates(args.gate_set.split(",")) if args.gate_set else []
    if args.media:
        if args.media not in schema.MEDIA_NEEDS:
            die("media 只能是 %s" % "、".join(schema.MEDIA_NEEDS))
        it["media_need"] = args.media
    if args.notes is not None:
        it["notes"] = args.notes
    if args.last_checked is not None:
        it["last_checked_at"] = args.last_checked
    # 期望现金模型：有结构就用结构，否则留 missing（绝不拿票面兜底）
    if it.get("cash_structure"):
        it["ev_model"] = "ladder"
    elif it.get("unit_price") is not None and it.get("units") is not None:
        it["ev_model"] = "unit"
    elif it.get("grant_amount") is not None and it.get("accept_prob") is not None:
        it["ev_model"] = "fixed"
    elif args.ev_model:
        it["ev_model"] = args.ev_model
    if args.ev_basis:
        it["ev_basis"] = args.ev_basis
    if args.ev is not None:
        it["ev"] = float(args.ev)
        if not args.ev_model:
            die("手填 --ev 必须同时给 --ev-model 与 --ev-basis（否则无法复核来源）")
    ev, model, basis = schema.compute_ev(it)
    it["ev"] = ev
    it["ev_model"] = model
    if basis:
        it["ev_basis"] = basis
    # 档位与行动截止
    it["grade"] = args.grade or schema.grade_for_cash(it.get("cash_max"), it.get("currency", "CNY"))
    if args.grade and args.grade not in schema.GRADES:
        die("非法 grade=%r" % args.grade)
    reg = dates.parse_dt(it.get("deadline_registration"))
    sub = dates.parse_dt(it.get("deadline_submission"))
    cand = [x for x in (reg, sub) if x]
    if cand:
        it["deadline"] = min(cand).isoformat()[:16]
    return it


def post_check(it):
    w = []
    if it.get("cash_max") and it.get("ev_model") == "missing":
        w.append("票面现金 %s 但 EV 未核实：补 --ladder / --unit-price+--units / --grant+--accept-prob"
                 % it["cash_max"])
    if it.get("kind") in ("bounty", "creator") and it.get("unit_price") is None:
        w.append("%s 类最好登记 --unit-price 与 --units（单价×件数）才能算 EV"
                 % schema.KIND_LABELS.get(it["kind"], it["kind"]))
    if it.get("evidence") == schema.NOT_VERIFIED:
        w.append("缺 --evidence（A/B/C/D）：报告里无法判断这条能不能当事实用")
    miss = schema.missing_fields(it)
    if miss:
        w.append("必填 12 项仍缺 %d 项：%s" % (len(miss), "、".join(miss)))
    if not it.get("deadline_registration") and not it.get("deadline_submission"):
        w.append("没有任何截止日期：只能进「待核实」")
    if it.get("hours") is None:
        w.append("缺 --hours：算不出每小时期望")
    return w


def cmd_init(args):
    if os.path.exists(args.file) and not args.force:
        die("文件已存在：%s（--force 覆盖）" % args.file)
    save(args.file, {"version": schema.VERSION,
                     "schema_note": "现金机会台账：纯现金入主榜；准现金单列；门槛折算成本",
                     "items": []})


def cmd_add(args):
    data = load(args.file)
    if not args.name:
        die("--add 需要 --name")
    key = dedup_key(args.name, args.organizer)
    for it in data["items"]:
        if (it.get("key") or dedup_key(it.get("name"), it.get("organizer"))) == key:
            print("[跳过] 已存在 id=%s：%s" % (it.get("id"), it.get("name")))
            if args.force:
                apply_fields(it, args)
                save(args.file, data)
            return
    it = empty_item(max([x.get("id") or 0 for x in data["items"]] + [0]) + 1)
    it["name"] = args.name
    it["key"] = key
    apply_fields(it, args)
    if args.tier == "A":
        it["verified_at"] = now_iso()[:10]
        it["last_checked_at"] = now_iso()[:10]
    data["items"].append(it)
    print("[新增] id=%d %s（%s / %s 档，票面 %s %s，EV %s）"
          % (it["id"], it["name"], schema.KIND_LABELS[it["kind"]], it["grade"],
             it.get("cash_max"), it["currency"], it.get("ev")))
    for w in post_check(it):
        print("[提醒] " + w)
    save(args.file, data)


def cmd_update(args):
    data = load(args.file)
    it = find(data, args.id)
    if it is None:
        die("未找到 id=%s" % args.id)
    before = it.get("status")
    apply_fields(it, args)
    print("[更新] id=%s %s｜状态 %s → %s｜档位 %s｜票面 %s｜EV %s"
          % (it["id"], it["name"], before, it.get("status"), it.get("grade"),
             it.get("cash_max"), it.get("ev")))
    for w in post_check(it):
        print("[提醒] " + w)
    save(args.file, data)


def cmd_fact(args):
    data = load(args.file)
    it = find(data, args.id)
    if it is None:
        die("未找到 id=%s" % args.id)
    if not args.field or args.value is None:
        die("--fact 需要 --field 与 --value")
    rec = {"field": args.field, "value": args.value, "tier": args.tier,
           "source": args.source or NV, "checked_at": args.checked_at or now_iso()[:10]}
    if any(f.get("field") == rec["field"] and str(f.get("value")) == str(rec["value"])
           for f in it["facts"]):
        print("[跳过] 已有相同 fact")
        return
    it["facts"].append(rec)
    it["last_checked_at"] = rec["checked_at"]
    print("[事实] id=%s %s ← %s（%s 级）" % (it["id"], rec["field"], rec["value"], rec["tier"]))
    save(args.file, data)


def cmd_correct(args):
    data = load(args.file)
    it = find(data, args.id)
    if it is None:
        die("未找到 id=%s" % args.id)
    if not (args.field and args.old is not None and args.new is not None):
        die("--correct 需要 --field --old --new")
    it["corrections"].append({"field": args.field, "old": args.old, "new": args.new,
                              "basis": args.basis or "", "tier": args.tier,
                              "source": args.source or NV, "date": now_iso()[:10]})
    print("[改口] id=%s %s：%s → %s（依据 %s）" % (it["id"], args.field, args.old, args.new,
                                                args.basis or "未填"))
    if args.apply and args.field in it and args.field not in ("id", "facts", "corrections"):
        it[args.field] = args.new
        print("        已写入字段 %s" % args.field)
    save(args.file, data)


def cmd_lock(args):
    data = load(args.file)
    it = find(data, args.id)
    if it is None:
        die("未找到 id=%s" % args.id)
    if args.decision == "abandoned":
        it["decision_locked"] = "abandoned"
        it["status"] = "excluded"
        if args.why:
            it["facts"].append({"field": "decision", "value": "用户放弃：" + args.why,
                                "tier": "A", "source": "用户确认", "checked_at": now_iso()[:10]})
        print("[锁定] id=%s 标记本人已放弃" % it["id"])
    else:
        it["decision_locked"] = None
        if it.get("status") == "excluded":
            it["status"] = "watching"
        print("[解锁] id=%s 状态 → %s" % (it["id"], it.get("status")))
    save(args.file, data)


def _trunc(s, n):
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def cmd_list(args):
    data = load(args.file)
    rows = data["items"]
    if args.kind:
        rows = [r for r in rows if r.get("kind") in args.kind.split(",")]
    if args.grade:
        rows = [r for r in rows if r.get("grade") in args.grade.split(",")]
    if args.live:
        rows = [r for r in rows if r.get("status") not in schema.DEAD_STATUSES]
    rows = sorted(rows, key=lambda r: (schema.GRADES.index(r.get("grade", "N")),
                                       r.get("deadline") or "9999"))
    print("%-3s %-2s %-12s %-11s %-28s %-8s %s" % ("ID", "档", "形态", "状态", "机会", "票面", "截止"))
    print("-" * 100)
    for it in rows:
        print("%-3s %-2s %-12s %-11s %-28s %-8s %s" % (
            it.get("id"), it.get("grade", "?"), schema.KIND_LABELS.get(it.get("kind"), "?"),
            it.get("status", "?"), _trunc(it.get("name", ""), 26),
            "%.0f" % float(it.get("cash_max") or 0), (it.get("deadline") or "")[:10]))
    print("\n共 %d 条" % len(rows))


def cmd_stats(args):
    data = load(args.file)
    from collections import Counter
    items = data["items"]
    today = dates.parse_dt(args.today) if getattr(args, "today", None) else datetime.now(dates.CST)
    status_live, expired = [], []
    for it in items:
        if it.get("status") in schema.DEAD_STATUSES:
            continue
        _, _, act, _, _ = dates.resolve_deadlines(it)
        d = dates.days_left(act, today)
        if act is not None and act.year < 2090 and d is not None and d < 0:
            expired.append(it)
        else:
            status_live.append(it)
    print("共 %d 条（日期在窗（未扣红线/门槛）%d｜已过截止 %d｜有效在窗 %d）"
          % (len(items), len(status_live) + len(expired), len(expired), len(status_live)))
    print("形态：%s" % dict(Counter(it.get("kind") for it in items)))
    print("档位：%s" % dict(Counter(it.get("grade") for it in items)))
    print("状态：%s" % dict(Counter(it.get("status") for it in items)))
    print("EV 模型：%s" % dict(Counter(it.get("ev_model") for it in items)))
    cash = sum(schema.cny_value(it.get("cash_max"), it.get("currency")) for it in status_live)
    ev = sum((it.get("ev") or 0) for it in status_live if it.get("ev") is not None)
    print("有效在窗票面现金合计（折人民币）：%s ｜ 已算 EV 合计：%s" % (cash, ev))
    print("必填 12 项有缺失：%d 条" % sum(1 for it in items if schema.missing_fields(it)))
    print("事实 %d 条 ｜ 改口 %d 条"
          % (sum(len(it.get("facts") or []) for it in items),
             sum(len(it.get("corrections") or []) for it in items)))
    if expired:
        print("\n已过截止但仍挂在台账（雷达会自动归入附录 E，是否关闭由你决定）：")
        for it in sorted(expired, key=lambda x: dates.resolve_deadlines(x)[2] or datetime.now(dates.CST))[:12]:
            _, _, act, _, _ = dates.resolve_deadlines(it)
            print("  #%s %s（截止 %s）" % (it.get("id"), it.get("name"),
                                          act.strftime("%Y-%m-%d") if act else "—"))


def cmd_dupes(args):
    import difflib, re as _re

    def norm_name(s):
        return _re.sub(r"[^\w\u4e00-\u9fff]", "", str(s or ""))

    data = load(args.file)
    items = data["items"]
    pairs = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            na, nb = norm_name(a.get("name")), norm_name(b.get("name"))
            ratio = difflib.SequenceMatcher(None, na, nb).ratio()
            same_org = dedup_key(a.get("name"), a.get("organizer")) == \
                dedup_key(b.get("name"), b.get("organizer"))
            lcs = difflib.SequenceMatcher(None, na, nb).find_longest_match(
                0, len(na), 0, len(nb)).size
            if ratio >= 0.8 or (same_org and ratio >= 0.68) or (lcs >= 10 and ratio >= 0.68):
                pairs.append((max(ratio, lcs / max(len(na), len(nb), 1)), a, b))
    if not pairs:
        print("未发现疑似重复（阈值：相似度 0.80 / 同主办 0.68 / 共同长片段 ≥10 字且相似度 0.68）。")
        return 0
    print("疑似重复 %d 对（人工确认后合并/删除）：" % len(pairs))
    for ratio, a, b in sorted(pairs, key=lambda x: -x[0]):
        print("\n相似度 %.2f" % ratio)
        print("  #%s %s ｜ %s ｜ 证据 %s" % (a.get("id"), a.get("name"), a.get("status"), a.get("evidence")))
        print("  #%s %s ｜ %s ｜ 证据 %s" % (b.get("id"), b.get("name"), b.get("status"), b.get("evidence")))
    return 0


def cmd_import_v4(args):
    """把旧台账（contest-scout v4 / cash-races v1 同构）导入合并版，全量保留。"""
    src = args.import_v4
    if not os.path.exists(src):
        die("源台账不存在：%s" % src)
    with open(src, "r", encoding="utf-8") as f:
        v4 = json.load(f)
    data = load(args.file) if os.path.exists(args.file) else {"items": [], "version": schema.VERSION}
    have = {dedup_key(it.get("name"), it.get("organizer")) for it in data["items"]}
    added = []
    next_id = max([x.get("id") or 0 for x in data["items"]] + [0]) + 1
    for it in v4.get("items") or []:
        cash = float(it.get("prize_cash") or it.get("cash_max") or 0)
        key = dedup_key(it.get("name"), it.get("organizer"))
        if key in have:
            continue
        n = empty_item(next_id)
        next_id += 1
        n["key"] = key
        n["name"] = it.get("name", "")
        n["organizer"] = it.get("organizer") or NV
        n["organizer_type"] = it.get("organizer_type") or "other"
        n["kind"] = it.get("kind") or "race"
        n["url"] = it.get("url", "")
        n["official_sources"] = it.get("official_sources") or ([it["url"]] if it.get("url") else [])
        n["status"] = it.get("status") or "discovered"
        n["currency"] = it.get("currency") or "CNY"
        n["cash_max"] = cash
        n["cash_pool"] = float(it.get("prize_pool") or 0)
        n["cash_equiv"] = it.get("cash_equiv") or ""
        n["noncash"] = it.get("prize_kind") or it.get("noncash") or ""
        n["cash_structure_text"] = it.get("prize_detail") or it.get("cash_structure_text") or ""
        ladder = []
        for row in it.get("prize_ladder") or it.get("cash_structure") or []:
            ladder.append({"tier": row.get("tier"), "amount": row.get("amount", row.get("cash")),
                           "slots": row.get("slots"), "prob": row.get("prob")})
        n["cash_structure"] = ladder
        n["ev"] = it.get("prize_ev") if it.get("prize_ev") is not None else it.get("ev")
        n["ev_model"] = "legacy" if n["ev"] is not None else "missing"
        n["ev_basis"] = "旧台账迁移值：未按现金结构复算，需复核" if n["ev"] is not None else "未登记现金结构"
        n["hours"] = it.get("hours")
        n["deadline_registration"] = it.get("deadline_registration") or NV
        n["deadline_submission"] = it.get("deadline_submission") or NV
        n["deadline"] = it.get("deadline") or ""
        n["deadline_note"] = it.get("deadline_note") or ""
        n["deadline_conflicts"] = it.get("deadline_conflicts") or []
        gates = []
        for g in it.get("gates") or []:
            code = schema.canonical_gate(g.get("gate"))
            if not code:
                continue
            gates.append({"gate": code, "severity": g.get("severity") or schema.GATES[code]["severity"],
                          "resolve": g.get("resolve") or schema.GATES[code]["resolve"],
                          "cost_hours": g.get("cost_hours", schema.GATES[code]["cost_hours"])})
        n["gates"] = gates
        n["track"] = it.get("track") or NV
        n["topic"] = it.get("topic") or NV
        n["eligibility"] = it.get("threshold") or it.get("eligibility") or NV
        n["payout"] = it.get("payout_mechanism") or it.get("payout") or NV
        n["evidence"] = it.get("evidence") or _best_tier(it.get("facts") or [])
        n["certainty"] = it.get("certainty")
        n["certainty_basis"] = it.get("certainty_basis") or ""
        n["media_need"] = it.get("media_need") or "none"
        n["notes"] = it.get("notes") or ""
        n["facts"] = it.get("facts") or []
        n["corrections"] = it.get("corrections") or []
        n["decision_locked"] = it.get("decision_locked")
        n["added_at"] = it.get("added_at") or now_iso()
        n["verified_at"] = it.get("verified_at") or ""
        n["last_checked_at"] = it.get("last_checked_at") or ""
        n["grade"] = schema.grade_for_cash(n["cash_max"], n["currency"])
        data["items"].append(n)
        added.append(n["name"])
    save(args.file, data)
    print("导入 %d 条（含无现金项，统一进台账）" % len(added))


def _best_tier(facts):
    order = {"A": 0, "B": 1, "C": 2, "D": 3}
    tiers = [f.get("tier") for f in facts if isinstance(f, dict) and f.get("tier") in order]
    if not tiers:
        return NV
    return sorted(tiers, key=lambda t: order[t])[0]


def cmd_needs_structure(args):
    data = load(args.file)
    rows = [it for it in data["items"]
            if it.get("status") not in schema.DEAD_STATUSES
            and it.get("grade") in ("S", "A", "B")
            and (it.get("ev_model") in ("missing", "legacy"))]
    rows.sort(key=lambda it: (schema.GRADES.index(it.get("grade", "N")), -(it.get("cash_max") or 0)))
    print("待补现金结构（S/A/B 档，%d 条）：" % len(rows))
    for it in rows:
        print("")
        print("#%s [%s/%s] %s ｜ 票面 %s %s ｜ 当前 %s" % (
            it.get("id"), it.get("grade"), schema.KIND_LABELS.get(it.get("kind"), "?"),
            it.get("name"), it.get("cash_max"), it.get("currency"),
            "迁移值" if it.get("ev_model") == "legacy" else "未核实"))
        if it.get("kind") in ("bounty", "creator"):
            cmd = ("python scripts/bank.py %s --update --id %s --unit-price <单价> --units <件数> "
                   "--accept-prob <0~1>" % (args.file, it.get("id")))
        elif it.get("kind") == "grant":
            cmd = ("python scripts/bank.py %s --update --id %s --grant <经费> --accept-prob <0~1>"
                   % (args.file, it.get("id")))
        else:
            cmd = ('python scripts/bank.py %s --update --id %s '
                   '--ladder "<奖项>:<金额>:<名额>:<概率>,..."' % (args.file, it.get("id")))
        print("  " + cmd)
    return 0


def cmd_import_findings(args):
    """把检索员产出的 JSON（sweep/*.json）导入合并台账，并顺带更新覆盖台账。"""
    path = args.import_findings
    if not os.path.exists(path):
        die("找不到 findings：%s" % path)
    files = ([path] if os.path.isfile(path) else
             [os.path.join(path, n) for n in sorted(os.listdir(path)) if n.endswith(".json")])
    data = load(args.file) if os.path.exists(args.file) else {"items": [], "version": schema.VERSION}
    have = {dedup_key(it.get("name"), it.get("organizer")) for it in data["items"]}
    next_id = max([x.get("id") or 0 for x in data["items"]] + [0]) + 1
    added, dup, bad = [], [], []
    touched = {}
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8-sig") as f:
                payload = json.load(f)
        except Exception as e:
            bad.append("%s: %s" % (os.path.basename(fp), e))
            continue
        # 守卫：无 sources_checked 且条目自带 id 的文件属「更新指令/核查笔记」，
        # 不是新机会 findings，跳过以免把同一赛事重复入库。
        if not payload.get("sources_checked"):
            _items = payload.get("items") or []
            if _items and any(it.get("id") is not None for it in _items):
                bad.append("%s: 跳过（更新指令格式，非 findings）" % os.path.basename(fp))
                continue
        for item in payload.get("items") or []:
            name = (item.get("name") or "").strip()
            if not name:
                continue
            key = dedup_key(name, item.get("organizer") or NV)
            if key in have:
                dup.append(name)
                continue
            n = empty_item(next_id)
            next_id += 1
            n["key"] = key
            n["name"] = name
            n["organizer"] = item.get("organizer") or NV
            n["organizer_type"] = item.get("organizer_type") or "other"
            n["kind"] = schema.canonical_kind(item.get("kind"))
            n["url"] = item.get("url") or ""
            if n["url"]:
                n["official_sources"] = [n["url"]]
            cash = float(item.get("cash_max") or 0)
            n["cash_structure_text"] = item.get("cash_structure_text") or ""
            # 付款形态判定：只看「官方现金结构原文」，不看备注（避免备注里出现"代金券"被误判，见 #44）
            st = n["cash_structure_text"]
            notes0 = str(item.get("notes") or "")
            pay_note = ""
            quasi_kw = ("E卡", "E 卡", "京东卡", "礼品", "代金券", "话费", "返券")
            quasi_in_st = [k for k in quasi_kw if k in st]
            cash_in_st = ("现金" in st) or ("转账" in st)
            if quasi_in_st and not cash_in_st:
                n["cash_equiv"] = (item.get("cash_equiv") or st)[:80]
                pay_note = ("付款形态：官方原文用「%s」表述，按准现金单列、不进纯现金主榜。"
                            % "/".join(quasi_in_st))
                cash = 0.0
            elif quasi_in_st and cash_in_st:
                pay_note = ("⚠️ 付款形态混合（现金+%s），需向主办方确认比例。"
                            % "/".join(quasi_in_st))
            n["cash_max"] = cash
            n["currency"] = (item.get("currency") or "CNY").upper()
            n["cash_pool"] = float(item.get("cash_pool") or 0)
            if item.get("cash_equiv"):
                n["cash_equiv"] = item.get("cash_equiv")
            n["cash_structure_text"] = item.get("cash_structure_text") or ""
            n["cash_structure"] = [
                {"tier": r.get("tier"), "amount": r.get("amount", r.get("cash")),
                 "slots": r.get("slots"), "prob": r.get("prob")}
                for r in (item.get("cash_structure") or [])]
            n["unit_price"] = item.get("unit_price")
            n["units"] = item.get("units")
            n["accept_prob"] = item.get("accept_prob")
            n["grant_amount"] = item.get("grant_amount")
            n["payout"] = item.get("payout") or NV
            n["deadline_registration"] = item.get("deadline_registration") or NV
            n["deadline_submission"] = item.get("deadline_submission") or NV
            reg = dates.parse_dt(n["deadline_registration"])
            sub = dates.parse_dt(n["deadline_submission"])
            cand = [x for x in (reg, sub) if x]
            evergreen = schema.looks_evergreen(
                " ".join(str(x) for x in (n["deadline_registration"], n["deadline_submission"],
                                          item.get("deadline_note"), item.get("payout"),
                                          item.get("notes"))))
            n["perennial"] = bool(evergreen)
            n["deadline"] = min(cand).isoformat()[:16] if cand else ""
            n["deadline_note"] = item.get("deadline_note") or ""
            if evergreen:
                n["deadline_note"] = ("常设/滚动：" + "；".join(
                    str(x) for x in (n["deadline_registration"], n["deadline_submission"])
                    if x and x != NV) + ("；" + n["deadline_note"] if n["deadline_note"] else ""))
                n["deadline_registration"] = NV
                n["deadline_submission"] = NV
            n["eligibility"] = item.get("eligibility") or NV
            n["hours"] = item.get("hours")
            n["evidence"] = item.get("evidence_tier") or _best_tier(item.get("facts") or [])
            n["certainty"] = item.get("certainty")
            n["certainty_basis"] = item.get("certainty_basis") or ""
            n["notes"] = (pay_note + (item.get("notes") or "")).strip()
            n["facts"] = item.get("facts") or []
            if not n["facts"] and item.get("source_url"):
                n["facts"] = [{"field": "source", "value": item.get("source_url"),
                               "tier": n["evidence"] if n["evidence"] != NV else "C",
                               "source": item.get("source_url"), "checked_at": now_iso()[:10]}]
            gates = []
            for g in item.get("gates") or []:
                entry = schema.gate_entry(g)
                if not entry:
                    continue
                # 红线不许被导入降级：报名费/拉票/出镜/主体即媒体/学生/英文/地区/定邀/年龄/销售
                if entry["gate"] in schema.HARD_LINE_GATES:
                    entry["severity"] = "hard"
                # 课题/悬赏的「资格」不等于「行业资质缺失」：降为 unknown 待核
                elif n["kind"] in ("grant", "bounty") and entry["gate"] == "qualification_required" \
                        and entry["severity"] == "hard":
                    entry["severity"] = "unknown"
                gates.append(entry)
            n["gates"] = gates
            if n["perennial"]:
                n["status"] = "verified" if n["evidence"] in ("A", "B") else "discovered"
            elif not cand:
                n["status"] = "pending"
            elif n["evidence"] in ("A", "B"):
                n["status"] = "verified"
            else:
                n["status"] = "discovered"
            n["verified_at"] = now_iso()[:10] if n["evidence"] in ("A", "B") else ""
            n["last_checked_at"] = payload.get("swept_at") or now_iso()[:10]
            n["grade"] = schema.grade_for_cash(cash, n["currency"])
            # EV：有结构就按结构算，否则 missing（绝不拿票面兜底）
            if n["cash_structure"]:
                n["ev_model"] = "ladder"
            elif n["unit_price"] is not None and n["units"] is not None:
                n["ev_model"] = "unit"
            elif n["grant_amount"] is not None and n["accept_prob"] is not None:
                n["ev_model"] = "fixed"
            else:
                n["ev_model"] = "missing"
            ev, model, basis = schema.compute_ev(n)
            n["ev"], n["ev_model"] = ev, model
            n["ev_basis"] = item.get("ev_basis") or basis
            data["items"].append(n)
            have.add(key)
            added.append(n["name"])
        for s in payload.get("sources_checked") or []:
            if isinstance(s, dict):
                sid = s.get("source") or s.get("id") or s.get("name") or s.get("url")
                result = s.get("result") or s.get("status")
                found = s.get("found")
            else:
                sid, result, found = str(s), None, None
            if sid:
                touched[sid] = (payload.get("swept_at") or s.get("checked_at") or now_iso()[:10],
                                result, found)
    save(args.file, data)
    print("导入 %d 条；重复跳过 %d 条；解析失败 %d 个文件" % (len(added), len(dup), len(bad)))
    for b in bad:
        print("  [坏文件] " + b)
    if touched and args.coverage and os.path.exists(args.coverage):
        import difflib
        with open(args.coverage, "r", encoding="utf-8") as f:
            cov = json.load(f)
        hit = 0
        for src in cov.get("sources") or []:
            best_key = next((k for k in touched if _source_matches(src, k)), None)
            if best_key is None:
                name = str(src.get("name") or "").lower()
                sid = str(src.get("id") or "").lower()
                best_ratio = 0.0
                for key in touched:
                    k = str(key).lower()[:60]
                    ratio = max(difflib.SequenceMatcher(None, k, name).ratio(),
                                difflib.SequenceMatcher(None, k, sid).ratio())
                    if ratio > best_ratio:
                        best_key, best_ratio = key, ratio
                if best_ratio < 0.6:
                    best_key = None
            if best_key is not None:
                date, result, found = touched[best_key]
                src["last_checked"] = date
                src["found_last"] = int(found or 0)
                if result:
                    src["note"] = result
                hit += 1
        with open(args.coverage, "w", encoding="utf-8") as f:
            json.dump(cov, f, ensure_ascii=False, indent=2)
        print("覆盖台账已更新：%d 个源" % hit)


def main():
    p = argparse.ArgumentParser(description="contest-scout v5 台账管理")
    p.add_argument("file", nargs="?", default="data/contests.json")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--init", action="store_true")
    g.add_argument("--add", action="store_true")
    g.add_argument("--update", action="store_true")
    g.add_argument("--fact", action="store_true")
    g.add_argument("--correct", action="store_true")
    g.add_argument("--lock", action="store_true")
    g.add_argument("--list", action="store_true")
    g.add_argument("--stats", action="store_true")
    g.add_argument("--import-v4", dest="import_v4", metavar="V4_JSON")
    g.add_argument("--import-findings", dest="import_findings", metavar="JSON_OR_DIR",
                   help="导入检索员产出的 findings JSON（文件或目录）")
    g.add_argument("--needs-structure", dest="needs_structure", action="store_true",
                   help="列出 S/A/B 档缺 EV 的条目 + 补结构命令")
    g.add_argument("--dupes", action="store_true", help="疑似重复条目检测")
    p.add_argument("--today", help="--stats 时按该日期判断是否已过截止")

    p.add_argument("--id", type=int)
    p.add_argument("--name")
    p.add_argument("--organizer")
    p.add_argument("--organizer-type", dest="organizer_type")
    p.add_argument("--kind")
    p.add_argument("--url")
    p.add_argument("--status")
    p.add_argument("--grade")
    p.add_argument("--currency")
    p.add_argument("--evidence", help="证据等级 A/B/C/D")
    p.add_argument("--certainty", type=float, help="确定性 0-100（仅展示，不参与主排序）")
    p.add_argument("--cash-max", dest="cash_max", type=float)
    p.add_argument("--cash-pool", dest="cash_pool", type=float)
    p.add_argument("--cash-equiv", dest="cash_equiv")
    p.add_argument("--noncash")
    p.add_argument("--structure-text", dest="structure_text")
    p.add_argument("--ladder")
    p.add_argument("--unit-price", dest="unit_price", type=float)
    p.add_argument("--units", type=float)
    p.add_argument("--accept-prob", dest="accept_prob", type=float)
    p.add_argument("--grant", type=float)
    p.add_argument("--ev", type=float)
    p.add_argument("--ev-model", dest="ev_model")
    p.add_argument("--ev-basis", dest="ev_basis")
    p.add_argument("--hours", type=float)
    p.add_argument("--deadline")
    p.add_argument("--deadline-reg", dest="deadline_reg")
    p.add_argument("--deadline-sub", dest="deadline_sub")
    p.add_argument("--deadline-note", dest="deadline_note")
    p.add_argument("--conflict", action="append")
    p.add_argument("--gate", action="append")
    p.add_argument("--gate-set", dest="gate_set")
    p.add_argument("--track")
    p.add_argument("--topic")
    p.add_argument("--eligibility")
    p.add_argument("--payout")
    p.add_argument("--media", choices=schema.MEDIA_NEEDS)
    p.add_argument("--notes")
    p.add_argument("--last-checked", dest="last_checked")
    p.add_argument("--tier", choices=["A", "B", "C", "D"], default="C")
    p.add_argument("--field")
    p.add_argument("--value")
    p.add_argument("--source")
    p.add_argument("--checked-at", dest="checked_at")
    p.add_argument("--old")
    p.add_argument("--new")
    p.add_argument("--basis")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--decision", choices=["abandoned", "resume"])
    p.add_argument("--why")
    p.add_argument("--kind-filter", dest="kind_filter")
    p.add_argument("--live", action="store_true")
    p.add_argument("--coverage", help="--import-findings 时同步更新的覆盖台账路径")
    p.add_argument("--force", action="store_true")
    args = p.parse_args()

    if args.update and args.id is None:
        die("--update 需要 --id")
    if args.fact and (args.id is None or not args.field):
        die("--fact 需要 --id 与 --field")
    if args.correct and args.id is None:
        die("--correct 需要 --id")
    if args.lock and (args.id is None or not args.decision):
        die("--lock 需要 --id 与 --decision")

    if args.list:
        args.kind = args.kind or args.kind_filter
    handler = {"init": cmd_init, "add": cmd_add, "update": cmd_update, "fact": cmd_fact,
               "correct": cmd_correct, "lock": cmd_lock, "list": cmd_list,
               "stats": cmd_stats, "import_v4": cmd_import_v4,
               "import_findings": cmd_import_findings,
               "needs_structure": cmd_needs_structure, "dupes": cmd_dupes}
    for name in ("init", "add", "update", "fact", "correct", "lock", "list", "stats",
                 "import_v4", "import_findings", "needs_structure", "dupes"):
        if getattr(args, name):
            handler[name](args)
            return
    die("未指定操作")


if __name__ == "__main__":
    sys.exit(main())
