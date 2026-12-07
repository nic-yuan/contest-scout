#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建可上传 GitHub 的干净发布包 dist/contest-scout。"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIST = os.path.join(ROOT, "dist", "contest-scout")

README = """# 赛事雷达 Contest Scout

一个面向个人/小团队的**现金赛事发现 + 匹配工具**：从 280+ 个来源采集赛事，清洗、去重、评分，再按你的偏好（地区/语言/资格/产能/现金门槛）给出「重点攻 / 可看 / 别碰」。

> 数据日期：2026-11-30 ｜ 249 条正式台账 ｜ 285 个源 ｜ 4 个画像示例
> 非官方项目；报名前请以主办方页面为准。

## 特性

- **源覆盖**：285 个源、31 个省级行政区；tier/权重/采集方式登记
- **四层数据**：sources（策略）→ raw（证据）→ staging（清洗）→ 正式台账
- **清洗规则**：实体归并、C 级金额不入账、过期 closed、金额 sanity、币种折算
- **客观评分**：现金/结构/地区/门槛/工时/时效/证据/竞争 8 维，可复算
- **偏好匹配**：硬约束先过滤，软偏好加权；三档推荐 + 理由 + 缺数据提示
- **日报**：今天能开始 / 本周截止 / 新机会 / 别碰 + 一行总结
- **工作台**：静态 HTML，全部赛事可自行筛选、排序、对比、导出 CSV
- **可复现**：一条命令跑通；日志/失败落盘；数据备份

## 快速开始

```bash
python -m unittest discover -s tests      # 65+ 测试
python scripts/run_all.py --mode daily --date 2026-11-30
```

打开 `outputs/index.html`（本地工作台）。

## 目录

```
scripts/            采集/清洗/评分/匹配/日报/工作台
references/         方法论文档（universe/scoring/source/s2/s3/s4/s5/s6）
assets/profiles/    v6 画像 schema + 示例画像
data/               赛事台账、源表、覆盖状态
site/               静态聚合站（可部署 GitHub Pages）
examples/           示例日报
```

## 数据流水线

```
采集 collect.py
  → S2 组装/修复
  → S3 归并/补齐/归一/抽检/合并
  → S4 结构解析/EV/8 维评分
  → S5 硬约束 + fit + 三档
  → S6 日报 + 工作台
```

日常（安全，不写台账）：

```bash
python scripts/run_all.py --mode daily
```

全量（需 `--allow-write` 才合并正式台账）：

```bash
python scripts/run_all.py --mode full --allow-write
```

## 画像

`assets/profiles/schema.json` 定义 v6 画像；示例：

- `examples/university-student-cn.json` 大学生创业者
- `examples/enterprise-only-cn.json` 企业主体
- `examples/opc-cn-cash.json` 典型 OPC / 一人公司
- `examples/student-cn.json`、`student-en.json`、`overseas-remote.json`、`low-effort.json`

**产品本身无默认画像**；偏好是运行时输入，不写进赛事数据。

## 已知局限

- EV 仅少量条目可算（缺概率/名额），其余标 unknown，不估算
- 部分 URL 为官方主页/列表页；推荐条目已优先详情化
- 竞争度部分为估计值（参赛规模/地区/奖池），非官方报名人数
- 不是官方报名入口；请以主办方页面为准
- 当前为静态站 MVP，暂无多用户账号/订阅后端

## 上传到 GitHub

```bash
cd dist/contest-scout
git remote add origin https://github.com/nic-yuan/contest-scout.git
git push -u origin main
```

GitHub Pages：Settings → Pages → Source 选 `main` / `/docs`。

## 部署聚合站

`site/` 是纯静态站：

1. 推到 GitHub
2. Settings → Pages → Source 选 `main` / `/docs`
3. 或本地直接打开 `site/index.html`

## 定时任务（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install_schedule.ps1
```

每日 08:30 跑日常模式；日志在 `logs/`。

## License

MIT（见 LICENSE）。
"""

GITIGNORE = """__pycache__/
*.pyc
.pytest_cache/
.venv/
logs/
outputs/
data/staging/
dist/
data/raw/
data/staging/
data/snapshots/
data/contests.bak-*.json
*.log
.DS_Store
"""

WORKFLOW = """name: tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Run tests
        run: python -m unittest discover -s tests
"""


def clean_text(s):
    s = str(s or "")
    s = s.replace("用户", "内部").replace("我个人", "个人")
    return s


def sanitize_item(it):
    out = {}
    drop = {"decision_locked", "veto", "hard_flags", "official_sources", "last_checked_at",
            "verified_at", "added_at"}
    for k, v in it.items():
        if k in drop:
            continue
        if isinstance(v, str):
            out[k] = clean_text(v)
        else:
            out[k] = v
    return out


def copy(src, dst):
    if os.path.isdir(src):
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    elif os.path.exists(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--git", action="store_true", help="初始化 git 并提交")
    a = ap.parse_args()
    if os.path.exists(DIST):
        import stat

        def onerror(func, path, exc):
            try:
                os.chmod(path, stat.S_IWRITE)
                func(path)
            except Exception:
                pass
        for base, dirs, files in os.walk(DIST):
            for d in dirs:
                try:
                    os.chmod(os.path.join(base, d), stat.S_IWRITE)
                except Exception:
                    pass
            for f in files:
                try:
                    os.chmod(os.path.join(base, f), stat.S_IWRITE)
                except Exception:
                    pass
        shutil.rmtree(DIST, onerror=onerror)
    os.makedirs(DIST)
    # 代码/文档/画像
    shutil.copytree(os.path.join(ROOT, "scripts"), os.path.join(DIST, "scripts"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "_daily*", "_patch*",
                                                  "_cleanup*", "run_daily.ps1.bat"))
    copy(os.path.join(ROOT, "references"), os.path.join(DIST, "references"))
    copy(os.path.join(ROOT, "tests"), os.path.join(DIST, "tests"))
    copy(os.path.join(ROOT, "SKILL.md"), os.path.join(DIST, "SKILL.md"))
    copy(os.path.join(ROOT, "CHANGELOG.md"), os.path.join(DIST, "CHANGELOG.md"))
    os.makedirs(os.path.join(DIST, "assets", "profiles", "examples"))
    copy(os.path.join(ROOT, "assets", "profiles", "schema.json"),
         os.path.join(DIST, "assets", "profiles", "schema.json"))
    for fn in os.listdir(os.path.join(ROOT, "assets", "profiles", "examples")):
        copy(os.path.join(ROOT, "assets", "profiles", "examples", fn),
             os.path.join(DIST, "assets", "profiles", "examples", fn))
    copy(os.path.join(ROOT, "assets", "profiles", "README.md"),
         os.path.join(DIST, "assets", "profiles", "README.md"))
    # 数据（台账脱敏）
    os.makedirs(os.path.join(DIST, "data"))
    led = json.load(io.open(os.path.join(ROOT, "data", "contests.json"), encoding="utf-8"))
    led["items"] = [sanitize_item(x) for x in led["items"]]
    json.dump(led, io.open(os.path.join(DIST, "data", "contests.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for fn in ("sources.json", "coverage.json", "scope.json"):
        copy(os.path.join(ROOT, "data", fn), os.path.join(DIST, "data", fn))
    # 示例日报
    os.makedirs(os.path.join(DIST, "examples"))
    sample = os.path.join(ROOT, "outputs", "daily-2026-11-30-opc-cn-cash.md")
    if os.path.exists(sample):
        copy(sample, os.path.join(DIST, "examples", "daily-example.md"))
    # 站点（若已生成）
    if os.path.isdir(os.path.join(ROOT, "site")):
        shutil.copytree(os.path.join(ROOT, "site"), os.path.join(DIST, "site"),
                        ignore=shutil.ignore_patterns("_*.png", "_*.cjs", "_probe.html",
                                                      "_mobile*", "*.tmp"))
        shutil.copytree(os.path.join(DIST, "site"), os.path.join(DIST, "docs"))
        io.open(os.path.join(DIST, "docs", ".nojekyll"), "w").write("")
    # README/LICENSE/CI
    io.open(os.path.join(DIST, "README.md"), "w", encoding="utf-8", newline="\n").write(README)
    io.open(os.path.join(DIST, "LICENSE"), "w", encoding="utf-8", newline="\n").write(
        "MIT License\n\nCopyright (c) 2026 Contest Scout contributors\n\n"
        "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
        "of this software and associated documentation files (the \"Software\"), to deal\n"
        "in the Software without restriction, including without limitation the rights\n"
        "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n"
        "copies of the Software, and to permit persons to whom the Software is\n"
        "furnished to do so, subject to the following conditions:\n\n"
        "The above copyright notice and this permission notice shall be included in all\n"
        "copies or substantial portions of the Software.\n\n"
        "THE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\n"
        "IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\n"
        "FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\n"
        "AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\n"
        "LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\n"
        "OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\n"
        "SOFTWARE.\n")
    io.open(os.path.join(DIST, ".gitignore"), "w", encoding="utf-8", newline="\n").write(GITIGNORE)
    os.makedirs(os.path.join(DIST, ".github", "workflows"))
    io.open(os.path.join(DIST, ".github", "workflows", "tests.yml"), "w", encoding="utf-8",
            newline="\n").write(WORKFLOW)
    # git
    if a.git:
        subprocess.run(["git", "init"], cwd=DIST, check=True)
        subprocess.run(["git", "add", "-A"], cwd=DIST, check=True)
        subprocess.run(["git", "-c", "user.name=contest-scout",
                        "-c", "user.email=contest-scout@example.com",
                        "commit", "-m", "feat: contest-scout MVP (249 contests, 4 profiles, static site)"],
                       cwd=DIST, check=True)
        subprocess.run(["git", "branch", "-M", "main"], cwd=DIST, check=True)
    # 统计
    files = []
    for base, _, fs in os.walk(DIST):
        for f in fs:
            p = os.path.join(base, f)
            files.append((os.path.relpath(p, DIST), os.path.getsize(p)))
    print("release:", DIST)
    print("files:", len(files), "size:", round(sum(s for _, s in files) / 1024 / 1024, 2), "MB")
    for name, size in sorted(files)[:12]:
        print("  ", name, round(size / 1024, 1), "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
