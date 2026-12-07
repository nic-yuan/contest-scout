#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成今日筛选工作台 + 全量总表（基于 brief.py 结果）。"""

import csv
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATE = sys.argv[1] if len(sys.argv) > 1 else "2026-12-03"

# brief 不支持的精确时刻/硬闸门（人工 override，报告中会写明）
OVERRIDE = {
    14: "12-01 已截止",
    58: "12-01 12:00 已过",
    94: "12-03 00:00 已过",
    180: "学生限定+设备",
    187: "全英文/海外",
    192: "仅限印度/英文",
    194: "韩语/海外",
}


def load_brief():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "brief.py"),
                        os.path.join(ROOT, "data", "contests.json"), "--today", DATE,
                        "--json", "--checked-at", DATE + " 10:35 GMT+8"],
                       capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout)


def main():
    b = load_brief()
    rows = b["rows"]
    led = {x.get("id"): x for x in json.load(io.open(os.path.join(ROOT, "data", "contests.json"), encoding="utf-8"))["items"]}
    cash = []
    for x in rows:
        if x["id"] in OVERRIDE:
            continue
        if x["vetoed"] or not (x.get("prize_cash") or 0) > 0:
            continue
        if x.get("days") is None or not (0 <= x["days"] <= 7):
            continue
        cash.append(x)
    cash.sort(key=lambda x: (x["days"], -(x.get("expected_cash") or 0)))
    outdir = os.path.join(ROOT, "outputs", "today-" + DATE)
    os.makedirs(outdir, exist_ok=True)
    # CSV 总表
    with io.open(os.path.join(outdir, "master.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "organizer", "status", "decision", "cash", "currency", "deadline",
                    "days", "hours", "expected_cash", "evidence", "url", "veto_reason"])
        for x in rows:
            it = led.get(x["id"], {})
            w.writerow([x["id"], x["name"], it.get("organizer"), x["status"], x["decision"],
                        x.get("prize_cash"), it.get("currency"), x.get("deadline"), x.get("days"),
                        x.get("hours"), x.get("expected_cash"), it.get("evidence"), x.get("url"),
                        OVERRIDE.get(x["id"], x.get("veto_reason"))])
    # HTML 数据
    payload = []
    for x in rows:
        it = led.get(x["id"], {})
        payload.append({
            "id": x["id"], "name": x["name"], "org": it.get("organizer"),
            "status": x["status"], "decision": x["decision"], "cash": x.get("prize_cash"),
            "cur": it.get("currency"), "deadline": x.get("deadline"), "days": x.get("days"),
            "hours": x.get("hours"), "ev": x.get("expected_cash"), "evidence": it.get("evidence"),
            "url": x.get("url"), "veto": OVERRIDE.get(x["id"], x.get("veto_reason")),
        })
    work = []
    for x in cash[:6]:
        it = led.get(x["id"], {})
        work.append({"id": x["id"], "name": x["name"], "cash": x.get("prize_cash"), "cur": it.get("currency"),
                     "deadline": x.get("deadline"), "days": x.get("days"), "hours": x.get("hours"),
                     "ev": x.get("expected_cash"), "certainty": x.get("certainty"),
                     "url": x.get("url")})
    excluded = []
    for x in rows:
        if x["id"] in OVERRIDE:
            excluded.append({"name": x["name"], "reason": OVERRIDE[x["id"]], "status": x["status"]})
    excluded += [
        {"name": "华为×小红书 Skill 创新赛", "reason": "报名 11-15/16、11-21 结束", "status": "expired"},
        {"name": "2026 TEC-AGI", "reason": "报名 11-10 截止，仅剩路演/决赛", "status": "expired"},
        {"name": "昇腾 CANN 训练营算子任务", "reason": "12-16；奖金结构未核实（D）", "status": "pending"},
        {"name": "B站 AI 创造公开赛 S2", "reason": "待核实（D）+ 投票排名红线", "status": "pending"},
    ]
    html = TEMPLATE.replace("__DATA__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")) \
                   .replace("__WORK__", json.dumps(work, ensure_ascii=False).replace("</", "<\\/")) \
                   .replace("__EXCLUDED__", json.dumps(excluded, ensure_ascii=False).replace("</", "<\\/")) \
                   .replace("__DATE__", DATE)
    io.open(os.path.join(outdir, "index.html"), "w", encoding="utf-8", newline="\n").write(html)
    # 简报副本
    if os.path.exists(os.path.join(ROOT, "outputs", "daily-skill-contest", DATE + ".md")):
        io.open(os.path.join(outdir, "brief.md"), "w", encoding="utf-8", newline="\n").write(
            io.open(os.path.join(ROOT, "outputs", "daily-skill-contest", DATE + ".md"), encoding="utf-8").read())
    print("written", outdir)
    print("rows", len(payload), "work", len(work), "excluded", len(excluded))
    return 0


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>赛事雷达 · 今日工作台 · __DATE__</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1f2329;--muted:#6b7280;--line:#e5e7eb;--blue:#2563eb;--green:#16a34a;--orange:#d97706;--red:#dc2626}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif}
header{background:#fff;border-bottom:1px solid var(--line);padding:14px 22px;position:sticky;top:0;z-index:10}
h1{font-size:18px;margin:0}.sub{color:var(--muted);font-size:12px;margin-top:3px}
.wrap{max-width:1400px;margin:0 auto;padding:16px 22px 60px}
.tabs{display:flex;gap:8px;margin:14px 0}button{font:inherit;padding:7px 14px;border:1px solid var(--line);background:#fff;border-radius:8px;cursor:pointer}
button.on{background:var(--blue);color:#fff;border-color:var(--blue)}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px}.card b{display:block;font-size:22px}
.muted{color:var(--muted);font-size:12px}table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}th{background:#fafafa;font-size:12px;color:var(--muted);position:sticky;top:0}
tr:hover td{background:#f8faff}.name{font-weight:600}.tag{display:inline-block;font-size:11px;padding:1px 6px;border-radius:999px;border:1px solid}
.g{color:var(--green);border-color:#bbf7d0;background:#f0fdf4}.o{color:var(--orange);border-color:#fde68a;background:#fffbeb}.r{color:var(--red);border-color:#fecaca;background:#fef2f2}
input,select{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:#fff}
.filters{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px;align-items:center}
a{color:var(--blue);text-decoration:none}.badge{background:#f2f3f5;border-radius:4px;padding:0 5px;font-size:11px}
@media(max-width:760px){.cards{grid-template-columns:1fr 1fr}.hide-sm{display:none}}
</style></head><body>
<header><h1>赛事雷达 · 今日工作台 · __DATE__</h1><div class="sub">画像：9h/周 · 今日 2h · 现金优先/确定性优先 ｜ 数据截至 2026-11-30 ｜ 检索 2026-12-03 10:35</div></header>
<div class="wrap">
<div class="tabs"><button id="tabWork" class="on">今日工作台</button><button id="tabAll">全量总表（250）</button><a href="master.csv" download style="margin-left:auto;padding:8px 14px;border:1px solid var(--line);border-radius:8px;background:#fff">下载总表 CSV</a></div>
<section id="work">
<div class="cards"><div class="card"><span class="muted">今日结论</span><b>绿联</b><span class="muted">12-07 · ¥34k · 12h</span></div><div class="card"><span class="muted">在窗现金</span><b id="wcash">—</b><span class="muted">≤7 天</span></div><div class="card"><span class="muted">今日动作</span><b>3</b><span class="muted">按顺序</span></div><div class="card"><span class="muted">D 级待核</span><b>2</b><span class="muted">不进决策表</span></div></div>
<h2>今日动作</h2>
<ol id="actions"></ol>
<h2>存量临期项（纯现金，≤7 天）</h2><table><thead><tr><th>截止</th><th>赛事</th><th>现金</th><th>EV</th><th>确定性</th><th>工时</th><th>入口</th></tr></thead><tbody id="workbody"></tbody></table>
<h2>已出局 / 待核实</h2><table><thead><tr><th>赛事</th><th>原因</th><th>状态</th></tr></thead><tbody id="exbody"></tbody></table>
</section>
<section id="all" style="display:none">
<div class="filters"><input id="q" placeholder="搜索名称/主办…" style="min-width:260px"><select id="fstatus"><option value="">全部状态</option><option>verified</option><option>pending</option><option>excluded</option><option>watching</option><option>discovered</option></select><label><input type="checkbox" id="fcash"> 只看现金</label><label><input type="checkbox" id="fveto"> 只看未出局</label><span class="muted" id="count"></span></div>
<table><thead><tr><th>ID</th><th>赛事</th><th>状态</th><th>决策</th><th>现金</th><th>截止</th><th>剩余</th><th>工时</th><th>EV</th><th class="hide-sm">证据</th><th>入口</th></tr></thead><tbody id="allbody"></tbody></table>
</section>
</div>
<script>
const DATA=__DATA__, WORK=__WORK__, EX=__EXCLUDED__;
const $=id=>document.getElementById(id);
const money=x=>x.cash==null?"—":(x.cur==="CNY"?"¥":x.cur==="USD"?"$":x.cur==="EUR"?"€":x.cur==="INR"?"₹":x.cur==="KRW"?"₩":x.cur+" ")+Number(x.cash).toLocaleString();
const url=x=>x.url?`<a href="${esc(x.url)}" target="_blank">打开</a>`:"—";
function esc(s){return String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function initWork(){
  $("wcash").textContent=WORK.length;
  $("workbody").innerHTML=WORK.map(x=>`<tr><td>${esc(String(x.deadline).slice(0,16))}</td><td class="name">${esc(x.name)}</td><td>${money(x)}</td><td>${x.ev??"0"}</td><td>${x.certainty??"—"}</td><td>${x.hours??"—"}h</td><td>${url(x)}</td></tr>`).join("");
  $("exbody").innerHTML=EX.map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.reason)}</td><td>${esc(x.status)}</td></tr>`).join("");
  const acts=[
    "绿联 AI NAS（12-07，¥34,000，12h，EV ¥4,500）：本周写 UGOS 标准 SKILL.md + 真机 Demo。",
    "知乎 S3（12-04，30h）：只剩 1 天且超 9h/周，这段时间做不完；不排。",
    "黔创杯（12-10，12h）：本周上限 9h，若要做只能砍到最小提交；不占绿联时间。"
  ];
  $("actions").innerHTML=acts.map(a=>`<li>${esc(a)}</li>`).join("");
}
function filtered(){
  const q=$("q").value.trim().toLowerCase(), st=$("fstatus").value, cash=$("fcash").checked, noVeto=$("fveto").checked;
  return DATA.filter(x=>{
    if(st && x.status!==st) return false;
    if(cash && !(Number(x.cash)>0)) return false;
    if(noVeto && x.veto) return false;
    if(q && !(x.name+" "+x.org).toLowerCase().includes(q)) return false;
    return true;
  });
}
function renderAll(){
  const rows=filtered(); $("count").textContent=`${rows.length} / ${DATA.length}`;
  $("allbody").innerHTML=rows.map(x=>`<tr><td>${x.id}</td><td class="name">${esc(x.name)}<div class="muted">${esc(x.org||"")}</div></td><td>${esc(x.status)}</td><td>${esc(x.decision)}</td><td>${money(x)}</td><td>${esc(String(x.deadline||"").slice(0,16))}</td><td>${x.days==null?"—":x.days+"天"}</td><td>${x.hours??"—"}</td><td>${x.ev??"—"}</td><td class="hide-sm">${esc(x.evidence||"")}</td><td>${url(x)}</td></tr>`).join("");
}
$("tabWork").onclick=()=>{$("work").style.display="block";$("all").style.display="none";$("tabWork").classList.add("on");$("tabAll").classList.remove("on");};
$("tabAll").onclick=()=>{$("work").style.display="none";$("all").style.display="block";$("tabAll").classList.add("on");$("tabWork").classList.remove("on");renderAll();};
$("q").oninput=renderAll; $("fstatus").onchange=renderAll; $("fcash").onchange=renderAll; $("fveto").onchange=renderAll;
initWork(); renderAll();
</script></body></html>
"""

if __name__ == "__main__":
    sys.exit(main())
