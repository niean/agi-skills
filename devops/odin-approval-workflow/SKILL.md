---
name: odin-approval-workflow
description: |
  Approve/reject tickets (管控单) on Odin ops platform via Chrome browser automation.
  Handles listing pending approvals, viewing details, and executing approval actions
  with safety checks.
version: 1.0.0
platforms: [macos]
metadata:
  hermes:
    tags: [odin, approval, workflow, ops, chrome]
    category: devops
    related_skills: [chrome-applescript-automation]
---

# Odin 管控单审批工作流

通过 Chrome AppleScript 自动化操作 Odin 运维管理平台的工单审批流程。

**前置依赖**: `chrome-applescript-automation` skill（Screen Recording + Accessibility + Chrome JS from Apple Events）

**重要**: 所有 Chrome 操作必须在 osascript 开头用 System Events 记录当前前台 App（`set frontApp to name of first application process whose frontmost is true`），结尾 `tell application frontApp to activate` 切回，防止 Chrome 抢焦点干扰用户。

## 触发条件

用户要求审批工单、查看待审批列表、同意/拒绝管控单时加载此 skill。

## 安全约束（强制）

**只有当前登录账号出现在工单审批人列表中时，才能执行审批动作（同意或拒绝）。**
审批前必须：
1. 获取当前登录用户：从页面提取 `你好 xxx` 中的用户名
2. 进入工单详情后，确认审批人列表包含该用户名
3. 不匹配则拒绝执行，告知用户原因

## 工作流步骤

### Step 1: 展示待审批工单列表

```python
# 导航到待审批页面
# onlyFirstVerify=true: 仅显示需要我首次审批的（推荐首选）
# onlyFirstVerify=all: 显示所有待审批的（包括非首审）
URL = "https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true"
```

提取登录用户：
```javascript
String((document.body.innerText.match(/你好 (\w+)/) || [])[1] || 'unknown')
```

提取表格数据（页面使用 Element UI 表格）：
```javascript
String(document.body.innerText.substring(0, 3000))
```

解析内容，以表格形式展示给用户：
| 单号 | 类型 | 描述 | 状态 | 发单人 | 创建时间 |

获取总条数：
```javascript
String(document.querySelector('.el-pagination') ? document.querySelector('.el-pagination').innerText : '0 条')
```

### Step 2: [可选] 展示特定工单详情

仅在用户要求查看详情时执行。点击目标行的"详情"按钮：

```javascript
// 在列表页中，点击目标工单行的"详情"按钮
var rows = document.querySelectorAll('tr');
for(var i=0; i<rows.length; i++) {
    if(rows[i].innerText.indexOf('CM_TARGET_ID') >= 0) {
        var btns = rows[i].querySelectorAll('button');
        for(var j=0; j<btns.length; j++) {
            if(btns[j].innerText.trim() === '详情') {
                btns[j].click(); break;
            }
        }
        break;
    }
}
```

详情页会在当前 tab 内展开（不会新开 tab），展示：
- 管控单基本信息（ID、类型、发单人、创建时间、备注）
- 整体流程（发单审批 → 执行检查 → 结束）
- 管控事件（事件信息、变更内容）
- 人工审批（审批人列表、审批状态）

### Step 3: 用户输入审批目标

等待用户指令，支持格式：
- `同意所有` / `拒绝所有`
- `同意CM26680547` / `拒绝CM26680547`
- `同意CM26680547,CM26680548` （批量）

### Step 4: 执行审批

对每个目标工单：

1. **进入详情页**（如果不在详情页）— 点击列表中该行的"详情"按钮
2. **校验审批权限** — 确认登录用户在审批人列表中
3. **查找审批按钮**：
   ```javascript
   // 找"同意"按钮（未禁用的）
   JSON.stringify(Array.from(document.querySelectorAll('button')).filter(function(b){
       return b.innerText.trim()==='同意' && !b.disabled
   }).length + ' available')
   ```
4. **点击审批按钮**：
   ```javascript
   var btns = Array.from(document.querySelectorAll('button')).filter(function(b){
       return b.innerText.trim()==='同意' && !b.disabled
   });
   if(btns.length>0){btns[0].click(); String('clicked')}else{String('not found')}
   ```
5. **确认弹窗** — 等待弹窗出现后点击"确定"：
   ```javascript
   var dlg = document.querySelector('.el-dialog__wrapper:not([style*=none]), .el-message-box__wrapper:not([style*=none])');
   if(dlg){
       var btns = dlg.querySelectorAll('button');
       for(var i=0;i<btns.length;i++){
           if(btns[i].innerText.trim()==='确定'){btns[i].click(); break;}
       }
       String('confirmed')
   } else { String('no dialog') }
   ```
6. **验证结果** — 确认状态变为"已审批"
7. **返回列表** — 如果还有下一个工单要审批，返回列表页继续

### 批量审批（"同意所有"）

循环处理列表中所有工单：
1. 从列表页开始
2. 对第一行点击"详情" → 校验权限 → 审批 → 确认
3. 页面自动回到列表（或手动导航回列表）
4. 对下一行重复
5. 注意：每审批一个后列表会减少一行，重新获取列表

## 结果展示

审批完成后，汇总展示：
```
审批结果：
- CM26715355: 同意 ✓
- CM26680547: 同意 ✓（登录用户不在审批人列表，跳过）
- CM26661450: 同意 ✓
```

## Pitfalls

1. **详情页打开方式** — 点击"详情"按钮后页面在当前 tab 内展开（非新 tab），URL hash 不变，通过 `document.body.innerText` 检测是否进入了详情（包含"管控单详情"字样）
2. **SPA 导航后需等待** — 每次导航后 sleep 3-5 秒等待 Vue 渲染
3. **"工单"和"详情"是两个独立按钮** — 每行操作列有3个按钮：`工单`、`详情`、`展开`，要点击的是"详情"
4. **确认弹窗** — 点击"同意"后会弹出确认框（含备注输入），必须再点"确定"才生效
5. **onlyFirstVerify 参数** — `true` 只显示需要我首审的，`all` 显示所有轮到我审的（包括非首审）
6. **404 问题** — 不要尝试手动拼接详情页 URL（如 `#/cm/detail?id=xxx`），这会 404。必须从列表页点击"详情"进入
7. **审批人列表格式** — 页面显示格式如 `SRE管理员: dengruilong,nieanan`，用逗号分隔，检查时需要精确匹配用户名
