#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6.2 工作台：生成自包含静态 HTML（全部赛事 + 4 画像匹配）。"""

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import schema  # noqa: E402
import s5_match  # noqa: E402

LEDGER = os.path.join(ROOT, "data", "contests.json")
OUT = os.path.join(ROOT, "outputs", "index.html")
JSON_OUT = os.path.join(ROOT, "outputs", "contests.json")
CSV_OUT = os.path.join(ROOT, "outputs", "contests.csv")

PROFILES = [
    ("mine", "我的画像", "assets/profiles/personal/mine.json"),
    ("university-student-cn", "大学生创业者", "assets/profiles/examples/university-student-cn.json"),
    ("enterprise-only-cn", "企业（只做企业赛）", "assets/profiles/examples/enterprise-only-cn.json"),
    ("opc-cn-cash", "典型 OPC", "assets/profiles/examples/opc-cn-cash.json"),
]


def cny(it):
    c = it.get("cash_max")
    if c is None:
        return None
    try:
        return round(schema.cny_value(c, it.get("currency") or "CNY"), 0)
    except Exception:
        return None


def main():
    led = json.load(io.open(LEDGER, encoding="utf-8"))
    items = led["items"]
    data_date = led.get("date") or "2026-11-30"
    ranked = {}
    for pid, _, path in PROFILES:
        pp = os.path.join(ROOT, path)
        if not os.path.exists(pp):
            pp = os.path.join(ROOT, "assets/profiles/examples/opc-cn-cash.json")
        p = json.load(io.open(pp, encoding="utf-8"))
        ranked[pid] = {r["id"]: r for r in s5_match.rank(items, p)}
    payload = []
    for it in items:
        rec = {
            "id": it.get("id"), "name": it.get("name"), "organizer": it.get("organizer"),
            "kind": it.get("kind"), "grade": it.get("grade"), "evidence": it.get("evidence"),
            "status": it.get("status"), "cash": it.get("cash_max"), "currency": it.get("currency"),
            "cash_cny": cny(it), "hours": it.get("hours"),
            "deadline_reg": it.get("deadline_registration"),
            "deadline_sub": it.get("deadline_submission"),
            "deadline": it.get("deadline_registration") or it.get("deadline_submission") or "",
            "perennial": bool(it.get("perennial")),
            "url": it.get("url"), "url_status": it.get("url_status"),
            "eligibility": it.get("eligibility"), "notes": it.get("notes"),
            "cash_structure_text": it.get("cash_structure_text"),
            "missing": schema.missing_fields(it),
            "scores": it.get("scores") or {},
            "ev": it.get("ev"), "ev_model": it.get("ev_model"),
            "fit": {}, "tier": {}, "reason": {},
        }
        for pid, _, _ in PROFILES:
            r = ranked[pid].get(it.get("id"))
            if r:
                rec["fit"][pid] = r["fit"]
                rec["tier"][pid] = r["tier"]
                rec["reason"][pid] = r["reason"]
        payload.append(rec)
    data = {"date": data_date, "total": len(payload),
            "profiles": [{"id": p, "label": l} for p, l, _ in PROFILES],
            "items": payload}
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    io.open(JSON_OUT, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, indent=1))
    # CSV（全部）
    import csv
    with io.open(CSV_OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "organizer", "kind", "grade", "evidence", "cash", "currency",
                    "cash_cny", "deadline_reg", "deadline_sub", "hours", "url", "fit_mine", "tier_mine"])
        for x in payload:
            w.writerow([x["id"], x["name"], x["organizer"], x["kind"], x["grade"], x["evidence"],
                        x["cash"], x["currency"], x["cash_cny"], x["deadline_reg"],
                        x["deadline_sub"], x["hours"], x["url"],
                        (x["fit"].get("mine") or ""), (x["tier"].get("mine") or "")])
    html = TEMPLATE.replace("__DATA__", js)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(html)
    print("written", OUT, "items", len(payload), "bytes", len(html))
    return 0


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>赛事工作台 · 2026-11-30</title>
<style>
:root{--bg:#f5f6f8;--card:#fff;--ink:#1f2329;--muted:#646a73;--line:#e5e6eb;--blue:#2563eb;--green:#16a34a;--orange:#d97706;--red:#dc2626}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif}
header{background:#fff;border-bottom:1px solid var(--line);padding:14px 22px;position:sticky;top:0;z-index:20}
h1{font-size:18px;margin:0 0 4px} .sub{color:var(--muted);font-size:12px}
.wrap{max-width:1500px;margin:0 auto;padding:16px 22px 60px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;margin-bottom:12px}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
label{font-size:12px;color:var(--muted)}
select,input{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:#fff;color:var(--ink)}
input[type=search]{min-width:240px}
button{font:inherit;padding:7px 12px;border:1px solid var(--line);background:#fff;border-radius:7px;cursor:pointer}
button.primary{background:var(--blue);border-color:var(--blue);color:#fff}
button:hover{border-color:#b8bcc4}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#fafafa;font-size:12px;color:var(--muted);cursor:pointer;white-space:nowrap;position:sticky;top:0}
tr:hover td{background:#f8faff}
td.name{font-weight:600;max-width:360px} .muted{color:var(--muted);font-size:12px}
.badge{display:inline-block;padding:1px 7px;border-radius:999px;font-size:11px;border:1px solid}
.t-重点攻{color:var(--green);border-color:#bbf7d0;background:#f0fdf4}
.t-可看{color:var(--orange);border-color:#fde68a;background:#fffbeb}
.t-别碰{color:var(--red);border-color:#fecaca;background:#fef2f2}
.t-全部{color:var(--muted);border-color:var(--line);background:#fafafa}
.tag{display:inline-block;padding:0 5px;border-radius:4px;background:#f2f3f5;color:#4e5969;font-size:11px;margin-left:4px}
a{color:var(--blue);text-decoration:none} a:hover{text-decoration:underline}
.stats{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;color:var(--muted)}
.stats b{color:var(--ink);font-size:16px}
#compare{position:fixed;right:16px;bottom:16px;width:420px;max-width:92vw;background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 30px rgba(0,0,0,.12);padding:12px;display:none;z-index:30}
#compare h3{margin:0 0 8px;font-size:14px}
#compare .item{border-top:1px solid var(--line);padding:7px 0;font-size:12px}
#detail{position:fixed;inset:0;background:rgba(0,0,0,.35);display:none;z-index:40;align-items:center;justify-content:center}
#detail .box{background:#fff;max-width:760px;width:92vw;max-height:86vh;overflow:auto;border-radius:12px;padding:18px}
#detail h2{font-size:17px;margin:0 0 8px}
.kv{display:grid;grid-template-columns:110px 1fr;gap:6px 10px;font-size:13px;margin:10px 0}
.k{color:var(--muted)} .empty{padding:30px;text-align:center;color:var(--muted)}
@media(max-width:700px){td.name{max-width:180px}.hide-sm{display:none}}
</style>
</head>
<body>
<header>
  <h1>赛事工作台 · <span id="date"></span></h1>
  <div class="sub">全部清洗合并后的赛事库；可切画像、筛选、排序、对比、导出。数据快照：2026-11-30。</div>
</header>
<div class="wrap">
  <div class="panel">
    <div class="row" style="margin-bottom:10px">
      <label>画像</label>
      <select id="profile">
        <option value="all">全部赛事（自己筛）</option>
        <option value="mine" selected>我的画像</option>
        <option value="university-student-cn">大学生创业者</option>
        <option value="enterprise-only-cn">企业（只做企业赛）</option>
        <option value="opc-cn-cash">典型 OPC</option>
      </select>
      <label>视图</label>
      <select id="view">
        <option value="recommend">推荐视图（隐藏别碰）</option>
        <option value="all">全部赛事</option>
      </select>
      <input type="search" id="q" placeholder="搜索名称/主办/说明…">
      <label>档位</label>
      <select id="tier"><option value="">全部</option><option>重点攻</option><option>可看</option><option>别碰</option></select>
      <label>证据</label>
      <select id="ev"><option value="">全部</option><option>A</option><option>B</option><option>C</option></select>
      <label>形态</label>
      <select id="kind"><option value="">全部</option><option>race</option><option>grant</option><option>creator</option><option>bounty</option></select>
    </div>
    <div class="row">
      <label>最低现金（元）</label><input id="mincash" type="number" style="width:110px" placeholder="0">
      <label>最多年限工时</label><input id="maxhours" type="number" style="width:100px" placeholder="不限">
      <label>截止</label>
      <select id="deadline"><option value="">全部</option><option value="7">7 天内</option><option value="30">30 天内</option><option value="perennial">常设/滚动</option><option value="unknown">未核实</option></select>
      <button class="primary" id="reset">重置</button>
      <button id="csv">导出当前筛选 CSV</button>
      <span class="muted" id="count"></span>
    </div>
  </div>
  <div class="panel stats" id="stats"></div>
  <table>
    <thead><tr>
      <th style="width:28px"></th><th data-sort="name">赛事</th><th data-sort="tier">档位</th><th data-sort="fit">fit</th>
      <th data-sort="cash_cny">现金</th><th data-sort="deadline">截止</th><th data-sort="hours">工时</th>
      <th>证据</th><th class="hide-sm">形态</th><th>入口</th>
    </tr></thead>
    <tbody id="tbody"></tbody>
  </table>
  <div id="empty" class="empty" style="display:none">没有符合条件的赛事</div>
</div>
<div id="compare"><h3>对比（<span id="cnum">0</span>/3）</h3><div id="cbody"></div><div style="margin-top:8px"><button id="cclear">清空</button></div></div>
<div id="detail"><div class="box"><h2 id="dtitle"></h2><div id="dbody"></div><div style="margin-top:14px;text-align:right"><button id="dclose">关闭</button></div></div></div>
<script>
const DATA = __DATA__;
const $ = id => document.getElementById(id);
let sortKey = "fit", sortDir = -1, compare = [];
const state = {};

function tierOf(x, p){ return p === "all" ? "全部" : (x.tier[p] || "别碰"); }
function fitOf(x, p){ return p === "all" ? null : (x.fit[p] == null ? null : x.fit[p]); }
function money(x){ if(x.cash == null) return "待核"; return Number(x.cash).toLocaleString() + " " + (x.currency||"CNY"); }
function dstr(x){ if(x.perennial) return "常设"; if(x.deadline) return String(x.deadline).slice(0,10); return "未核实"; }
function daysLeft(x){ if(!x.deadline || x.perennial) return null; const d=new Date(String(x.deadline).slice(0,10)+"T00:00:00"); const t=new Date(DATA.date+"T00:00:00"); return Math.round((d-t)/86400000); }

function filtered(){
  const p = $("profile").value, view = $("view").value, q = $("q").value.trim().toLowerCase();
  const tier = $("tier").value, ev = $("ev").value, kind = $("kind").value;
  const mincash = Number($("mincash").value || 0), maxh = Number($("maxhours").value || 0);
  const dl = $("deadline").value;
  let rows = DATA.items.filter(x => {
    if (view === "recommend" && tierOf(x,p) === "别碰") return false;
    if (tier && tierOf(x,p) !== tier) return false;
    if (ev && x.evidence !== ev) return false;
    if (kind && x.kind !== kind) return false;
    if (mincash && (x.cash_cny || 0) < mincash) return false;
    if (maxh && (x.hours || 0) > maxh) return false;
    if (dl === "perennial" && !x.perennial) return false;
    if (dl === "unknown" && (x.deadline || x.perennial)) return false;
    if (dl === "7" || dl === "30") { const n = daysLeft(x); if (n == null || n < 0 || n > Number(dl)) return false; }
    if (q && !(String(x.name)+String(x.organizer||"")+String(x.notes||"")+String(x.eligibility||"")).toLowerCase().includes(q)) return false;
    return true;
  });
  const k = sortKey, dir = sortDir;
  rows.sort((a,b) => {
    let va = k === "tier" ? tierOf(a,p) : (k === "fit" ? (fitOf(a,p) == null ? -1 : fitOf(a,p)) : (a[k] == null ? -1 : a[k]));
    let vb = k === "tier" ? tierOf(b,p) : (k === "fit" ? (fitOf(b,p) == null ? -1 : fitOf(b,p)) : (b[k] == null ? -1 : b[k]));
    if (k === "tier") { const ord={"重点攻":0,"可看":1,"别碰":2,"全部":3}; va=ord[va]; vb=ord[vb]; }
    if (typeof va === "string") return va.localeCompare(vb) * dir;
    return (va - vb) * dir;
  });
  return rows;
}

function render(){
  const p = $("profile").value, rows = filtered();
  $("tbody").innerHTML = rows.map(x => {
    const t = tierOf(x,p), fit = fitOf(x,p), checked = compare.includes(x.id);
    return `<tr data-id="${x.id}">
      <td><input type="checkbox" ${checked?"checked":""} onclick="event.stopPropagation();toggleCompare(${x.id})"></td>
      <td class="name">${esc(x.name)}<div class="muted">${esc(x.organizer||"")}</div></td>
      <td><span class="badge t-${t}">${t}</span></td>
      <td>${fit==null?"—":fit.toFixed(3)}</td>
      <td>${money(x)}</td>
      <td>${dstr(x)}</td>
      <td>${x.hours??"—"}</td>
      <td>${x.evidence||""}</td>
      <td class="hide-sm">${x.kind||""}</td>
      <td>${x.url?`<a href="${escAttr(x.url)}" target="_blank" onclick="event.stopPropagation()">打开</a>`:"—"}</td>
    </tr>`;
  }).join("");
  $("empty").style.display = rows.length ? "none" : "block";
  $("count").textContent = `当前 ${rows.length} 条 / 全部 ${DATA.total} 条`;
  const rec = rows.filter(x=>tierOf(x,p)==="重点攻").length, watch=rows.filter(x=>tierOf(x,p)==="可看").length, avoid=rows.filter(x=>tierOf(x,p)==="别碰").length;
  $("stats").innerHTML = `<span><b>${DATA.total}</b> 全库</span><span><b>${rows.length}</b> 当前</span><span><b>${rec}</b> 重点攻</span><span><b>${watch}</b> 可看</span><span><b>${avoid}</b> 别碰</span>`;
}

function detail(id){
  const x = DATA.items.find(y=>y.id===id); if(!x) return;
  const p=$("profile").value, fit=fitOf(x,p), t=tierOf(x,p);
  const miss = (x.missing||[]).join("、") || "无";
  $("dtitle").textContent = x.name;
  $("dbody").innerHTML = `<div class="kv">
    <div class="k">主办</div><div>${esc(x.organizer||"未核实")}</div>
    <div class="k">档位 / fit</div><div><span class="badge t-${t}">${t}</span> ${fit==null?"—":fit.toFixed(3)} ｜ ${esc((x.reason&&x.reason[p])||"")}</div>
    <div class="k">现金</div><div>${money(x)} ｜ ${esc(x.cash_structure_text||"结构未核实")}</div>
    <div class="k">截止 / 工时</div><div>${dstr(x)} ｜ ${x.hours??"未核实"}h</div>
    <div class="k">证据 / 状态</div><div>${x.evidence||""} ｜ ${x.status||""}</div>
    <div class="k">资格</div><div>${esc(x.eligibility||"未核实")}</div>
    <div class="k">缺数据</div><div>${esc(miss)}</div>
    <div class="k">说明</div><div>${esc(x.notes||"")}</div>
    <div class="k">入口</div><div>${x.url?`<a href="${escAttr(x.url)}" target="_blank">${escAttr(x.url)}</a>`:"—"}</div>
  </div>`;
  $("detail").style.display="flex";
}
function toggleCompare(id){
  if(compare.includes(id)) compare=compare.filter(x=>x!==id);
  else { if(compare.length>=3) return alert("最多对比 3 条"); compare.push(id); }
  render(); renderCompare();
}
function renderCompare(){
  $("cnum").textContent=compare.length;
  if(!compare.length){ $("compare").style.display="none"; return; }
  $("compare").style.display="block";
  const p=$("profile").value;
  $("cbody").innerHTML=compare.map(id=>{const x=DATA.items.find(y=>y.id===id);const t=tierOf(x,p);return `<div class="item"><b>${esc(x.name)}</b><br>${t} ｜ fit ${(fitOf(x,p)??0).toFixed(3)} ｜ ${money(x)} ｜ ${dstr(x)} ｜ ${x.hours??"?"}h ｜ ${x.evidence||""}</div>`}).join("");
}
function esc(s){return String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function escAttr(s){return esc(s);}
function csv(){
  const p=$("profile").value, rows=filtered();
  const head=["id","name","organizer","kind","grade","evidence","tier","fit","cash","currency","cash_cny","deadline","hours","url","eligibility","notes"];
  const lines=[head.join(",")].concat(rows.map(x=>[x.id,x.name,x.organizer,x.kind,x.grade,x.evidence,tierOf(x,p),fitOf(x,p)??"",x.cash,x.currency,x.cash_cny,dstr(x),x.hours,x.url,x.eligibility,x.notes].map(v=>`"${String(v??"").replace(/"/g,'""')}"`).join(",")));
  const blob=new Blob(["\ufeff"+lines.join("\n")],{type:"text/csv;charset=utf-8"});
  const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="contests-filtered.csv";a.click();
}
$("date").textContent=DATA.date;
$("profile").onchange=()=>{render();renderCompare();};
$("view").onchange=render; $("q").oninput=render; $("tier").onchange=render; $("ev").onchange=render; $("kind").onchange=render; $("deadline").onchange=render;
$("mincash").oninput=render; $("maxhours").oninput=render;
$("reset").onclick=()=>{$("q").value="";$("tier").value="";$("ev").value="";$("kind").value="";$("mincash").value="";$("maxhours").value="";$("deadline").value="";$("view").value="recommend";render();};
$("csv").onclick=csv; $("cclear").onclick=()=>{compare=[];render();renderCompare();};
$("dclose").onclick=()=>{$("detail").style.display="none";};
$("detail").onclick=e=>{if(e.target.id==="detail")$("detail").style.display="none";};
document.querySelectorAll("th[data-sort]").forEach(th=>th.onclick=()=>{const k=th.dataset.sort;if(sortKey===k)sortDir=-sortDir;else{sortKey=k;sortDir=k==="fit"?-1:1;}render();});
$("tbody").onclick=e=>{const tr=e.target.closest("tr");if(tr)detail(Number(tr.dataset.id));};
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.exit(main())
