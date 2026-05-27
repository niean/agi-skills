# Skills

Reusable AI agent skills — structured knowledge and workflows that any compatible agent (Hermes, OpenClaw, etc.) can load and follow.

## Structure

```
skills/
├── README.md
├── <category>/
│   └── <skill-name>/
│       ├── SKILL.md              # Main skill file (YAML frontmatter + markdown body)
│       └── references/           # Optional supporting files
│           └── *.md
```

## Skill Format

Each skill is a `SKILL.md` file with YAML frontmatter followed by a markdown body:

```yaml
---
name: my-skill               # lowercase, hyphens, unique
description: One-line description of what this skill does.
version: 1
author: niean
license: MIT
tags: [tag1, tag2]
trigger: keyword phrases that indicate when to use this skill
---

# Skill Title

Markdown body with instructions, code examples, pitfalls, etc.
```

### Required Fields

| Field | Description |
|-------|-------------|
| `name` | Unique skill identifier, lowercase with hyphens |
| `description` | One-line summary, ≤ 1024 chars |

### Optional Fields

| Field | Description |
|-------|-------------|
| `version` | Semver or integer |
| `author` | Author name |
| `license` | License identifier |
| `tags` | Categorization tags |
| `trigger` | Keywords/phrases for matching user intent |

## Available Skills

| Category | Skill | Description |
|----------|-------|-------------|
| apple | [chrome-applescript-automation](apple/chrome-applescript-automation/SKILL.md) | Control Chrome on macOS via AppleScript — tab management, JS execution, screenshots |
| apple | [mac-camera](apple/mac-camera/SKILL.md) | Capture photos from Mac camera using imagesnap CLI |
| devops | [aliyun-oss](devops/aliyun-oss/SKILL.md) | Upload files to Alibaba Cloud OSS via STS + signed URL |
| devops | [sync-skills-to-git](devops/sync-skills-to-git/SKILL.md) | Sync Hermes skills to niean-skills git repo after create/patch/delete |
| workflows | [photo-and-upload](workflows/photo-and-upload/SKILL.md) | Mac摄像头拍照(512p) + 阿里云OSS上传，返回下载链接 |
| workflows | [record-and-upload](workflows/record-and-upload/SKILL.md) | Mac摄像头录像10秒 + 阿里云OSS上传，返回下载链接 |
| workflows | [odin-order-approval](workflows/odin-order-approval/SKILL.md) | Odin 管控单审批 — Chrome自动化查看/审批工单 |

## Usage

### As a Hermes Agent skill source

Copy or symlink skills into `~/.hermes/skills/`:

```bash
# Copy a single skill
cp -r devops/aliyun-oss ~/.hermes/skills/devops/

# Or symlink the whole repo
ln -s /path/to/this/repo/devops/aliyun-oss ~/.hermes/skills/devops/aliyun-oss
```

### As an OpenClaw skill source

Point your agent config to this repository. Skills are auto-discovered by scanning for `SKILL.md` files.

### Programmatic discovery

```bash
# List all skills
find . -name "SKILL.md" -exec dirname {} \; | sort

# Extract skill metadata
grep -A5 "^---" <category>/<skill>/SKILL.md | head -10
```

## Contributing

1. Create `<category>/<skill-name>/SKILL.md`
2. Include required YAML frontmatter (`name`, `description`)
3. Write clear instructions with code examples
4. Add a Pitfalls section for known issues
5. Add supporting files under `references/` if needed
6. Update the Available Skills table in this README

## License

MIT