---
name: sync-skills-to-git
description: |
  Sync Hermes skills to the niean-skills git repository after any skill_manage
  create/patch/edit/delete operation. Handles diff, cleanup, README update, and push.
version: 1
author: niean
license: MIT
tags: [skills, git, sync, automation]
trigger: skill同步 skill推送 sync skills to git 上传skill
---

# Sync Skills to Git Repository

## Overview

每次通过 `skill_manage` 创建、编辑、patch 或删除 skill 后，必须同步到 git 仓库并 push。此 skill 定义标准流程，避免遗漏旧目录、README 不一致等问题。

## When to Use

- 刚执行了 `skill_manage(action='create/patch/edit/delete')` 操作
- 用户明确要求"同步 skill 到 git"或"推送 skill"
- 定期检查本地 skill 与 git 仓库是否一致

## Configuration

| 项目 | 值 |
|------|-----|
| Hermes skills 目录 | `~/.hermes/skills/` |
| Git 仓库目录 | `/Users/niean/code/git.zuoyebang.cc/niean/niean-skills` |
| 远程仓库 | `git.zuoyebang.cc:nieanan/niean-skills.git` |
| 分支 | `main` |

## Workflow

### 1. 确定变更范围

```bash
# 列出 Hermes 本地所有自定义 skill（排除内置的）
find ~/.hermes/skills/ -name "SKILL.md" | sort
```

对比 git 仓库中的 skill 列表，确定哪些需要同步。

### 2. 复制 Skill 到仓库

```bash
REPO=/Users/niean/code/git.zuoyebang.cc/niean/niean-skills
SKILL_DIR=~/.hermes/skills

# 复制单个 skill（保留 category 目录结构）
cp -r $SKILL_DIR/<category>/<skill-name> $REPO/<category>/
```

### 3. 通用化处理

同步前检查 SKILL.md 内容，去除 Hermes 专属依赖：
- 移除 `from hermes_tools import ...` 等代码
- 将 Hermes 特定路径改为通用变量/说明
- 不要包含用户敏感信息（用户名、密码等硬编码）

### 4. 处理 Rename/Delete 的旧残留

**关键步骤** — rename 或 delete skill 时必须同步删除 git 仓库中的旧目录：

```bash
cd $REPO

# 如果是 rename（旧名 → 新名），删除旧目录
git rm -r <category>/<old-skill-name>

# 如果是 delete，直接删除
git rm -r <category>/<deleted-skill-name>
```

### 5. 更新 README

README.md 中的 Available Skills 表格必须与实际目录一致：

```markdown
| Category | Skill | Description |
|----------|-------|-------------|
| <category> | [<name>](<category>/<name>/SKILL.md) | <description> |
```

规则：
- 按 category 字母序排列
- 同 category 内按 skill 名字母序排列
- description 取 SKILL.md frontmatter 中的首行描述（精简版）

### 6. Diff 确认后提交

```bash
cd $REPO

# 检查变更，确认无残留
git status
git diff --stat

# 提交并推送
git add -A
git commit -m "<描述性commit message>"
git push
```

### 7. 验证

```bash
cd $REPO
# 确认目录结构干净
find . -name "SKILL.md" | sort
# 确认 README 表格行数 = SKILL.md 文件数
```

## Common Pitfalls

1. **Rename 后不删旧目录** — git 仓库会同时存在新旧两个目录。必须 `git rm -r` 旧目录。
2. **README 表格不更新** — 新增/删除 skill 后忘记更新 Available Skills 表格。
3. **复制时覆盖了 references/ 下的手动修改** — 先 diff 再复制。
4. **包含 Hermes 专属代码** — `hermes_tools`、`skill_view()`、`skill_manage()` 等是 Hermes 运行时 API，通用 skill 文件中不应出现。
5. **忘记 push** — commit 了但没 push，远程仓库不同步。
6. **敏感信息泄露** — 用户名、token 等不要出现在 skill 文件中，用变量占位。

## Verification Checklist

- [ ] git 仓库中的 skill 目录与 `~/.hermes/skills/` 自定义 skill 一致
- [ ] 无残留的旧目录（rename/delete 场景）
- [ ] README Available Skills 表格行数 = 仓库中实际 SKILL.md 数量
- [ ] SKILL.md 中无 Hermes 专属依赖和敏感信息
- [ ] `git status` 干净，`git push` 完成
