---
name: odin-order-approval
description: |
  Odin 管控单审批流程 — 通过 Chrome AppleScript 自动化查看待审批工单列表、
  查看工单详情、执行审批（同意/拒绝）。需配合 chrome-applescript-automation skill 使用。
version: 1.0.0
platforms: [macos]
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
关键词：审批工单、待审批、管控单、同意、拒绝、CM开头的工单号。

## 前置条件

- Chrome 已登录 Odin 平台（op.zuoyebang.cc）
- Chrome 已开启「允许 Apple 事件中的 JavaScript」
- macOS 已授予 Screen Recording + Accessibility 权限
- 操作 Chrome 时不要 activate，保持后台执行（用户偏好，见 Memory）
- 依赖 skill: chrome-applescript-automation

## 流程步骤

### Step 1: 展示待审批工单列表

在后台 Tab 中打开待审批页面，获取工单列表并展示给用户。不影响用户当前浏览的页面。

**页面地址**: `https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true`

- `onlyFirstVerify=true` — 仅显示需要我作为首审的工单
- `onlyFirstVerify=all` — 显示所有待我审批的工单（含非首审）

```applescript
-- 新开后台 Tab（make new tab 会切走 active，立即切回）
tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        make new tab with properties {URL:"https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true"}
        set active tab index to origIdx
        set tabCount to count of tabs
    end tell
end tell

delay 5  -- 等 SPA 加载

-- 直接对后台 Tab 执行 JS（不切换 active tab，零焦点影响）
tell application "Google Chrome"
    tell front window
        tell tab tabCount
            set jsResult to execute javascript "..."
        end tell
    end tell
end tell

-- 操作完关闭后台 Tab
tell application "Google Chrome"
    tell front window
        close tab tabCount
    end tell
end tell
```

```javascript
// 获取登录用户
"String((document.body.innerText.match(/你好 (\\w+)/) || [])[1] || 'unknown')"

// 获取工单总数
"String(document.querySelector('.el-pagination') ? document.querySelector('.el-pagination').innerText : '0 条')"

// 获取页面文本内容（包含工单列表）
"String(document.body.innerText.substring(0, 4000))"
```

展示格式：
| 单号 | 类型 | 描述 | 状态 | 发单人 | 创建时间 |

### Step 2: [可选] 查看工单详情

仅当用户要求查看特定工单详情时执行。

点击目标行的「详情」按钮进入详情页（在后台 Tab 中导航，不影响用户）：

```javascript
// 在后台 Tab 中导航到详情页
"location.href = '#/cm/wait/detail/CM_TARGET_ID'; String('navigated')"

// 或找到目标行并点击"详情"
"var rows = document.querySelectorAll('tr'); for(var i=0;i<rows.length;i++){if(rows[i].innerText.indexOf('CM_TARGET_ID')>=0){var btns=rows[i].querySelectorAll('button'); for(var j=0;j<btns.length;j++){if(btns[j].innerText.trim()==='详情'){btns[j].click();break;}}break;}} String('clicked')"
```

详情页 URL 格式: `#/cm/wait/detail/CM_TARGET_ID`

详情页关键信息：
- 管控单基本信息（ID、类型、发单人、创建时间、备注）
- 变更内容（JSON 格式）
- 审批流程状态（各级审批人及其审批状态）

### Step 3: 用户输入审批目标

等待用户指令，支持格式：
- `同意CM26661450` — 同意单个工单
- `拒绝CM26661450` — 拒绝单个工单
- `同意所有` — 同意列表中所有工单（逐个执行）

### Step 4: 执行审批

**安全约束（强制）**:
1. 审批前必须确认当前登录账号在工单的审批人列表中。若不在，拒绝执行并告知用户。
2. 单步审批原则：一个工单中可能有多个审批步骤（如发单审批、执行检查、高峰期审批等），每次只执行一个步骤的审批。当前步骤审批完成后，若出现下一个待审批步骤，必须重新向用户展示并等待用户确认，不得自动连续审批多个步骤。

校验方法：在详情页中，检查「人工审批」区域的审批人名单是否包含当前登录用户名。

```javascript
// 在详情页查找"同意"按钮（仅限未disabled的）
"JSON.stringify(Array.from(document.querySelectorAll('button')).filter(function(b){return b.innerText.indexOf('同意')>=0}).map(function(b,i){return i+': text=['+b.innerText.trim()+'] disabled='+b.disabled}))"

// 点击"同意"
"var btns = Array.from(document.querySelectorAll('button')).filter(function(b){return b.innerText.trim()==='同意' && !b.disabled}); if(btns.length>0){btns[0].click(); String('clicked')}else{String('not found')}"

// 确认弹窗中点击"确定"
"var dlg = document.querySelector('.el-dialog__wrapper:not([style*=none]), .el-message-box__wrapper:not([style*=none])'); if(dlg){var btns = dlg.querySelectorAll('button'); for(var i=0;i<btns.length;i++){if(btns[i].innerText.trim()==='确定'){btns[i].click(); break;}} String('confirmed')}else{String('no dialog')}"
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

审批完成后，汇总展示：
```
审批结果：
- CM26715355: 同意 (通过)
- CM26680547: 跳过 (登录用户不在审批人列表)
- CM26661450: 同意 (通过)
```

**结束标志（强制）**：无论审批结果如何（有工单被审批、无待审批工单、出错），流程最终输出的最后一行必须是独立的「任务结束」四个字，作为明确的完成信号。

## 操作原则

- **不抢 GUI 焦点（强制）**：操作 Chrome 时绝不能切换 active tab index（这会导致 Chrome 获取系统焦点）。正确方案是用 `tell tab N of front window` 直接对目标 tab 执行 JS，无需切换 active tab。唯一允许的 `set active tab index` 是在 `make new tab` 后立即切回原 tab（因为 make new tab 会自动切过去）。模板：
  ```applescript
  -- 开后台 Tab（make new tab 会切到新 tab，需立即切回）
  tell application "Google Chrome"
      tell front window
          set origIdx to active tab index
          make new tab with properties {URL:"TARGET_URL"}
          set active tab index to origIdx
          set tabCount to count of tabs
      end tell
  end tell

  delay 5  -- 等待页面加载

  -- 对后台 Tab 执行 JS（不切换 active tab，零焦点影响）
  tell application "Google Chrome"
      tell front window
          tell tab tabCount
              set jsResult to execute javascript "..."
          end tell
      end tell
  end tell

  -- 关闭后台 Tab
  tell application "Google Chrome"
      tell front window
          close tab tabCount
      end tell
  end tell
  ```
- **页面来源验证（强制）**：获取工单列表数据时，必须验证当前执行 JS 的页面 URL 包含 `/cm/wait`（待我审批页面）。绝不能仅依赖 Tab 索引定位页面，因为用户可能手动切换/关闭/新增 Tab 导致索引变化。验证方法：在执行数据抓取 JS 前，先执行 `location.href` 检查返回的 URL 是否匹配预期页面。如果不匹配，必须停止操作并报告错误，不得使用错误页面的数据。
- **不影响用户 Tab**：新开后台 Tab 操作，临时切换 active tab 执行 JS 再切回（`in targetTab` 语法不工作）
- **操作完关闭**：审批完成后关闭后台 Tab，恢复用户原始状态
- **Python helper**: 见 `scripts/chrome_tab_helper.py`，提供 `open_background_tab()` / `execute_js_in_tab()` / `close_tab()` 等封装
- **简洁输出**：只展示用户需要的关键信息（单号/类型/描述/发单人/创建时间），不要冗长表格或重复分析

## 页面结构备忘

- 表格组件: vxe-table（非 el-table）
- 行选择器: `document.querySelectorAll('tr')`
- 操作按钮: 每行有三个 button —「工单」「详情」「展开」
- 「详情」按钮点击后导航到 `#/cm/wait/detail/{CM_ID}`
- 审批按钮在详情页的「人工审批」区域
- 确认弹窗使用 Element UI 的 el-dialog

## Pitfalls

1. **onlyFirstVerify=true 为空但 all 有数据** — 说明当前用户不是首审人，工单在等其他人先审
2. **点击"详情"后仍在列表页** — 可能页面还在加载，等待 3-5 秒后重试
3. **"工单"按钮会打开新 tab** — 注意切换回正确的 tab，用 `set active tab index to N`
4. **审批人不匹配** — 登录用户不在审批人列表时，严禁执行审批操作
5. **批量审批时页面数据刷新** — 每审完一条回到列表时，列表内容可能变化，需重新定位
6. **JSON 变更内容解析** — 变更内容是嵌套 JSON 字符串，需要二次 parse 才能读取具体字段
7. **工单已关闭** — 检查页面是否显示「结束」或「关闭于 xxx」，已关闭的工单无法审批
8. **直接导航到详情页** — 可以用 URL `#/cm/wait/detail/{CM_ID}` 直接跳转，无需从列表点击
9. **登录用户名提取** — 页面显示「你好 xxx」，用正则 `/你好 (\\w+)/` 提取；osascript 中 `\\\\w` 需双重转义
10. **页面404后恢复** — 如果 hash 路由错误导致 404，reload 或重新 set URL 即可恢复
11. **`execute javascript "..." in tab N` 语法不工作，但 `tell tab N ... execute javascript` 可以** — `execute javascript "code" in tab N of front window` 会报 -1723 语法错误。正确写法是 `tell tab N of front window` 块内调用 `execute javascript "code"`。这样无需切换 active tab，完全不影响焦点。
12. **嵌套 tell front window** — `tell tab N of front window` 块内直接调用 `execute javascript` 即可，无需担心嵌套问题
13. **用户正在看的 Tab 不会被切走** — 使用 `tell tab N` 块语法执行 JS，不会切换 active tab，用户完全无感知
14. **操作前先清理残留 Tab** — 如果之前的操作异常退出未关闭后台 Tab，新操作前应检查并清理（通过 URL 匹配 odin 相关的重复 Tab）
15. **首审为空时直接结束** — onlyFirstVerify=true 返回 0 条时，直接告知用户"当前没有需要审批的工单"并关闭 Tab，不要自动切换到 all 查询
16. **Tab 索引不可信（严重）** — 绝对不能依赖 Tab 索引来确定目标页面。用户随时可能切换、关闭、新开 Tab 导致索引偏移。必须在每次执行 JS 前通过 `location.href` 验证当前页面 URL 包含预期路径（如 `/cm/wait`）。如果 URL 不匹配，立即终止并报告，不得使用错误页面的数据进行后续操作（如展示工单列表或执行审批）。错误页面的数据可能来自"我的管控单"等其他页面，展示为"待审批"会误导用户。