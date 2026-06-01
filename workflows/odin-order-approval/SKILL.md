---
name: odin-order-approval
description: |
  Odin 管控单审批流程 — 通过 OPA（ask_opa）查询待审批工单、查看详情、执行审批。
version: 2.7.0
platforms: [macos]
enabled: false
metadata:
  author: niean
  hermes:
    tags: [odin, approval, workflow, opa]
    category: workflows
    related_skills: []
    linked_files:
      - references/opa-http-protocol.md
      - references/opa-caching-pitfall.md
---

# Odin 管控单审批

通过 OPA（ask_opa 工具）完成 Odin 运维平台的工单审批流程。

## 触发条件

关键词：审批工单、待审批、管控单、同意、拒绝、CM开头的工单号。

**快捷指令**：用户说"自动审批工单"时，直接 `cronjob run odin-auto-approval`。

## 审批流程

### Step 1: 获取待审批工单列表

调用 ask_opa："查看我的待审批工单列表（首审）"

展示格式：`| # | 单号 | 工单类型 | 描述 | 审批类型 | 发单人 | 创建时间 |`

**工单ID链接规则（强制）**：所有工单号格式化为链接：
`[CM26731791](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26731791)`

### Step 2: 展示工单详情

列表展示后，调用 ask_opa 查看第1条工单详情。

**展示原则**：
- 提取关键字段，不展示原始 JSON
- 必须标明审批类型（发单审批/高峰期审批/执行检查等）
- 根据工单类型智能提取（机器申请→规格数量、CD部署→服务名镜像版本、SQL上线→数据库SQL摘要等）

### Step 3: 用户输入审批指令

支持格式：
- `同意1 拒绝2` / `同意全部` / `拒绝全部` / `同意1-3 拒绝4`
- `同意CM26661450` / `拒绝CM26661450 备注内容`
- `同意1 备注:xxx`

**备注规则**：用户提供→使用用户输入；未提供→默认 `{当前用户名称拼音}'s Assistant`

### Step 4: 执行审批

通过 ask_opa 逐条执行，汇总结果：
```
审批结果：
- [CM26715355](链接): 同意
- [CM26680547](链接): 跳过，登录用户不在审批人列表
```

**结束标志（强制）**：最后一行必须是独立的「任务结束」。

用户说"都不处理"→直接确认+输出"任务结束"。

## Cron 自动审批

定时任务 `odin-auto-approval`（Job ID: 69b434e29ac6）周一至周五 10:00-21:00 整点运行。

- 规则只维护在 cronjob prompt 中，变更规则只需 `cronjob update`
- 编号体系：通过规则 1-N，拒绝规则 1001+
- 备注格式：`{当前用户名称拼音}'s Assistant(Cron): 规则N：简短描述`

## 安全约束

1. **单步审批** — 每次只执行一个步骤，完成后若有下一步重新展示确认。
2. **批量上限** — 单次最多 10 个工单，超过提示分批。
3. **高峰期审批二次确认** — 必须收到精确的`确认`或`YES`才执行。"好的/可以/ok"等一律视为未确认。

## Pitfalls

1. **禁止硬编码用户名** — 必须使用模板变量 `{当前用户}`/`{当前用户名称拼音}`，包括示例文字中也不许出现具体姓名。
2. **规则变更只改 cronjob prompt** — 不同步到 skill/memory/git。
3. **新增规则编号** — 通过规则顺序编号(1-N)，拒绝规则1001起，插入后顺延。
4. **Gateway 重启导致 cron miss** — 查 `ps -eo pid,lstart,command | grep hermes` 确认，手动 `cronjob run` 补跑。
5. **OPA expireType字段不可信** — 必须以 payload 原始数值判断有效期。
6. **重复列表简化** — 与上次相同时标注"无新增"并列简表。
7. **简洁输出** — 只展示关键信息，不要冗长表格或重复分析。
8. **默认只查首审** — 只有用户明确要求时才查所有待审批工单。

## OPA 数据质量问题

OPA 待审批列表存在缓存/延迟：已完成工单可能仍出现、发单人信息不一致。对可疑工单单独查详情确认，信任用户判断。
