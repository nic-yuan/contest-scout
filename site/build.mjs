#!/usr/bin/env node
/**
 * 赛事雷达静态站构建脚本（仅维护用，页面运行不需要）
 *
 * 读取：../outputs/contests.json、../data/sources.json
 * 输出：./index.html（自包含，数据内联）
 *
 * 用法（任选其一）：
 *   node build.mjs
 *   node site/build.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const siteDir = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(siteDir, "..");
const templatePath = path.join(siteDir, "template.html");
const outPath = path.join(siteDir, "index.html");
const MARKER = "/*@@INLINE_DATA@@*/";

function readJson(rel) {
  return JSON.parse(fs.readFileSync(path.join(rootDir, rel), "utf8"));
}

function fail(msg) {
  console.error("[build] " + msg);
  process.exit(1);
}

if (!fs.existsSync(templatePath)) fail("缺少 template.html");
if (!fs.existsSync(path.join(rootDir, "outputs/contests.json"))) fail("缺少 outputs/contests.json");
if (!fs.existsSync(path.join(rootDir, "data/sources.json"))) fail("缺少 data/sources.json");

const contests = readJson("outputs/contests.json");
const sourcesDoc = readJson("data/sources.json");
const coverageDoc = readJson("data/coverage.json");
const coverageSources = Array.isArray(coverageDoc.sources) ? coverageDoc.sources : [];
const coverageChecked = coverageSources.filter((s) => s.last_checked).length;
const coverageBlocked = coverageSources.filter((s) => /blocked/i.test(String(s.note || ""))).length;
const items = Array.isArray(contests.items) ? contests.items : [];
if (!items.length) fail("contests.items 为空");
if (!Array.isArray(contests.profiles) || contests.profiles.length !== 4) {
  console.warn("[build] 警告：画像数量不是 4，当前 " + (contests.profiles || []).length);
}

/* ---------- 内嵌字段裁剪：只保留页面用得到的字段 ---------- */
const KEEP = [
  "id", "name", "organizer", "kind", "grade", "evidence", "status",
  "cash", "currency", "cash_cny", "hours", "deadline", "perennial",
  "url", "eligibility", "notes", "cash_structure_text", "missing",
  "ev", "ev_model", "fit", "tier", "reason", "scores", "facts"
];
const compactItems = items.map((x) => {
  const out = {};
  for (const k of KEEP) if (x[k] !== undefined) out[k] = x[k];
  return out;
});

/* ---------- 统计口径（与页面 JS 保持一致） ---------- */
const SNAPSHOT = (() => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(contests.date || ""));
  return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : Date.UTC(2026, 10, 30);
})();
const UNKNOWN_DEADLINE_RE = /未核实|TBA|待定|未公布|起开放|无单独报名截止/i;
const parseDay = (raw) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(raw || ""));
  return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : null;
};
const deadlineDays = (x) => {
  if (x.perennial) return null;
  const raw = x.deadline == null ? "" : String(x.deadline).trim();
  if (!raw || UNKNOWN_DEADLINE_RE.test(raw)) return null;
  const d = parseDay(raw);
  return d === null ? null : Math.round((d - SNAPSHOT) / 86400000);
};

const countBy = (arr, fn) => {
  const out = {};
  for (const x of arr) {
    const k = fn(x);
    out[k] = (out[k] || 0) + 1;
  }
  return out;
};
const evidenceCounts = countBy(items, (x) => x.evidence || "unknown");
const statusCounts = countBy(items, (x) => x.status || "unknown");
const missingCounts = {};
for (const x of items) for (const f of x.missing || []) missingCounts[f] = (missingCounts[f] || 0) + 1;

const days = items.map(deadlineDays);
const within7 = days.filter((d) => d !== null && d >= 0 && d <= 7).length;
const within30 = days.filter((d) => d !== null && d >= 0 && d <= 30).length;
const expired = days.filter((d) => d !== null && d < 0).length;
const perennial = items.filter((x) => x.perennial).length;
const unknownDeadline = items.filter((x) => !x.perennial && (x.deadline == null || UNKNOWN_DEADLINE_RE.test(String(x.deadline)))).length;
const isHomepage = (u) => {
  try {
    const p = new URL(u);
    return p.pathname === "/" || p.pathname === "";
  } catch {
    return false;
  }
};
const urlRoot = items.filter((x) => x.url && isHomepage(x.url)).length;
const noUrl = items.filter((x) => !x.url).length;

/* ---------- 来源统计 ---------- */
const allSources = Array.isArray(sourcesDoc.sources) ? sourcesDoc.sources : [];
const enabledSources = allSources.filter((s) => s.enabled);
const sourceTypes = {
  bigtech: "大厂 / 平台",
  gov: "政府 / 园区",
  community: "社区 / 聚合",
  overseas: "海外平台"
};
const sourceDescs = {
  bigtech: "官方赛事页、开放平台活动页，用于确认奖金 / 日期 / 资格",
  gov: "人社、科技、工信、数据局及区县通知，现金最大、资格最硬",
  community: "赛事社区、聚合站与媒体线索，只作线索，事实回官方",
  overseas: "Kaggle、Devpost、CTFtime 等海外现金赛事与悬赏"
};
const sourceLayers = Object.keys(sourceTypes).map((id) => ({
  id,
  label: sourceTypes[id],
  desc: sourceDescs[id],
  count: enabledSources.filter((s) => s.type === id).length
}));
const sourceTierCounts = countBy(enabledSources, (s) => s.tier || "?");
const topSources = enabledSources
  .filter((s) => Number(s.last_yield) > 0)
  .sort((a, b) => Number(b.last_yield) - Number(a.last_yield))
  .slice(0, 6)
  .map((s) => ({ label: String(s.name || s.id).replace(/（.*$/, "").slice(0, 24), yield: Number(s.last_yield) }));

const meta = {
  date: contests.date || "2026-11-30",
  total: items.length,
  cashItems: items.filter((x) => Number(x.cash_cny) > 0).length,
  perennial,
  within7,
  within30,
  expired,
  unknownDeadline,
  evMissing: items.filter((x) => x.ev == null).length,
  evLadder: items.filter((x) => x.ev != null).length,
  urlRoot,
  noUrl,
  evidenceA: evidenceCounts.A || 0,
  evidenceB: evidenceCounts.B || 0,
  evidenceC: evidenceCounts.C || 0,
  statusVerified: statusCounts.verified || 0,
  statusDiscovered: statusCounts.discovered || 0,
  sourceTotal: enabledSources.length,
  coverageTotal: coverageSources.length,
  coverageChecked,
  coverageBlocked,
  dataAge: (() => {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(contests.date || ""));
    if (!m) return null;
    const d = Date.UTC(+m[1], +m[2] - 1, +m[3]);
    const n = new Date();
    const today = Date.UTC(n.getFullYear(), n.getMonth(), n.getDate());
    return Math.round((today - d) / 86400000);
  })(),
  sourceConfigured: allSources.length,
  tierS: sourceTierCounts.S || 0,
  tierA: sourceTierCounts.A || 0,
  tierB: sourceTierCounts.B || 0,
  tierC: sourceTierCounts.C || 0,
  sourceLayers,
  topSources,
  missing: Object.entries(missingCounts)
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => b.count - a.count)
};

/* ---------- 组装内嵌数据 ---------- */
// 公开站产品口径：不把个人画像当作默认人设，mine 对外显示为「现金优先画像」
const displayProfiles = contests.profiles.map((p) =>
  p.id === "mine" ? { ...p, label: "现金优先画像" } : p
);
const dataset = {
  date: contests.date || "2026-11-30",
  total: items.length,
  profiles: displayProfiles,
  items: compactItems,
  meta
};

const json = JSON.stringify(dataset)
  .replace(/</g, "\\u003c")
  .replace(/\u2028/g, "\\u2028")
  .replace(/\u2029/g, "\\u2029");

/* ---------- 注入模板 ---------- */
let template = fs.readFileSync(templatePath, "utf8");
if (!template.includes(MARKER)) fail("template.html 中找不到数据占位标记");
template = template.replace(MARKER, json);
if (template.includes(MARKER)) fail("数据占位标记未被完全替换");
const buildDate = new Date().toISOString().slice(0, 10);
template = template.replace(/@@DATA_DATE@@/g, dataset.date).replace(/@@BUILD_DATE@@/g, buildDate);

fs.writeFileSync(outPath, template, "utf8");

const sizeKb = (Buffer.byteLength(template, "utf8") / 1024).toFixed(1);
console.log("[build] 已生成 " + path.relative(rootDir, outPath));
console.log("[build] 条目 " + dataset.total + " · 画像 " + dataset.profiles.length + " · 启用源 " + meta.sourceTotal + " · 页面 " + sizeKb + " KB");
console.log("[build] 现金标的 " + meta.cashItems + " · EV 缺失 " + meta.evMissing + " · 首页类 URL " + meta.urlRoot + " · 已过期 " + meta.expired);
