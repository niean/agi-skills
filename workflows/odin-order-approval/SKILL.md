---
name: odin-order-approval
description: |
  Odin 管控单审批流程 — 通过 OPA（ask_opa）查询待审批工单、查看详情、执行审批。
version: 2.6.0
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

用户要求审批工单、查看待审批列表、同意/拒绝管控单时加载此 skill。
关键词：审批工单、待审批、管控单、同意、拒绝、CM开头的工单号。

**快捷指令**：用户说"自动审批工单"时，直接触发定时任务 `cronjob run odin-auto-approval`，无需进入交互审批流程。

## 审批流程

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

**按列表编号批量操作（推荐，动宾结构）**：
- `拒绝1 同意2` — 拒绝第1条，同意第2条
- `同意全部` / `拒绝全部` — 列表中所有工单执行相同动作
- `同意1-3 拒绝4` — 范围+单个混合
- `同意1 备注:xxx` — 编号操作+自定义备注

**按工单号操作**：
- `同意CM26661450` — 同意单个工单
- `拒绝CM26661450` — 拒绝单个工单
- `同意CM26661450 备注内容` — 同意并附带自定义备注

**审批备注规则**：
- 用户提供了备注 → 使用用户输入
- 用户未提供备注 → 默认 `{当前用户名称拼音}'s Assistant`

### Step 4: 执行审批

通过 ask_opa 执行：`"同意 CM工单号，备注 {当前用户名称拼音}'s Assistant"`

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

## Cron 自动审批（定时任务模式）

定时任务 `odin-auto-approval`（Job ID: 69b434e29ac6）周一至周五 10:00-21:00 整点自动运行。

**规则维护**：所有审批规则直接维护在 cronjob prompt 中，不另存文件。变更规则时只需更新 cronjob prompt。

**编号体系**：通过规则 1-N（当前1-11），拒绝规则 1001+。

**审批备注格式**：`{当前用户名称拼音}'s Assistant(Cron): 规则N：简短描述`。通过和拒绝统一此格式，描述为匹配规则的关键信息摘要。

## 安全约束（强制）

1. **单步审批原则** — 每次只执行一个步骤的审批。当前步骤完成后若有下一步，重新展示给用户确认。
2. **批量上限** — 单次最多处理 10 个工单。超过时提示分批。
3. **高峰期审批二次确认** — 当审批类型为"高峰期审批"时，必须向用户发起二次确认，且只有收到精确的`确认`或`YES`字样才允许执行。其他任何表意相似的回复（如"好的"、"可以"、"同意"、"ok"等）一律视为未确认，不执行审批。

## OPA 待审批列表数据质量问题

OPA 返回的待审批列表存在缓存/延迟问题，已知表现：
- **已完成工单仍出现在待审批列表中**
- **发单人信息不一致**
- **工单数量波动**

**应对策略**：
- 对可疑工单单独查详情确认真实状态。
- 如果用户指出某工单已处理完毕，信任用户判断并从有效列表中移除。

## Pitfalls

1. **禁止硬编码用户名** — cron prompt、skill文档、memory中绝对不能出现具体用户姓名（如"聂安/聂安安/niean/nieanan"）。必须使用模板变量 `{当前用户}` 和 `{当前用户名称拼音}`。目标是可迁移、通用化。用户对此非常敏感，会直接批评。即使在"示例"或"说明性文字"中也不许出现。
2. **规则变更只改 cronjob prompt** — 规则明细只维护在 cron prompt 中，不同步到 skill/memory。变更后无需同步 git（SKILL.md 不含规则明细）。
3. **新增规则的插入编号** — 通过规则顺序编号(1-N)，拒绝规则从1001起。插入新通过规则时后续顺延。
4. **Gateway 重启导致 cron miss** — 若 gateway 在整点前后重启，会错过该整点调度。发现 miss 时手动 `cronjob run` 补跑即可，非配置问题。
4. **OPA expireType字段不可信** — OPA对有效期文字描述可能误判（如将1天报告为永久），必须以payload原始数值判断。
5. **重复列表简化展示** — 如果列表中的工单与上次展示完全相同，直接标注"与上次相同，无新增"并列出简表。
6. **简洁输出** — 只展示用户需要的关键信息，不要冗长表格或重复分析。
7. **默认只查首审** — 不传 all 参数，只有用户明确要求时才查所有待审批工单。
8. **Gateway 重启导致 cron miss** — 如果用户报告某整点未执行，先查 gateway 进程启动时间（`ps -eo pid,lstart,command | grep hermes`）。若 gateway 在该整点前后重启过，即为原因。手动 `cronjob run` 补跑即可，无需修配置。
