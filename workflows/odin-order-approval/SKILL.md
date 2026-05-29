---
name: odin-order-approval
description: |
  Odin 管控单审批流程 — 交互式审批和定时自动审批均通过 OPA（ask_opa）完成。
  包含定时自动审批规则（cron job odin-auto-approval，周一至周五 10-21点每小时整点，规则见 references/auto-approval-rules.md）。
version: 2.0.0
platforms: [macos]
enabled: false
metadata:
  hermes:
    tags: [odin, approval, workflow, opa]
    category: workflows
    related_skills: []
---

# Odin 管控单审批

通过 OPA（ask_opa 工具）完成 Odin 运维平台的工单审批流程。

## 触发条件

用户要求审批工单、查看待审批列表、同意/拒绝管控单时加载此 skill。
关键词：审批工单、待审批、管控单、同意、拒绝、CM开头的工单号、自动审批、审批定时任务。

## OPA 交互式审批流程

### Step 1: 获取待审批工单列表

调用 ask_opa："查看我的待审批工单列表（首审）"

展示格式：
| # | 单号 | 工单类型 | 描述 | 审批类型 | 发单人 | 创建时间 |

**工单ID链接规则（强制）**：所有输出中的工单ID（如CM26731791）必须格式化为可点击的Markdown链接：
`[CM26731791](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26731791)`
适用于：列表展示、Payload标题、审批结果汇总等所有出现工单号的地方。

### Step 2: 展示工单详情/Payload

列表展示后，调用 ask_opa 查看第1条工单详情，提取有效信息展示给用户。

**展示原则**：
- 不展示原始大段 JSON，而是提取对用户有价值的关键字段
- **必须标明当前审批类型**：发单审批、高峰期审批、执行检查等
- 根据工单类型智能提取（举例）：
  - 机器申请：规格、数量、预算单元、网络区域、用途备注
  - 自助调数/SQL上线：数据库名、SQL内容摘要、申请人
  - EIP创建：数量、带宽、线路类型、用途
  - 个性化云服务-订单结算：产品名、订单号、金额、域名/资源详情
  - CD部署/虚机CD部署：服务名、镜像版本、部署集群、上线备注
  - RocketMQ相关：集群名、新旧节点IP、操作类型
  - LB配置变更：变更类型、后端IP+端口、权重
  - 多云桶创建：桶名、地域、厂商

**示例输出**：
```
**#2 [CM26718704](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26718704) CD部署** — **高峰期审批**
- 类型：镜像上线
- 服务：op/odin-cloud-manager
- 部署集群：k8s.devops.tx.bj6
- 镜像：product-v.1f58fbe98...
- 备注：完善机器工单AI补全接口并抽离AES加解密为公共模块
- 审批人：部署T2（nieanan, dongxiaocong）

**#3 [CM26718650](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26718650) Odin权限申请** — **发单审批（组织TL）**
- 申请人：wangxiujie
- 节点路径：ZUOYEBANG_docker_op
- 权限类型：部署权限
- 审批人：组织TL（nieanan）
```

### Step 3: 用户输入审批指令

等待用户指令，支持以下格式：

**按列表编号批量操作（推荐）**：
- `1拒绝 2同意` — 第1条拒绝，第2条同意
- `全部同意` / `全部拒绝` — 列表中所有工单执行相同动作
- `1-3同意 4拒绝` — 范围+单个混合
- `1同意 备注:xxx` — 编号操作+自定义备注

**按工单号操作**：
- `同意CM26661450` — 同意单个工单
- `拒绝CM26661450` — 拒绝单个工单
- `同意CM26661450 备注内容` — 同意并附带自定义备注

**审批备注规则**：
- 用户提供了备注 → 使用用户输入
- 用户未提供备注 → 默认 `NieAn's Assistant`

### Step 4: 执行审批

通过 ask_opa 执行：`"同意 CM工单号，备注 NieAn's Assistant"`

逐条执行，汇总结果。

### Step 5: 结果展示

```
审批结果：
- [CM26715355](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26715355): 同意
- [CM26680547](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26680547): 跳过，登录用户不在审批人列表
- [CM26661450](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26661450): 拒绝
```

**结束标志（强制）**：流程最终输出的最后一行必须是独立的「任务结束」四个字。

**用户说"都不处理"时** — 直接回复确认并输出"任务结束"，不追问。

## 安全约束（强制）

1. **单步审批原则** — 每次只执行一个步骤的审批。当前步骤完成后若有下一步，重新展示给用户确认。
2. **批量上限** — 单次最多处理 10 个工单。超过时提示分批。

## OPA 自动审批定时任务

当前已配置 cron job `odin-auto-approval`（周一至周五 10:00-21:00 每小时整点，`0 10-21 * * 1-5`），通过 ask_opa 自动处理符合规则的工单。

### 自动审批规则体系

规则通过 cron job prompt 维护，当前规则：
- 规则1：个性化云服务-订单结算，金额 < 1000元，且非高峰期审批 → 自动通过
- 规则2：LB配置变更，新增RS绑定（后端IP+端口）→ 自动通过（不受高峰期限制）

### 管理要点

- Cron job 使用 toolset `opa`（即 ask_opa 工具）
- 调度周期：周一至周五 10:00-21:00 每小时整点（`0 10-21 * * 1-5`）
- Cron 自动审批备注统一为 "NieAn's Assistant(Cron)"
- 人工交互审批备注默认为 "NieAn's Assistant"
- 通过备注区分来源，便于事后追溯
- 静默模式：无工单或无匹配规则时不发消息，只有实际审批才通知
- 修改规则时用 `cronjob action=update` 更新 prompt 即可
- 高峰期审批限制是逐规则配置的（规则1受限，规则2不受限），不是全局统一的

### 规则扩展模板

新增规则时在 prompt 的"自动审批规则"section 追加：
```
规则N：<工单类型>，<条件1>，<条件2>，自动审批通过，备注 "NieAn's Assistant(Cron)"。
```

## 关联资源

- `references/opa-http-protocol.md` — OPA 的 HTTP/SSE 通信协议、认证方式、Token 刷新流程。
- `references/auto-approval-cron.md` — OPA 自动审批 cron job 的完整 prompt 模板和规则维护指南。
- `references/auto-approval-rules.md` — 定时自动审批规则配置。
- `references/opa-caching-pitfall.md` — OPA 后端返回过期数据的问题和修复方案。
- `references/cron-log-inspection.md` — 查看 cron job 执行日志的方法。

## OPA 待审批列表数据质量问题

OPA 返回的待审批列表存在缓存/延迟问题，已知表现：
- **已完成工单仍出现在待审批列表中** — 工单已审批通过但下次查询时仍被列出。
- **发单人信息不一致** — 同一工单号在不同次查询中显示不同的发单人。
- **工单数量波动** — 连续两次查询返回不同数量的工单。

**应对策略**：
- 当用户质疑列表准确性时，对可疑工单单独查详情确认真实状态。
- 不要对 OPA 列表数据做过度信赖，已完成/已关闭的工单需排除。
- 如果用户指出某工单已处理完毕，信任用户判断并从有效列表中移除。

## 操作原则

- **重复列表简化展示** — 如果列表中的工单与上次展示完全相同，直接标注"与上次相同，无新增"并列出简表。
- **简洁输出**：只展示用户需要的关键信息，不要冗长表格或重复分析。
- **默认只查首审** — 不传 all 参数，只有用户明确要求时才查所有待审批工单。
