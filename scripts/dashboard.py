#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contest-scout v5 · 单文件 HTML 工作台（离线可读，无外部依赖）。

用法：
  python scripts/dashboard.py data/contests.json --today 2026-11-20 --out outputs/dashboard-2026-11-20.html
  python scripts/dashboard.py data/contests.json --today 2026-11-20 --out outputs/index.html

产物是一个自包含 HTML：内嵌数据与样式、无 CDN、可离线打开、可打印、可导出 CSV。
功能：KPI、按形态覆盖矩阵、缺口清单、筛选（形态/档位/状态/证据/关键词）、排序、
      标签页（全部 / 今天能开始 / 待补结构 / 本周截止 / 出局）、行展开看 12 项与事实/改口、
      毎行给出下一步命令（可直接复制到终端）。
"""

import argparse
import html
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dates
import radar
import schema

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def _money(x, currency="CNY"):
    return radar.fmt_money(x, currency)


GRADE_CLASS = {"S": "g-s", "A": "g-a", "B": "g-b", "C": "g-c", "N": "g-n"}
STATUS_CLASS = {
    "重点攻": "s-hot", "可做": "s-ok", "顺手": "s-meh",
    "先补现金结构": "s-todo", "红线": "s-dead", "已截止": "s-dead",
    "已排除": "s-dead", "本人已放弃": "s-dead", "待核实": "s-pending",
}


def status_class(decision):
    for k, v in STATUS_CLASS.items():
        if decision.startswith(k):
            return v
    return "s-meh"


def collect(file_path, today_dt):
    profile = radar._find(file_path, "profile.json")
    scope = radar.load_scope(file_path)
    cov = radar._find(file_path, "coverage.json")
    data = radar.load_json(file_path, {"items": []}) or {"items": []}
    items = data.get("items") if isinstance(data, dict) else data
    rows = [radar.evaluate(it, today_dt, profile, scope) for it in items]
    objective = (profile.get("preferences") or {}).get("objective") or "cash_first"
    live = sorted([r for r in rows if not r["dead"]], key=lambda r: radar.sort_key(r, objective))
    dead = [r for r in rows if r["dead"]]
    return profile, scope, cov, rows, live, dead, objective


def coverage_stats(cov, today_dt):
    if isinstance(today_dt, str):
        today_dt = dates.parse_dt(today_dt) or datetime.now(dates.CST)
    srcs = (cov or {}).get("sources") or []
    out = {}
    for kind in schema.KINDS:
        group = [s for s in srcs if kind in (s.get("kinds") or [])]
        scanned = stale = 0
        for s in group:
            last = dates.parse_dt(s.get("last_checked") or "")
            age = (today_dt.date() - last.date()).days if last else 9999
            if age <= int(s.get("cadence_days") or 7):
                scanned += 1
            else:
                stale += 1
        out[kind] = {"total": len(group), "scanned": scanned, "stale": stale}
    gaps = []
    for s in srcs:
        last = dates.parse_dt(s.get("last_checked") or "")
        age = (today_dt.date() - last.date()).days if last else 9999
        cad = int(s.get("cadence_days") or 7)
        if age > cad:
            gaps.append({"id": s.get("id"), "name": s.get("name"), "type": s.get("type"),
                         "kinds": s.get("kinds") or [], "age": age, "url": s.get("url") or ""})
    gaps.sort(key=lambda g: -g["age"])
    return out, gaps


def deadline_buckets(live):
    buckets = {"≤3天": [], "4–7天": [], "8–30天": [], ">30天/常设": [], "已截止": []}
    for r in live:
        d = r["days"]
        if r["perennial"] or d is None:
            buckets[">30天/常设"].append(r)
        elif d <= 3:
            buckets["≤3天"].append(r)
        elif d <= 7:
            buckets["4–7天"].append(r)
        elif d <= 30:
            buckets["8–30天"].append(r)
        else:
            buckets[">30天/常设"].append(r)
    return buckets


def next_command(r):
    base = "python scripts/bank.py data/contests.json --update --id %s" % r["id"]
    if r["ev"] is None:
        if r["kind"] in ("bounty", "creator"):
            return base + ' --unit-price <单价> --units <可做件数> --accept-prob <0~1>'
        if r["kind"] == "grant":
            return base + ' --grant <经费> --accept-prob <0~1>'
        return base + ' --ladder "<奖项>:<金额>:<名额>:<概率>,..."'
    if r["missing_n"]:
        return base + " --notes \"补：%s\"" % "、".join(r["missing_labels"][:3])
    return ""


def detail_html(r):
    rows = []
    for key, label in schema.REQUIRED_FIELDS:
        v = r["raw"].get(key)
        if key == "cash_structure":
            v = r["structure_text"] or radar._structure_brief(r)
        if key == "evidence":
            v = r["evidence"]
        if v is None or v == schema.NOT_VERIFIED or (isinstance(v, str) and not v.strip()):
            v = '<span class="miss">未核实</span>'
        rows.append("<tr><th>%s</th><td>%s</td></tr>" % (_esc(label), _esc(v)))
    facts = r["raw"].get("facts") or []
    fact_rows = "".join(
        "<li><b>%s</b>：%s <span class='dim'>（%s 级，%s，%s）</span></li>"
        % (_esc(f.get("field")), _esc(f.get("value")), _esc(f.get("tier")),
           _esc(f.get("source")), _esc(f.get("checked_at")))
        for f in facts[:8])
    corr = r["corrections"]
    corr_html = ""
    if corr:
        corr_html = "<div class='corr'><b>改口记录</b><ul>%s</ul></div>" % "".join(
            "<li>%s <span class='dim'>（%s，%s 级）</span></li>"
            % (_esc(c.get("basis")), _esc(c.get("date")), _esc(c.get("tier"))) for c in corr)
    conflicts = ""
    if r["conflicts"]:
        conflicts = ("<div class='conflict'><b>截止口径冲突（全列，不替你选）</b><ul>%s</ul></div>"
                     % "".join("<li>%s〔%s，%s 级〕</li>"
                               % (_esc(c.get("value")), _esc(c.get("source")), _esc(c.get("tier")))
                               for c in r["conflicts"]))
    gates = ""
    if r["gates"]:
        gates = ("<div class='gates'><b>门槛与化解</b><ul>%s</ul></div>"
                 % "".join("<li>%s（%s，%s）</li>"
                           % (_esc(g["label"]), _esc(g["severity"]),
                              _esc(("%.0fh" % g["cost_hours"]) if g["cost_hours"] else "—"))
                           for g in r["gates"]))
    cmd = next_command(r)
    cmd_html = ("<div class='cmd'><b>下一步命令</b><code>%s</code></div>" % _esc(cmd)) if cmd else ""
    pay_html = ""
    if r["cash_equiv"]:
        pay_html = ("<div class='structure'><b>付款形态（准现金，不进主榜）</b>"
                    "<p>%s</p></div>" % _esc(r["cash_equiv"]))
    meta_html = ("<div class='dim' style='font-size:12px;margin-top:6px'>"
                 "入库 %s ｜ 最近核实 %s ｜ 形态 %s ｜ 档位 %s</div>"
                 % (_esc(r.get("added_at") or "—"), _esc(r.get("last_checked_at") or "—"),
                    _esc(r["kind_label"]), _esc(r["grade"])))
    return ("<div class='detail'>"
            "<div class='dgrid'>"
            "<div><table class='fields'>%s</table></div>"
            "<div><div class='structure'><b>现金结构</b><p>%s</p></div>%s%s%s%s"
            "<div class='facts'><b>事实登记（前 8 条）</b><ul>%s</ul></div>%s%s"
            "</div></div></div>") % (
        "".join(rows), _esc(r["structure_text"] or radar._structure_brief(r)),
        pay_html, gates, conflicts, corr_html, fact_rows or "<li class='dim'>无</li>",
        cmd_html, meta_html)


def render_html(profile, scope, cov, rows, live, dead, objective, today, generated_at):
    kind_stats, gaps = coverage_stats(cov, today)
    buckets = deadline_buckets(live)
    total_cash = sum(schema.cny_value(r["cash_max"], r["currency"]) for r in live)
    total_ev = sum((r["ev"] or 0) for r in live if r["ev"] is not None)
    startable = [r for r in live if r["can_start"]]
    todo = [r for r in live if r["grade"] in ("S", "A", "B")
            and (r["ev"] is None or r["ev_model"] == "legacy")]
    grade_count = {g: sum(1 for r in live if r["grade"] == g) for g in schema.GRADES}
    kind_count = {k: sum(1 for r in live if r["kind"] == k) for k in schema.KINDS}
    recent_n = sum(1 for r in rows if r.get("added_days", 9999) <= 7)
    scanned = sum(v["scanned"] for v in kind_stats.values())
    total_src = sum(v["total"] for v in kind_stats.values())

    scope_line = ("%s｜线上%s｜形态 %s｜窗口 ≤%s 天｜现金口径：%s" % (
        (scope.get("geo") or {}).get("base", "?"),
        "可" if (scope.get("geo") or {}).get("online_ok", True) else "否",
        "/".join(schema.KIND_LABELS.get(k, k) for k in (scope.get("kinds") or schema.KINDS)),
        scope.get("time_window_days", 120),
        (scope.get("cash_policy") or {}).get("main", "纯现金")))

    # KPI
    kpis = [
        ("在窗机会", len(live), "出局 %d 条" % len(dead), "k-blue"),
        ("今天能开始", len(startable), "工时够，未被红线挡", "k-green"),
        ("待补现金结构", len(todo), "S/A/B 档，先算清钱", "k-amber"),
        ("票面现金合计", _money(total_cash), "折人民币（含外币）", "k-purple"),
        ("已算期望合计", _money(total_ev), "未核实的没算进来", "k-teal"),
        ("覆盖已扫", "%d/%d" % (scanned, total_src), "缺口 %d 源" % len(gaps), "k-gray"),
    ]
    kpi_html = "".join(
        "<div class='kpi %s'><div class='kv'>%s</div><div class='kl'>%s</div><div class='ks'>%s</div></div>"
        % (cls, _esc(v), _esc(l), _esc(s)) for l, v, s, cls in kpis)

    # 覆盖矩阵
    cov_rows = ""
    for kind in schema.KINDS:
        st = kind_stats[kind]
        pct = (st["scanned"] / st["total"] * 100) if st["total"] else 0
        cov_rows += ("<div class='covrow'><div class='covname'>%s</div>"
                     "<div class='bar'><span style='width:%.1f%%'></span></div>"
                     "<div class='covnum'>%d/%d</div><div class='covstale'>超期 %d</div></div>"
                     % (_esc(schema.KIND_LABELS[kind]), pct, st["scanned"], st["total"], st["stale"]))
    gap_rows = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
        % (_esc("/".join(schema.KIND_LABELS.get(k, k) for k in g["kinds"])),
           _esc(g["name"]), _esc(schema.ORGANIZER_LABELS.get(g["type"], g["type"])),
           "从未扫" if g["age"] >= 9999 else "%d 天" % g["age"])
        for g in gaps[:15])

    # 主表
    def row_html(r, idx):
        d = r["days"]
        dl = "常设" if r["perennial"] else (dates.human_days(d) if d is not None else "未核实")
        can = "1" if r["can_start"] else "0"
        payload = {
            "kind": r["kind"], "grade": r["grade"], "status": r["decision"],
            "can": r["can_start"], "dead": r["dead"],
            "ev": -1 if r["ev"] is None else r["ev"],
            "cash": schema.cny_value(r["cash_max"], r["currency"]),
            "days": (10 ** 6 if r["perennial"] or d is None else d),
            "hours": r["hours"] or 0, "gate": r["gate_cost"],
            "evidence": r["evidence"], "name": r["name"],
            "added_days": r.get("added_days", 9999),
            "quasi": bool(r["cash_equiv"]),
        }
        data_json = _esc(json.dumps(payload, ensure_ascii=False))
        gcls = GRADE_CLASS.get(r["grade"], "g-n")
        return (
            f"<tr class='row {gcls}' data-json='{data_json}' data-idx='{idx}' data-can='{can}'>"
            f"<td><span class='grade {gcls}'>{_esc(r['grade'])}</span></td>"
            f"<td class='cname'><div class='n'>{_esc(r['name'])}</div>"
            f"<div class='sub'>{_esc(r['kind_label'])} · "
            f"{_esc(schema.ORGANIZER_LABELS.get(r['organizer_type'], r['organizer_type']))} · "
            f"证据 {_esc(r['evidence'])}"
            + (" · 🧾准现金待确认" if r["cash_equiv"] else "")
            + (" · 近7天新增" if r.get("added_days", 9999) <= 7 else "")
            + "</div></td>"
            f"<td class='cdl'>{_esc(dl)}<div class='sub'>"
            f"{_esc(r['deadline'][:10] if r['deadline'] else '—')}</div></td>"
            f"<td class='cnum'>{_esc(radar.reward_str(r))}</td>"
            f"<td class='cnum'>{_esc(radar.ev_str(r))}</td>"
            f"<td class='cnum'>{_esc(radar.per_hour(r))}</td>"
            f"<td class='cnum'>{_esc('%.0fh' % r['gate_cost'] if r['gate_cost'] else '—')}</td>"
            f"<td class='cnum'>{r['missing_n']}/12</td>"
            f"<td><span class='st {status_class(r['decision'])}'>{_esc(r['decision'])}</span></td></tr>"
            f"<tr class='detailrow' id='detail-{idx}'><td colspan='9'>{detail_html(r)}</td></tr>"
        )

    table_rows = "".join(row_html(r, i) for i, r in enumerate(rows))
    startable_html = "".join(
        "<li><b>%s</b><span class='dim'> ｜ %s ｜ %s ｜ %s ｜ %s</span></li>"
        % (_esc(r["name"]), _esc(r["kind_label"]), _esc(r["grade"]),
           _esc(radar.ev_str(r)),
           _esc("常设（无窗口）" if r["perennial"] else
                "需 %gh / 可用 %.1fh / %s"
                % (r["hours"] or 0, r["avail"],
                   dates.human_days(r["days"]) if r["days"] is not None else "截止未核实")))
        for r in startable[:6]) or "<li class='dim'>没有满足条件的项。</li>"

    bucket_html = ""
    for k, items_ in buckets.items():
        bucket_html += "<div class='bucket'><h4>%s <span class='dim'>%d</span></h4>" % (
            _esc(k), len(items_))
        if not items_:
            bucket_html += "<div class='dim'>—</div>"
        for r in items_[:8]:
            bucket_html += ("<div class='bitem'><span class='grade %s'>%s</span> %s"
                            "<span class='dim'> ｜ %s ｜ %s</span></div>"
                            % (GRADE_CLASS.get(r["grade"], "g-n"), _esc(r["grade"]),
                               _esc(r["name"]), _esc(radar.ev_str(r)),
                               _esc(radar.reward_str(r))))
        bucket_html += "</div>"

    scope_json = json.dumps(scope, ensure_ascii=False)
    assumptions = "".join("<li>%s</li>" % _esc(a) for a in (profile.get("assumptions") or []))
    gaps_json = json.dumps(gaps[:200], ensure_ascii=False)
    rows_json = json.dumps([{
        "id": r["id"], "name": r["name"], "kind": r["kind_label"], "grade": r["grade"],
        "cash": r["cash_max"], "currency": r["currency"], "ev": r["ev"],
        "hours": r["hours"], "gate_cost": r["gate_cost"], "evidence": r["evidence"],
        "status": r["decision"], "deadline": r["deadline"][:10] if r["deadline"] else "",
        "url": r["url"], "notes": r["notes"],
    } for r in rows], ensure_ascii=False).replace("</", "<\\/")

    css = """
    :root{--bg:#f6f7fb;--card:#fff;--ink:#18202b;--dim:#6b7686;--line:#e3e7ef;
          --blue:#2f6fed;--green:#1e9e5a;--amber:#b8730b;--purple:#7a4fd6;--teal:#0e8f8f;--red:#c93a2f}
    *{box-sizing:border-box}
    body{margin:0;font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
         background:var(--bg);color:var(--ink)}
    header{padding:22px 26px 14px;background:linear-gradient(135deg,#16233b,#2b3f68);color:#fff}
    header h1{margin:0 0 6px;font-size:21px;letter-spacing:.3px}
    header .meta{opacity:.85;font-size:13px}
    .chips{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px}
    .chip{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25);
          padding:2px 9px;border-radius:999px;font-size:12px}
    .wrap{max-width:1280px;margin:0 auto;padding:18px 22px 40px}
    .kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:18px}
    @media(max-width:1000px){.kpis{grid-template-columns:repeat(3,1fr)}}
    @media(max-width:620px){.kpis{grid-template-columns:repeat(2,1fr)}}
    .kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
    .kpi .kv{font-size:22px;font-weight:700}
    .kpi .kl{font-size:12px;color:var(--dim);margin-top:2px}
    .kpi .ks{font-size:11px;color:var(--dim);opacity:.8}
    .k-blue .kv{color:var(--blue)} .k-green .kv{color:var(--green)}
    .k-amber .kv{color:var(--amber)} .k-purple .kv{color:var(--purple)}
    .k-teal .kv{color:var(--teal)} .k-gray .kv{color:#40485a}
    .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:16px}
    .card h3{margin:0 0 10px;font-size:14px}
    .grid2{display:grid;grid-template-columns:1.15fr .85fr;gap:16px}
    @media(max-width:900px){.grid2{grid-template-columns:1fr}}
    .covrow{display:grid;grid-template-columns:120px 1fr 70px 70px;gap:10px;align-items:center;margin:7px 0}
    .bar{background:#edf0f6;border-radius:999px;height:10px;overflow:hidden}
    .bar span{display:block;height:100%;background:linear-gradient(90deg,#2f6fed,#5f9bff)}
    .covname{font-size:13px} .covnum,.covstale{font-size:12px;color:var(--dim)}
    .tabs{display:flex;gap:6px;flex-wrap:wrap;margin:4px 0 10px}
    .tab{border:1px solid var(--line);background:#fff;border-radius:999px;padding:5px 12px;font-size:13px;cursor:pointer}
    .tab.active{background:#1f2f4e;color:#fff;border-color:#1f2f4e}
    .toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
    .toolbar input,.toolbar select{padding:6px 9px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:13px}
    .toolbar .spacer{flex:1}
    .btn{padding:6px 11px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer;font-size:13px}
    .btn:hover{background:#f2f5fb}
    table.main{width:100%;border-collapse:separate;border-spacing:0;background:#fff;
               border:1px solid var(--line);border-radius:12px;overflow:hidden}
    table.main th{position:sticky;top:0;background:#f3f5fa;text-align:left;font-size:12px;color:var(--dim);
                  padding:9px 10px;border-bottom:1px solid var(--line);cursor:pointer;white-space:nowrap}
    table.main td{padding:10px;border-bottom:1px solid #eef1f6;vertical-align:top}
    tr.row{cursor:pointer} tr.row:hover td{background:#f8faff}
    tr.row.hidden{display:none} tr.detailrow{display:none} tr.detailrow.open{display:table-row}
    tr.detailrow td{background:#fbfcff;padding:0 10px 14px}
    .n{font-weight:600;font-size:14px} .sub{font-size:11px;color:var(--dim);margin-top:2px}
    .grade{display:inline-block;min-width:26px;text-align:center;border-radius:7px;padding:1px 6px;
           font-weight:700;font-size:12px;color:#fff}
    .g-s{background:#c93a2f} .g-a{background:#d97515} .g-b{background:#b3900f}
    .g-c{background:#5b7d2f} .g-n{background:#7b8496}
    .st{font-size:12px;padding:2px 7px;border-radius:999px;white-space:nowrap}
    .s-hot{background:#fde7e4;color:#a52a20} .s-ok{background:#e5f5ea;color:#166b3d}
    .s-meh{background:#eef0f5;color:#4a5468} .s-todo{background:#fff3d6;color:#8a5a00}
    .s-dead{background:#eef0f5;color:#8a8f9c} .s-pending{background:#e8eaff;color:#3b4ea8}
    .miss{color:#c0392b;font-weight:600}
    .detail{padding:10px 4px}
    .dgrid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
    @media(max-width:860px){.dgrid{grid-template-columns:1fr}}
    table.fields{width:100%;border-collapse:collapse;font-size:13px}
    table.fields th{width:34%;text-align:left;color:var(--dim);font-weight:500;padding:4px 6px;
                    border-bottom:1px dashed #e6eaf2;vertical-align:top}
    table.fields td{padding:4px 6px;border-bottom:1px dashed #e6eaf2}
    .dim{color:var(--dim)} .structure p{margin:4px 0 10px}
    .facts ul,.gates ul,.corr ul,.conflict ul{margin:4px 0 10px;padding-left:18px}
    .cmd code{display:block;background:#101827;color:#d9e4ff;padding:9px 11px;border-radius:8px;
              overflow-x:auto;font:12px/1.5 ui-monospace,Consolas,monospace}
    .bucket{display:inline-block;vertical-align:top;width:23%;min-width:210px;margin:0 1% 12px 0;
            background:#fafbfe;border:1px solid var(--line);border-radius:10px;padding:10px}
    .bucket h4{margin:0 0 6px;font-size:13px}
    .bitem{font-size:12px;margin:4px 0}
    footer{color:var(--dim);font-size:12px;text-align:center;padding:10px}
    @media print{header{background:#fff;color:#000}.toolbar,.tabs{display:none}
                 tr.row.hidden{display:table-row}}
    """

    js = """
    const ROWS = __ROWS__;
    const GAPS = __GAPS__;
    const SCOPE = __SCOPE__;
    let tab='all';
    function parse(row){try{return JSON.parse(row.dataset.json)}catch(e){return {}}}
    function apply(){
      const q=(document.getElementById('q').value||'').toLowerCase();
      const kind=document.getElementById('fkind').value;
      const grade=document.getElementById('fgrade').value;
      const ev=document.getElementById('fev').value;
      const sort=document.getElementById('fsort').value;
      const rows=[...document.querySelectorAll('tr.row')];
      rows.forEach(tr=>{
        const d=parse(tr);
        let ok=true;
        if(q && !((d.name||'').toLowerCase().includes(q))) ok=false;
        if(kind && d.kind!==kind) ok=false;
        if(grade && d.grade!==grade) ok=false;
        if(ev==='missing' && !(d.ev<0)) ok=false;
        if(ev==='known' && !(d.ev>=0)) ok=false;
        if(tab==='start' && !d.can) ok=false;
        if(tab==='todo' && !(d.ev<0 && ['S','A','B'].includes(d.grade) && !d.dead)) ok=false;
        if(tab==='week' && !(d.days>=0 && d.days<=7)) ok=false;
        if(tab==='recent' && !(d.added_days<=7)) ok=false;
        if(tab==='dead' && !d.dead) ok=false;
        tr.classList.toggle('hidden',!ok);
        const dr=tr.nextElementSibling; if(dr && dr.classList.contains('detailrow')) dr.classList.remove('open');
      });
      const vis=rows.filter(t=>!t.classList.contains('hidden'));
      const key=sort;
      const val=d=>key==='cash'?d.cash:key==='ev'?d.ev:key==='days'?d.days:key==='gate'?d.gate:
          key==='hours'?d.hours:key==='grade'?({S:0,A:1,B:2,C:3,N:4}[d.grade]||9):0;
      vis.sort((a,b)=>{const A=parse(a),B=parse(b);let x=val(A),y=val(B);
        if(key==='days') return x-y; if(key==='gate'||key==='hours') return x-y;
        return y-x;});
      const parent=document.getElementById('tbody');
      vis.forEach(t=>parent.appendChild(t));
      vis.forEach(t=>{const dr=t.nextElementSibling; if(dr&&dr.classList.contains('detailrow')) parent.appendChild(dr);});
      document.getElementById('count').textContent=vis.length;
    }
    document.getElementById('q').addEventListener('input',apply);
    ['fkind','fgrade','fev','fsort'].forEach(id=>document.getElementById(id).addEventListener('change',apply));
    document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>{
      document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));
      t.classList.add('active'); tab=t.dataset.tab; apply();
    }));
    document.querySelectorAll('tr.row').forEach(tr=>tr.addEventListener('click',()=>{
      const dr=tr.nextElementSibling;
      if(dr&&dr.classList.contains('detailrow')) dr.classList.toggle('open');
    }));
    document.querySelectorAll('table.main th[data-sort]').forEach(th=>th.addEventListener('click',()=>{
      document.getElementById('fsort').value=th.dataset.sort; apply();
    }));
    document.getElementById('csv').addEventListener('click',()=>{
      const head=['名称','形态','档位','票面现金','币种','期望现金','投入h','门槛成本h','证据','状态','截止','链接'];
      const lines=[head.join(',')].concat(ROWS.map(r=>[r.name,r.kind,r.grade,r.cash,r.currency,
        (r.ev===null?'':r.ev),r.hours||'',r.gate_cost,r.evidence,r.status,r.deadline,r.url]
        .map(v=>'"'+String(v==null?'':v).replace(/"/g,'""')+'"').join(',')));
      const blob=new Blob(['\\ufeff'+lines.join('\\n')],{type:'text/csv;charset=utf-8'});
      const a=document.createElement('a'); a.href=URL.createObjectURL(blob);
      a.download='contest-scout-__DATE__.csv'; a.click();
    });
    apply();
    """
    js = (js.replace("__ROWS__", json.dumps([{
        "name": r["name"], "kind": r["kind_label"], "grade": r["grade"],
        "cash": r["cash_max"], "currency": r["currency"], "ev": r["ev"],
        "hours": r["hours"], "gate_cost": r["gate_cost"], "evidence": r["evidence"],
        "status": r["decision"], "deadline": r["deadline"][:10], "url": r["url"],
    } for r in rows], ensure_ascii=False))
          .replace("__GAPS__", gaps_json)
          .replace("__SCOPE__", scope_json)
          .replace("__DATE__", today))

    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>赛事雷达工作台 · %s</title><style>%s</style></head><body>
<header>
  <h1>赛事雷达工作台 · %s</h1>
  <div class="meta">范围：%s ｜ 生成：%s ｜ 偏好：%s ｜ 候选 %d ｜ 在窗 %d ｜ 出局 %d</div>
  <div class="chips">
    <span class="chip">比赛 %d</span><span class="chip">悬赏 %d</span>
    <span class="chip">揭榜 %d</span><span class="chip">创作 %d</span>
    <span class="chip">S %d</span><span class="chip">A %d</span><span class="chip">B %d</span>
    <span class="chip">C %d</span><span class="chip">N %d</span>
    <span class="chip">近 7 天新增 %d</span>
  </div>
</header>
<div class="wrap">
  <div class="kpis">%s</div>
  <div class="grid2">
    <div class="card"><h3>覆盖矩阵（按形态）</h3>%s
      <div class="dim" style="margin-top:8px;font-size:12px">扫完用 <code>coverage.py --touch id --found N</code> 记账；整类未扫会在日报里警告。</div>
    </div>
    <div class="card"><h3>今天能开始（可用工时 ≥ 需求×0.6）</h3><ul style="margin:0;padding-left:18px">%s</ul></div>
  </div>
  <div class="card"><h3>截止分布（在窗 %d 项）</h3>%s</div>
  <div class="tabs">
    <button class="tab active" data-tab="all">全部</button>
    <button class="tab" data-tab="start">今天能开始</button>
    <button class="tab" data-tab="todo">待补结构</button>
    <button class="tab" data-tab="week">本周截止</button>
    <button class="tab" data-tab="recent">近 7 天新增</button>
    <button class="tab" data-tab="dead">出局/待核实</button>
  </div>
  <div class="card">
    <div class="toolbar">
      <input id="q" placeholder="搜索赛事名（如 华为 / 黑客松 / 现金）">
      <select id="fkind"><option value="">全部形态</option>%s</select>
      <select id="fgrade"><option value="">全部档位</option>%s</select>
      <select id="fev"><option value="">全部 EV</option><option value="known">EV 已核实</option><option value="missing">EV 未核实</option></select>
      <select id="fsort">
        <option value="grade">排序：档位</option><option value="ev">期望现金（高→低）</option>
        <option value="cash">票面现金（高→低）</option><option value="days">剩余天数（少→多）</option>
        <option value="gate">门槛成本（低→高）</option><option value="hours">投入工时（少→多）</option>
      </select>
      <span class="spacer"></span>
      <span class="dim">显示 <b id="count">0</b> 条</span>
      <button class="btn" id="csv">导出 CSV</button>
    </div>
    <table class="main"><thead><tr>
      <th>档位</th><th>机会</th><th data-sort="days">截止/剩余</th>
      <th data-sort="cash">票面现金</th><th data-sort="ev">期望现金</th>
      <th>EV/h</th><th data-sort="gate">门槛成本</th><th>缺项</th><th>状态</th>
    </tr></thead><tbody id="tbody">%s</tbody></table>
    <div class="dim" style="margin-top:8px;font-size:12px">点任意一行展开：12 项字段、现金结构、门槛化解、事实/改口、下一步命令。</div>
  </div>
  <details class="card"><summary><b>覆盖缺口（%d 源超期/未扫，可能漏赛）</b></summary>
    <table class="fields" style="margin-top:8px"><tr><th>形态</th><th>源</th><th>类型</th><th>距上次</th></tr>%s</table>
    <p class="dim">扫描计划：<code>python scripts/coverage.py data/coverage.json --plan incremental --deals data/contests.json</code></p>
  </details>
  <details class="card"><summary><b>范围卡与假设</b></summary>
    <p style="margin:8px 0"><b>范围：</b>%s</p>
    <ul style="margin:4px 0 0;padding-left:18px">%s</ul>
  </details>
</div>
<footer>contest-scout v5 · 单文件工作台 · 数据更新于 %s · 同一数据源：data/contests.json</footer>
<script>%s</script></body></html>""" % (
        _esc(today), css, _esc(today), _esc(scope_line), _esc(generated_at), _esc(objective),
        len(rows), len(live), len(dead),
        kind_count["race"], kind_count["bounty"], kind_count["grant"], kind_count["creator"],
        grade_count["S"], grade_count["A"], grade_count["B"], grade_count["C"], grade_count["N"],
        recent_n,
        kpi_html, cov_rows, startable_html,
        len(live), bucket_html,
        "".join("<option value='%s'>%s</option>" % (_esc(k), _esc(schema.KIND_LABELS[k]))
                for k in schema.KINDS),
        "".join("<option value='%s'>%s</option>" % (_esc(g), _esc(g)) for g in schema.GRADES),
        table_rows, len(gaps), gap_rows, _esc(scope_line), assumptions,
        _esc(generated_at), js)


def main():
    p = argparse.ArgumentParser(description="contest-scout v5 HTML 工作台")
    p.add_argument("file", nargs="?", default="data/contests.json")
    p.add_argument("--today")
    p.add_argument("--out", default="outputs/index.html")
    args = p.parse_args()
    today_dt = dates.parse_dt(args.today) if args.today else datetime.now(dates.CST)
    profile, scope, cov, rows, live, dead, objective = collect(args.file, today_dt)
    text = render_html(profile, scope, cov, rows, live, dead, objective,
                       today_dt.strftime("%Y-%m-%d"),
                       datetime.now(dates.CST).strftime("%Y-%m-%d %H:%M"))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    print("written: %s（%d KB）" % (args.out, len(text.encode()) // 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
