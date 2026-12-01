# 版本管理

## 分支

```
main        稳定发布，只接受 release/hotfix
develop     日常集成
feat/*      功能
fix/*       修复
release/*   发版
hotfix/*    线上紧急修复
```

## 版本

`vMAJOR.MINOR.PATCH`

- v1.0.0：当前基线
- v1.0.x：hotfix
- v1.1.0：Phase 1
- v2.0.0：后端/多端

## 发版

```bash
python scripts/release.py --check
# 更新 CHANGELOG / VERSION
git checkout main
git merge --no-ff develop
git tag -a v1.1.0 -m "Phase 1: data freshness + retention"
git push origin main
git push origin v1.1.0
```

## 回滚

| 场景 | 操作 |
|---|---|
| 代码 | `git checkout v1.0.0` 本地验证；线上 `git revert` |
| 数据 | 从 tag 取 `data/contests.json`；或 `data/contests.bak-*` |
| Pages | revert `docs/` 提交并 push，Pages 自动重建 |

原则：main 不 force push、不 rewrite history。
