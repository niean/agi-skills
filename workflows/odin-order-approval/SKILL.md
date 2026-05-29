---
name: odin-order-approval
description: |
  Odin 管控单审批流程 — 交互式审批通过 OPA 查询和操作（主路径），Chrome AppleScript 自动化为备用。
  包含定时自动审批规则（cron job odin-auto-approval，周一至周五 10-21点每小时整点，规则见 references/auto-approval-rules.md）。
version: 1.0.0
platforms: [macos]
enabled: false
metadata:
  hermes:
    tags: [odin, approval, workflow, chrome, automation]
    category: workflows
    related_skills: [chrome-applescript-automation]
---

# Odin 管控单审批

通过 Chrome + AppleScript JavaScript 执行，完成 Odin 运维平台的工单审批流程。

## 触发条件

用户要求审批工单、查看待审批列表、同意/拒绝管控单时加载此 skill。
关键词：审批工单、待审批、管控单、同意、拒绝、CM开头的工单号、自动审批、审批定时任务。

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
- 执行时段：周一至周五 10:00-21:00（schedule: `0 10-21 * * 1-5`），周末和非工作时段不执行

### 规则扩展模板

新增规则时在 prompt 的"自动审批规则"section 追加：
```
规则N：<工单类型>，<条件1>，<条件2>，自动审批通过，备注 "NieAn's Assistant(Cron)"。
```
注意：高峰期审批限制按需加入条件中，不是全局默认。

## 关联资源

- `references/opa-http-protocol.md` — OPA (OP Agent) 的 HTTP/SSE 通信协议、认证方式、Token 刷新流程。Hermes 通过 opa-client plugin 调用 OPA 获取运维领域知识。
- `references/auto-approval-cron.md` — OPA 自动审批 cron job 的完整 prompt 模板和规则维护指南。
- `references/auto-approval-rules.md` — 定时自动审批规则配置（cron job `odin-auto-approval`，周一至周五 10-21点每小时整点通过 OPA 自动审批符合条件的工单）。
- `references/opa-caching-pitfall.md` — OPA 后端返回过期数据的问题、修复方案（timestamp + no-cache headers）、验证方法。

## OPA 待审批列表数据质量问题

OPA 返回的待审批列表存在缓存/延迟问题，已知表现：
- **已完成工单仍出现在待审批列表中** — 工单已全部审批通过并执行完成，但下次查询时仍被列出。
- **发单人信息不一致** — 同一工单号在不同次查询中显示不同的发单人。
- **工单数量波动** — 连续两次查询返回不同数量的工单（非审批操作导致的变化）。

**应对策略**：
- 当用户质疑列表准确性时，对可疑工单单独查详情确认真实状态。
- 不要对 OPA 列表数据做过度信赖，已完成/已关闭的工单需排除。
- 如果用户指出某工单已处理完毕，信任用户判断并从有效列表中移除。
- `references/cron-log-inspection.md` — 查看 cron job 执行日志的方法（文件位置、结构解析、提取有效输出）。

## 核心工作流概览

```
Phase 1: 获取列表
  新开Tab → 加载待审批页 → delay 8s → 抓取innerText → 关闭Tab

Phase 2: 展示列表 + 第1条工单的有效Payload，等待用户指令
  展示表格（单号/类型/描述/发单人/创建时间）
  自动进入第1条工单详情页，抓取「变更内容」JSON 并以可读格式展示关键字段
  （不展示原始大段JSON，而是提取有效信息如：申请人、资源类型、数量、备注等）
  注意：列表和第1条Payload合并在同一条消息中输出，不要单独发一条"正在查看..."的临时消息
  关闭详情Tab后等待用户输入操作，支持格式:
    - "同意所有" / "拒绝所有"
    - "1同意 2拒绝"（按序号批量）
    - "同意CM26718260"（按工单号）
    - "同意CM26718260 备注内容"（附自定义备注）
    - 无备注时默认 "NieAn's Assistant"

Phase 3: 逐个进入详情页，校验权限
  新开Tab(完整URL) → delay 8s → 验证nieanan在审批人列表中
  不在 → 跳过并记录 / 在 → 继续

Phase 4: 执行审批
  点击"同意/拒绝"按钮 → delay 2s → 弹窗填备注+点击"确定" → delay 2s → 验证状态变为"已审批" → 关闭Tab
  若审批后出现下一个待审批步骤 → 重新展示给用户确认，不自动连续审批

Phase 5: 汇总结果
  审批结果：
  - CM26718178: 拒绝
  - CM26707696: 同意
  - CM26680547: 跳过，登录用户不在审批人列表
  任务结束
```

## 前置条件

- Chrome 已登录 Odin 平台（op.zuoyebang.cc）
- Chrome 已开启「允许 Apple 事件中的 JavaScript」
- macOS 已授予 Screen Recording + Accessibility 权限

- 依赖 skill: chrome-applescript-automation

## 安全约束（强制）

以下规则优先级最高，任何流程步骤均不得违反：

1. **审批人校验** — 审批前必须确认当前登录账号在工单的审批人列表中。审批人可能显示在主列表中，也可能隐藏在"更多"中（页面文本显示为 `xxx,yyy更多`）。只要页面文本中该审批行包含当前用户名即可放行；若整个审批区域都找不到当前用户名，才拒绝执行并告知用户。注意：用户可能不是第一级审批人（如网关管理员中的"更多"），但只要在审批人名单中就有权审批。
2. **单步审批原则** — 一个工单中可能有多个审批步骤（如发单审批、执行检查、高峰期审批等），每次只执行一个步骤的审批。当前步骤审批完成后，若出现下一个待审批步骤，必须重新向用户展示并等待用户确认，不得自动连续审批多个步骤。
3. **批量上限** — 单次审批操作最多处理 10 个工单。如果待审批列表超过 10 条，只展示前 10 条并提示用户分批处理。用户指令中涉及超过 10 个工单时，拒绝执行并要求缩减范围。

## 关键设计决策

1. **数据获取** — 读取 `document.body.innerText`，不走 API（接口路径未知，axios 闭包无法 hook）
2. **页面导航** — 每次关闭旧 Tab + `make new tab` 用完整 URL，绝不用 JS 改 hash（SPA 会 404 崩溃不可恢复）
3. **Tab 保持 active** — SPA 异步请求在非活跃 Tab 不发出，必须让新 Tab 前台加载 8s 再抓数据
4. **URL 验证** — 每次执行 JS 前先验证 `location.href` 包含预期路径，Tab 索引不可信
5. **Shell 转义** — 始终用 heredoc (`osascript <<'EOF'`) 避免引号地狱，备注中的单引号用 JS `\\x27` 转义

## 流程步骤

### Step 1: 展示待审批工单列表

在后台 Tab 中打开待审批页面，获取工单列表并展示给用户。不影响用户当前浏览的页面。

**页面地址**: `https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true`

**重要**：必须使用完整 URL 在新 Tab 中打开。等待时间建议 7 秒（SPA + 异步数据加载）。如果页面显示 0 条但用户坚持有工单，可能原因：
- 页面加载未完成（增加 delay 到 8-10 秒重试一次）
- 登录态过期（检查是否有"你好 xxx"字样）
- 工单在用户查看后已被他人审批

- `onlyFirstVerify=true` — 仅显示需要我作为首审的工单
- `onlyFirstVerify=all` — 显示所有待我审批的工单（含非首审）

```applescript
-- 新开 Tab（保持active让SPA加载数据，见Pitfall #23）
tell application "Google Chrome"
    tell front window
        make new tab with properties {URL:"https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true"}
        set tabCount to count of tabs
    end tell
end tell

delay 8  -- 等 SPA 数据加载（至少7-10秒）

-- 对新 Tab 执行 JS 抓取数据
tell application "Google Chrome"
    tell front window
        tell tab tabCount
            set jsResult to execute javascript "..."
        end tell
    end tell
end tell

-- 数据抓完后关闭新Tab
tell application "Google Chrome"
    tell front window
        close tab tabCount
    end tell
end tell
```

```javascript
// 获取登录用户
"String((document.body.innerText.match(/你好 (\\w+)/) || [])[1] || 'unknown')"

// 获取页面文本内容（包含工单列表，用此判断是否有工单）
// 判断有无工单：检查返回文本中是否包含 CM\d+ 格式的工单号，而非依赖分页组件
"String(document.body.innerText.substring(0, 5000))"
```

展示格式：
| # | 单号 | 工单类型 | 描述 | 审批类型 | 发单人 | 创建时间 |

**工单ID链接规则（强制）**：所有输出中的工单ID（如CM26731791）必须格式化为可点击的Markdown链接：
`[CM26731791](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26731791)`
适用于：列表展示、Payload标题、审批结果汇总等所有出现工单号的地方。

**审批类型判断**：需要进入详情页才能确定审批类型。但如果工单状态为"处理中"（非"已创建"），通常说明发单审批已通过，当前等待的是后续阶段审批（如高峰期审批）。常见审批类型：
- **工单审批**（组织TL/组织T2）：发单审批阶段，状态通常为"已创建"
- **高峰期审批**（部署T2/组织T2）：Online阶段或执行检查阶段，状态通常为"处理中"，检查项名称为"高峰期审批"

当用户要求展示审批类型时，需进入详情页确认具体是哪种审批。如果用户未要求，可根据工单状态做粗略标注（"已创建"→工单审批，"处理中"→高峰期审批），但首次展示第1条详情时会自动确认。

**审批类型列**（必须展示，用户明确要求）：
- 进入第1条工单详情时，同时判断审批类型并记录
- 对于已知的高峰期审批工单（状态为"处理中"、在Online阶段），标注"高峰期审批（部署T2/组织T2）"
- 对于发单审批阶段的工单（状态为"已创建"），标注"工单审批（组织TL/研发复核等）"
- 审批类型信息来源于详情页的"人工审批"区域中当前待审批步骤的检查项名称

**审批类型列（重要）**：用户要求明确展示当前待审批的类型，帮助区分不同性质的审批：
- 工单审批（组织TL/T2）— 新建工单的发单审批阶段
- 高峰期审批（部署T2/组织T2）— 已通过发单审批，卡在 Online 阶段的封线期审批
- 其他类型如实标注

判断方法：查看详情页中当前「待审批」事件的人工审批区域，检查项名称即为审批类型（如"高峰期审批"、"研发复核"、"组织审批"等）。如果工单处于 Online1/Online2 等阶段且检查项为"高峰期审批"，则标注为高峰期审批。

注意：列表页无法直接看到审批类型，需要进入详情页才能确定。如果用户要求展示审批类型，需要逐个打开详情页获取信息。但如果之前已经查看过详情（如展示 payload 时），可以直接利用已获取的信息。

### Step 1.5: 展示工单的有效 Payload

列表展示完毕后，自动进入第1条工单的详情页，抓取「变更内容」区域并提取有效信息展示给用户，帮助用户快速判断是否同意。

**用户可能要求批量查看多条工单 Payload**（如"展示下2-4的工单Payload"），此时逐条打开详情页、提取、关闭，最后一次性展示所有结果。

**流程**：
1. 关闭列表 Tab 后，打开目标工单的详情页（`#/cm/wait/detail/CM_ID`）
2. delay 8 等待加载
3. 抓取 `document.body.innerText`，定位「变更内容:」区域
4. 提取有效 Payload 字段，以简洁格式展示（非原始 JSON）
5. 关闭详情 Tab
6. 如有多条需查看，重复 1-5

**展示原则**：
- 不展示原始大段 JSON，而是提取对用户有价值的关键字段
- **必须标明当前审批类型**：明确展示当前待审批步骤属于哪种类型，常见类型：
  - **发单审批**（工单审批）— 工单创建后的首次审批，通常是组织TL/T2审批
  - **高峰期审批** — 封线期间的部署放行审批，通常在 Online1/Online2 阶段，审批人为"部署T2"或"组织T2"
  - **执行检查** — 工单执行阶段的审批确认
  - 格式示例：`**#2 CM26718704 CD部署** — **高峰期审批**`
- 根据工单类型智能提取（举例）：
  - 机器申请：规格、数量、预算单元、网络区域、用途备注
  - 自助调数/SQL上线：数据库名、SQL内容摘要、申请人
  - EIP创建：数量、带宽、线路类型、用途
  - 个性化云服务-订单结算：产品名、订单号、金额、域名/资源详情
  - CD部署/虚机CD部署：服务名、镜像版本、部署集群、上线备注
  - RocketMQ相关：集群名、新旧节点IP、操作类型
  - 多云桶创建：桶名、地域、厂商
- 如果 JSON 内容被截断（`substring` 限制），展示已获取的部分即可，标注"(内容截断)"
- 如果变更内容字段是嵌套 JSON 字符串（`data` 字段为字符串化的 JSON），需提取内层关键信息
  - 虚机CD部署：服务/集群、代码地址、镜像版本、部署间隔、备注
- 如果 JSON 内容被截断（`substring` 限制），展示已获取的部分即可，标注"(内容截断)"
- 如果变更内容字段是嵌套 JSON 字符串（`data` 字段为字符串化的 JSON），需提取内层关键信息

**示例输出**：
```
**#2 CM26718704 CD部署** — **高峰期审批**
- 类型：镜像上线
- 服务：op/odin-cloud-manager
- 部署集群：k8s.devops.tx.bj6
- 镜像：product-v.1f58fbe98...
- 备注：完善机器工单AI补全接口并抽离AES加解密为公共模块
- 审批人：部署T2（nieanan, dongxiaocong）

**#3 CM26718650 Odin权限申请** — **发单审批（组织TL）**
- 申请人：wangxiujie
- 节点路径：ZUOYEBANG_docker_op
- 权限类型：部署权限
- 审批人：组织TL（nieanan）
```

### Step 1.8: [可选] 批量展示多条工单 Payload

用户可能要求查看多条工单的变更内容，如「展示2-4的工单payload」。此时逐个打开详情页获取并展示，流程与 Step 1.5 相同但覆盖多条。

展示时注意：
- 每条工单标注当前待审批的类型（工单审批/高峰期审批等）
- 如果用户明确要求标注审批类型，则在列表和 payload 展示中都要体现
- 批量查看 payload 不影响后续审批操作，纯信息展示

### Step 2: [可选] 查看工单详情

仅当用户要求查看特定工单详情时执行。

点击目标行的「详情」按钮进入详情页（在后台 Tab 中导航，不影响用户）：

**方法 A（推荐）：关闭当前后台 Tab，用完整 URL 打开详情页**
```
关闭当前后台 Tab → make new tab with URL:
https://op.zuoyebang.cc/static/odin/index.html#/cm/wait/detail/CM_TARGET_ID
```
注意：绝不能在已打开的 Tab 中执行 `location.href = '#/...'`，会导致 SPA 404 崩溃（见 Pitfall #18）。

**方法 B：在列表页点击"详情"按钮（不离开当前 Tab）**
```javascript
"var rows = document.querySelectorAll('tr'); for(var i=0;i<rows.length;i++){if(rows[i].innerText.indexOf('CM_TARGET_ID')>=0){var btns=rows[i].querySelectorAll('button'); for(var j=0;j<btns.length;j++){if(btns[j].innerText.trim()==='详情'){btns[j].click();break;}}break;}} String('clicked')"
```
点击后等 3-5 秒，页面会通过 Vue Router 内部跳转到详情页（这种方式安全，因为是框架自身的路由导航）。

详情页 URL 格式: `#/cm/wait/detail/CM_TARGET_ID` 或 `#/cm/order/detail/CM_TARGET_ID`（两者均可打开详情页并执行审批操作）

详情页关键信息：
- 管控单基本信息（ID、类型、发单人、创建时间、备注）
- 变更内容（JSON 格式）
- 审批流程状态（各级审批人及其审批状态）

### Step 3: 用户输入审批目标

等待用户指令，支持以下格式：

**按列表编号批量操作（推荐）**：
展示工单列表时，每条工单带有序号（1, 2, 3...）。用户可以直接用序号+动作的方式批量指定：
- `1拒绝 2同意` — 第1条拒绝，第2条同意
- `1同意 2同意 3拒绝` — 按编号逐个指定
- `全部同意` / `全部拒绝` — 列表中所有工单执行相同动作
- `1-3同意 4拒绝` — 范围+单个混合
- `1同意 备注:xxx` — 编号操作+自定义备注（备注对所有工单生效）

解析规则：
- 数字紧跟动作词（同意/拒绝/不处理），中间可有可无空格
- 多个操作用空格分隔
- 编号对应展示列表的序号（从1开始）
- 如果编号超出列表范围，跳过并提示
- "不处理N" 表示跳过该工单，结果中不展示

**按工单号操作**：
- `同意CM26661450` — 同意单个工单
- `拒绝CM26661450` — 拒绝单个工单
- `同意所有` — 同意列表中所有工单（逐个执行）
- `同意CM26661450 备注内容` — 同意并附带自定义备注
- `拒绝CM26661450 原因说明` — 拒绝并附带自定义备注

**审批备注规则**：
- 用户在指令中提供了备注内容时，使用用户输入的内容作为备注
- 用户未提供备注时，默认使用 `NieAn's Assistant` 作为备注（无需提醒用户输入）
- 备注通过确认弹窗中的 textarea 输入框填写
- 备注含单引号，在 JS 中用 `\x27` 转义（如 `'NieAn\\x27s Assistant'`）——已验证可靠

### Step 4: 执行审批

校验方法：在详情页中，检查「人工审批」区域的审批人名单是否包含当前登录用户名。注意审批人可能在"更多"中未完全展示，只要该区域文本包含用户名即可。对于非首审工单（如用户通过直接 URL 指定），用户可能出现在管理员审批等后续阶段的"更多"中，同样有权审批。

```javascript
// 在详情页查找"同意"按钮（仅限未disabled的）
"JSON.stringify(Array.from(document.querySelectorAll('button')).filter(function(b){return b.innerText.indexOf('同意')>=0}).map(function(b,i){return i+': text=['+b.innerText.trim()+'] disabled='+b.disabled}))"

// 点击"同意"
"var btns = Array.from(document.querySelectorAll('button')).filter(function(b){return b.innerText.trim()==='同意' && !b.disabled}); if(btns.length>0){btns[0].click(); String('clicked')}else{String('not found')}"

// 确认弹窗中填写备注并点击"确定"
// REMARK_TEXT 替换为用户自定义备注或默认值 "NieAn's Hermes"
"var dlg = document.querySelector('.el-dialog__wrapper:not([style*=none]), .el-message-box__wrapper:not([style*=none])'); if(dlg){var ta = dlg.querySelector('textarea'); if(ta){var nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set; nativeInputValueSetter.call(ta, 'REMARK_TEXT'); ta.dispatchEvent(new Event('input', {bubbles:true}));} var btns = dlg.querySelectorAll('button'); for(var i=0;i<btns.length;i++){if(btns[i].innerText.trim()==='确定'){btns[i].click(); break;}} String('confirmed')}else{String('no dialog')}"
```

拒绝操作同理，将"同意"替换为"拒绝"。

### Step 5: 验证结果

审批完成后，检查页面状态：
- 详情页中事件状态变为「已审批」表示成功
- 返回列表页确认工单已从待审批列表中移除

## 批量审批流程

对于「同意所有」操作：
1. 逐个进入每条工单详情
2. 确认登录用户在审批人列表中
3. 执行审批
4. 返回列表，处理下一条
5. 汇总展示结果

## 结果展示

审批完成后，汇总展示。严禁在动作后加括号补充操作状态（如"拒绝 (通过)"），因为"通过"与"拒绝"语义冲突会造成困惑。只写动作本身：
```
审批结果：
- [CM26715355](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26715355): 同意
- [CM26680547](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26680547): 跳过，登录用户不在审批人列表
- [CM26661450](https://op.zuoyebang.cc/static/odin/index.html#/cm/order/detail/CM26661450): 拒绝
```

**结束标志（强制）**：无论审批结果如何（有工单被审批、无待审批工单、出错），流程最终输出的最后一行必须是独立的「任务结束」四个字，作为明确的完成信号。

**用户说"都不处理"时** — 直接回复确认（如"好的，不处理。"）并输出"任务结束"，不要追问或建议其他操作。

## 操作原则

- **重复列表简化展示** — 如果列表中的工单与上次展示完全相同（用户在同一会话中多次"审批工单"），直接标注"与上次相同，无新增"并列出简表，不需要重新进入详情页展示Payload。只有出现新工单时才自动展示第1条新工单的详情。
- **页面来源验证（强制）**：获取工单列表数据时，必须验证当前执行 JS 的页面 URL 包含 `/cm/wait`（待我审批页面）。绝不能仅依赖 Tab 索引定位页面，因为用户可能手动切换/关闭/新增 Tab 导致索引变化。验证方法：在执行数据抓取 JS 前，先执行 `location.href` 检查返回的 URL 是否匹配预期页面。如果不匹配，必须停止操作并报告错误，不得使用错误页面的数据。
- **操作完关闭**：审批完成后关闭新开的 Tab
- **Python helper**: 见 `scripts/chrome_tab_helper.py`，提供 `open_background_tab()` / `execute_js_in_tab()` / `close_tab()` 等封装
- **简洁输出**：只展示用户需要的关键信息（单号/类型/描述/发单人/创建时间），不要冗长表格或重复分析

## 页面结构备忘

- 表格组件: vxe-table（非 el-table）
- 行选择器: `document.querySelectorAll('tr')`
- 操作按钮: 每行有三个 button —「工单」「详情」「展开」
- 「详情」按钮点击后导航到 `#/cm/wait/detail/{CM_ID}`
- 审批按钮在详情页的「人工审批」区域
- 确认弹窗使用 Element UI 的 el-dialog

## 验证过的成功链路（拒绝单个工单）

以下是 2026-05-27 验证通过的完整执行链路，可作为参考模板：

1. 开新 Tab 打开待审批列表（onlyFirstVerify=true）
2. delay 8 等待 SPA 数据加载
3. 验证 Tab URL 包含 `/cm/wait`
4. 抓取 `document.body.innerText.substring(0, 5000)` 获取工单列表
5. 关闭新 Tab，向用户展示工单列表
6. 用户确认操作后，开新 Tab 直接打开详情页 URL（`#/cm/wait/detail/CM_ID`）
7. delay 8 等待加载，验证 URL
8. 抓取详情页 innerText，确认 nieanan 在审批人列表中
9. 执行 JS 点击"拒绝"按钮（`btns[0].click()`）
10. delay 2 等待弹窗，填写备注（`NieAn's Assistant`）并点击"确定"
11. delay 2 验证页面显示"审批拒绝"
12. 关闭详情 Tab
13. 输出结果（只写 `CM_ID: 拒绝`，不加括号补充）

## 验证过的成功链路（批量混合操作）

以下是 2026-05-27 验证通过的批量审批链路（同意+拒绝混合）：

1. 获取列表并展示（同上步骤 1-5）
2. 用户指令示例：`同意2、3，拒绝4，不处理1。备注 NieAn's Assistant`
3. 逐个处理（跳过"不处理"的工单）：
   - 开新 Tab -> 详情页 -> 确认 nieanan 在审批人中 -> 点击"同意" -> delay 2 -> 弹窗填备注 -> 点击确定 -> delay 3 -> 验证审批通过 -> 关闭 Tab
   - 对"拒绝"的工单：同上但点击"拒绝"按钮，验证审批拒绝
4. 验证结果的检查 JS（通用）：检查 innerText 中 `审批通过` 表示同意成功，`审批拒绝` 表示拒绝成功，`待审批` 表示未生效需排查
5. 汇总输出结果

关键点：
- 新 Tab 保持 active 确保 SPA 数据加载，操作完直接关闭
- **备注中的单引号处理**：使用 heredoc 方式（`osascript <<'EOF'`）时，JS 字符串用单引号包裹，备注内容不能含单引号。两种方案：(1) 简化文本去掉撇号（如 `NieAn Hermes`）；(2) 用 `\\x27` 转义（如 `'NieAn\\x27s Assistant'`）——已验证可靠，备注会正确显示为 `NieAn's Assistant`。推荐方案2，保留原始文本含义
- 结果展示只写动作，不加括号说明

## Pitfalls

1. **onlyFirstVerify=true 为空但 all 有数据** — 说明当前用户不是首审人，工单在等其他人先审
2. **点击"详情"后仍在列表页** — 可能页面还在加载，等待 3-5 秒后重试
3. **"工单"按钮会打开新 tab** — 注意切换回正确的 tab，用 `set active tab index to N`
4. **审批人不匹配** — 登录用户不在审批人列表时，严禁执行审批操作。**但注意**：页面 innerText 中审批人列表末尾显示"更多"时，表示列表被截断，实际审批人可能更多。此时不能仅凭 innerText 中未出现用户名就断定不在审批人列表中。判断方法：(a) 如果页面上有可点击的"同意/拒绝"按钮且未 disabled，说明当前用户有审批权限，可以执行；(b) 如果用户明确告知自己在"更多"中，信任用户并执行审批
5. **批量审批时页面数据刷新** — 每审完一条回到列表时，列表内容可能变化，需重新定位
6. **JSON 变更内容解析** — 变更内容是嵌套 JSON 字符串，需要二次 parse 才能读取具体字段
7. **工单已关闭** — 检查页面是否显示「结束」或「关闭于 xxx」，已关闭的工单无法审批
7b. **前置步骤已拒绝但后续步骤仍待审批** — 一个工单可能有多个并行审批检查项（如"研发复核"和"资源审批"）。即使某个检查项已被拒绝，其他检查项可能仍显示"等待审批"并出现在待审批列表中。展示工单详情时应明确标注各步骤状态，帮助用户判断是否仍需审批该工单
8. **直接导航到详情页** — 可以用完整 URL `https://op.zuoyebang.cc/static/odin/index.html#/cm/wait/detail/{CM_ID}` 在新 Tab 中直接打开。绝不能在已有 Tab 中 set `location.href` 到 hash 路由（会导致 404，见 #18）
9. **用户指定非首审工单 URL** — 用户可能直接给出工单详情 URL 要求审批，此时跳过列表获取步骤，直接打开详情页验证审批人并执行。不要因为工单不在 onlyFirstVerify=true 列表中就拒绝操作。
9. **登录用户名提取** — 页面显示「你好 xxx」，用正则 `/你好 (\\w+)/` 提取；osascript 中 `\\\\w` 需双重转义
10. **页面404后恢复** — 如果 hash 路由错误导致 404，`location.reload()` 和重新 set URL 都无法恢复（SPA 路由状态已损坏）。唯一办法是关闭该 Tab 并 `make new tab` 用完整 URL 重新打开
11. **`execute javascript "..." in tab N` 语法不工作，但 `tell tab N ... execute javascript` 可以** — `execute javascript "code" in tab N of front window` 会报 -1723 语法错误。正确写法是 `tell tab N of front window` 块内调用 `execute javascript "code"`。这样无需切换 active tab，完全不影响焦点。
12. **嵌套 tell front window** — `tell tab N of front window` 块内直接调用 `execute javascript` 即可，无需担心嵌套问题
13. **用户正在看的 Tab 不会被切走** — 使用 `tell tab N` 块语法执行 JS，不会切换 active tab，用户完全无感知
14. **操作前先清理残留 Tab** — 如果之前的操作异常退出未关闭后台 Tab，新操作前应检查并清理（通过 URL 匹配 odin 相关的重复 Tab）
15. **首审为空时直接结束** — onlyFirstVerify=true 返回 0 条时，直接告知用户"当前没有需要审批的工单"并关闭 Tab，不要自动切换到 all 查询
    - **判断"0条"不能只看分页组件** — 分页组件文本可能不可靠（如页面未完全渲染）。必须同时检查表格 body 是否有 `<tr>` 数据行。如果 `document.body.innerText` 中能匹配到 `CM\d+` 工单号，则说明有数据，不能报"0条"。正确的判断方法是抓取页面文本后用正则检查是否包含 CM 开头的工单号。
16. **Tab 索引不可信（严重）** — 绝对不能依赖 Tab 索引来确定目标页面。用户随时可能切换、关闭、新开 Tab 导致索引偏移。必须在每次执行 JS 前通过 `location.href` 验证当前页面 URL 包含预期路径（如 `/cm/wait`）。如果 URL 不匹配，立即终止并报告，不得使用错误页面的数据进行后续操作（如展示工单列表或执行审批）。错误页面的数据可能来自"我的管控单"等其他页面，展示为"待审批"会误导用户。
17. **`make new tab` 返回的 tabCount 可能立即失效** — `make new tab` 后获取 `count of tabs` 作为新 Tab 索引，但如果用户同时关闭了某个 Tab，该索引就会越界报 -1719 错误。恢复方法：重新执行 `count of tabs` 获取最新数量，然后遍历所有 Tab 的 URL 找到包含目标路径（如 `odin`）的那个 Tab 索引，再对该 Tab 执行 JS。不要盲目重试同一个索引。
18. **绝不能用 JS 修改 hash 做 SPA 内部导航（严重）** — 在后台 Tab 中执行 `location.hash = '#/cm/mine'` 或 `location.href = '#/...'` 会导致 SPA 路由崩溃显示 404（"404 page not found 返回上一页"），且 `location.reload()` 或重新 set URL 都无法恢复，只能关闭 Tab 重开。正确做法：如果需要刷新数据或切换视图，关闭当前后台 Tab 并 `make new tab` 用完整 URL 重新打开。永远不要在 Odin 后台 Tab 里执行 hash 路由修改。
19. **不要尝试 hook 网络请求找 API** — Odin 前端的 axios 实例在初始化时闭包引用了原始 XMLHttpRequest/fetch，后续 monkey-patch `XMLHttpRequest.prototype.open`、`window.fetch` 或用 `performance.getEntriesByType("resource")` 都无法捕获数据请求。唯一可靠的数据获取方法是页面渲染完成后读取 `document.body.innerText`。API 网关地址是 `cgw.op.zuoyebang.cc`，但无法通过直接调用获取工单列表（接口路径未知且需要特定 headers/cookies）。
20. **用户说"拒绝"但列表确实为空时** — 如果用户在回复历史消息时说"拒绝"，可能指的是之前看到但现在已被处理的工单，或者工单已在其他地方被审批。直接告知"当前0条"并询问具体工单号即可，不要反复尝试各种技术手段去"找到"不存在的工单。
21. **页面加载后优先用 innerText 全文判断** — 页面加载完成后，直接抓取 `document.body.innerText.substring(0, 5000)` 的全文。从全文中提取工单信息（正则匹配 CM 号、表格行数据）。不要分多次 JS 调用分别获取分页数和列表内容——单次全文抓取更可靠，避免页面状态变化导致前后不一致。
22. **osascript -e 引号地狱（确认弹窗 JS）** — 确认弹窗的 JS 代码同时包含单引号（JS 字符串）和双引号（osascript 字符串边界），用 `osascript -e '...'` 传递时 shell 层面无法正确转义。**正确做法**：始终使用 heredoc `osascript <<'EOF' ... EOF` 传递确认弹窗相关的 AppleScript，JS 内部用单引号做字符串。备注中的单引号用 `\x27` 转义（如 `'NieAn\\x27s Assistant'`），已验证可靠。
23. **AppleScript linefeed 拼接输出格式混乱** — 在 AppleScript 中用 `linefeed` 拼接多行字符串时，输出到 osascript stdout 后换行符可能丢失或与前一行粘连。如果需要遍历 Tab 获取索引+URL 的映射，改用明确的分隔符（如 `" :: "`）并在外层用 Python/shell 解析，或者直接用单次 JS 在页面内完成所有逻辑。
24. **后台 Tab SPA 数据不加载（严重）** — `make new tab` 后立即切走或关闭新 Tab，会导致新 Tab 处于非活跃状态，Odin SPA 的异步数据请求不会发出（浏览器对非活跃 Tab 的网络请求做了节流/延迟）。结果是页面框架渲染了但表格数据为空（显示"暂无数据 共0条"）。**正确做法**：`make new tab` 后让新 Tab 保持 active 状态等待数据加载完成（7-10 秒），数据抓取完毕后关闭新 Tab。模板：
    ```applescript
    tell application "Google Chrome"
        tell front window
            make new tab with properties {URL:"TARGET_URL"}
            set tabCount to count of tabs
        end tell
    end tell
    delay 8  -- 等SPA数据加载
    -- 抓取数据...
    tell application "Google Chrome"
        tell front window
            close tab tabCount
        end tell
    end tell
    ```