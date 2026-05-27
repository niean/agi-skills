---
name: chrome-applescript-automation
description: |
  Control Google Chrome on macOS via AppleScript — tab management, JavaScript execution,
  DOM interaction, form filling, button clicking, and screenshots. No browser extensions
  or CDP required, just AppleScript + Screen Recording permission.
version: 1.1.0
platforms: [macos]
metadata:
  hermes:
    tags: [chrome, applescript, browser-automation, macos]
    category: apple
    related_skills: [macos-computer-use]
---

# Chrome AppleScript Automation

Drive Google Chrome on macOS using AppleScript for tab management and JavaScript execution
for DOM interaction. Lightweight alternative to Puppeteer/Playwright when operating on the
user's live browser session with login state.

## Prerequisites

1. **Screen Recording permission** — System Settings > Privacy & Security > Screen Recording
   - Add: `~/.hermes/hermes-agent/.venv/bin/python`
   - Open settings panel: `open 'x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'`
   - Does NOT require process restart on this Mac (takes effect immediately)

2. **Accessibility permission** — System Settings > Privacy & Security > Accessibility
   - Same Python binary as above
   - Open settings panel: `open 'x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility'`
   - Required for System Events (menu clicks, window info)

3. **Chrome JS from Apple Events** — In Chrome menu:
   - 显示(View) > 开发者(Developer) > 允许 Apple 事件中的 JavaScript
   - Can be enabled programmatically via System Events menu click (see below)
   - This is a per-Chrome-installation setting, persists across restarts

## Background Operation (Important)

**Never use `activate` or bring Chrome to the foreground.** All AppleScript commands
(`tell application "Google Chrome"`, `execute javascript`, tab management) work entirely
in the background without stealing focus. The user continues working undisturbed.

Exception: Only use `activate` + System Events when you must interact with Chrome's
native menus (e.g., enabling "Allow JavaScript from Apple Events") — this is a one-time
setup, not part of normal operation.

## Tab Management

### Open new tab with URL (不切换当前 Tab，不抢焦点)
```bash
# 新开后台 tab，不影响用户当前浏览的页面
# make new tab 会自动切到新 tab，需立即切回原 tab
# 后续用 tell tab N 语法执行 JS，无需再切换 active tab
osascript -e '
tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        make new tab with properties {URL:"https://example.com"}
        set active tab index to origIdx
        set tabCount to count of tabs
    end tell
end tell
return tabCount'
### Important: return value must be a string
- Simple expressions work: `"document.title"`
- For complex queries, wrap in `JSON.stringify(...)` or ensure String return
- Multi-line JS with `\n` in the result causes "missing value" — use JSON.stringify for arrays/objects
- If you get "missing value", the JS returned undefined/null — always ensure a string return

**注意**: 必须拆成三个独立的 `tell` 块。嵌套 `tell front window` 会报错
"不能获得 window 1 of window 1"（-1728）。切换速度很快（<0.5s），用户不会察觉。

```bash
# 错误方式 — 返回空值，勿用！
# set result to execute javascript "..." in targetTab
# set result to execute javascript "..." in tab 4 of front window
```

### 操作完关闭后台 Tab
```bash
osascript -e '
tell application "Google Chrome"
    tell front window
        close last tab
    end tell
end tell'
```

### List all tabs
```bash
osascript -e '
tell application "Google Chrome"
    set tabInfo to ""
    tell front window
        set tabCount to count of tabs
        repeat with i from 1 to tabCount
            set tabInfo to tabInfo & i & ": " & title of tab i & " | " & URL of tab i & "\n"
        end repeat
    end tell
    return tabInfo
end tell'
```

### Switch to specific tab
```bash
osascript -e '
tell application "Google Chrome"
    tell front window
        set active tab index to 1
    end tell
end tell'
```

### Get current page title
```bash
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        return title
    end tell
end tell'
```

## JavaScript Execution

### Basic pattern
```bash
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set result to execute javascript "document.title"
        return result
    end tell
end tell'
```

### Important: return value must be a string
- Simple expressions work: `"document.title"`
- For complex queries, wrap in `JSON.stringify(...)` or ensure String return
- Multi-line JS with `\n` in the result causes "missing value" — use JSON.stringify for arrays/objects
- If you get "missing value", the JS returned undefined/null — always ensure a string return
### 在后台 Tab 中执行 JS（零焦点切换）

使用 `tell tab N of front window` 块语法可以直接对非 active tab 执行 JS，**无需切换 active tab index**，完全不影响用户焦点：

```bash
# 正确方式：tell tab N 块语法，零焦点影响
osascript -e '
tell application "Google Chrome"
    tell front window
        tell tab 3
            set jsResult to execute javascript "document.title"
        end tell
    end tell
end tell
return jsResult'
```

**注意**: `execute javascript "..." in tab N of front window` 语法会报 -1723 错误，这是 AppleScript 语法限制。但 `tell tab N ... execute javascript "..."` 完全正常工作。

```bash
# 错误方式 — -1723 语法错误，勿用！
# set result to execute javascript "..." in tab 3 of front window
```

### Set input value and trigger events (Vue/React compatible)
```bash
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set result to execute javascript "var el = document.querySelector(\"textarea.el-textarea__inner\"); el.focus(); el.value = \"Hello World\"; el.dispatchEvent(new Event(\"input\", {bubbles: true})); el.dispatchEvent(new Event(\"change\", {bubbles: true})); \"done\""
        return result
    end tell
end tell'
```

### Click a button
```bash
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set result to execute javascript "document.querySelector(\".send-btn\").click(); \"clicked\""
        return result
    end tell
end tell'
```

## Screenshots

```bash
screencapture -x /tmp/hermes/cache/screenshot.png
```

## Enable "Allow JavaScript from Apple Events" programmatically

When the Chrome setting is not enabled, use System Events to click the menu:

```bash
osascript -e '
tell application "Google Chrome" to activate
delay 0.5
tell application "System Events"
    tell process "Google Chrome"
        click menu bar item "显示" of menu bar 1
        delay 0.3
        click menu item "开发者" of menu "显示" of menu bar item "显示" of menu bar 1
        delay 0.3
        click menu item "允许 Apple 事件中的 JavaScript" of menu "开发者" of menu item "开发者" of menu "显示" of menu bar item "显示" of menu bar 1
    end tell
end tell'
```

Note: Menu names depend on Chrome's language. Above is for Chinese (简体中文).
English equivalent: View > Developer > Allow JavaScript from Apple Events.

## Pitfalls

1. **"missing value" from JS** — The JavaScript returned undefined. Always ensure a string is returned. Use `String(...)` or `JSON.stringify(...)`.
2. **"通过 AppleScript 执行 JavaScript 的功能已关闭"** — Need to enable "Allow JavaScript from Apple Events" in Chrome Developer menu.
3. **"osascript 不允许辅助访问"** — Need Accessibility permission for the Python process.
4. **"could not create image from display"** — Need Screen Recording permission.
5. **Vue/React reactivity** — Setting `.value` alone won't trigger framework updates. Must dispatch `input` and `change` events with `{bubbles: true}`.
6. **Chrome remote debugging port** — On macOS, `--remote-debugging-port=9222` requires `--user-data-dir` to be set to a non-default directory. Without it, Chrome silently ignores the flag.
7. **Escaping quotes in osascript** — Use `\"` inside the JS string passed to osascript, or use `subprocess.run` with the script as a list argument in Python.
8. **Multi-line JS returning "missing value"** — Complex JS with newlines or intermediate variables often returns undefined. Break into simple single-expression calls or wrap everything in an IIFE that returns a string.
9. **Active tab context after navigation** — After `set URL to ...`, wait 3-5 seconds before executing JS. SPA hash-route changes may re-render the page asynchronously.
10. **Tab confusion** — Always verify which tab is active with `tell active tab ... return title` before executing JS. Operations like clicking buttons can open new tabs unexpectedly.
11. **vxe-table vs el-table** — Some pages use vxe-table (rows via `tr` selector) not el-table (`el-table__row`). Check the actual DOM structure before querying.
12. **Chrome 抢焦点** — `make new tab` 会让 Chrome 获取焦点（因为它内部切换了 active tab）。解决方案：`make new tab` 后立即 `set active tab index to origIdx` 切回。后续所有 JS 执行用 `tell tab N` 块语法，无需再切换 active tab，完全不影响系统焦点。不再需要记录/恢复前台应用。

## Navigate current tab to new URL

```bash
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set URL to "https://example.com/new-page"
    end tell
end tell'
```

## Read page content (scraping)

For Element UI / Vue-based pages, common patterns:
```bash
# Get table data
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set result to execute javascript "String(document.querySelector(\".app-main\").innerText.substring(0, 2000))"
        return result
    end tell
end tell'

# Get pagination info
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set result to execute javascript "String(document.querySelector(\".el-pagination\") ? document.querySelector(\".el-pagination\").innerText : \"no pagination\")"
        return result
    end tell
end tell'
```

## Navigating SPA Pages (Hash Router)

For Vue/React single-page apps with hash routing, change URL by setting the tab's URL property:

```bash
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        set URL to "https://example.com/app#/new/route"
    end tell
end tell'
```

Or use JS navigation:
```bash
execute javascript "location.href = 'https://example.com/app#/new/route'"
```

After navigation, always wait 3-5 seconds for SPA content to render before querying DOM.

## Interacting with Element UI Tables

Element UI tables may split columns into separate DOM sections (fixed-left, main body, fixed-right).
If `document.querySelectorAll('.el-table__row')` returns empty, try:
- Check if it's an `el-descriptions` table (detail view)
- Look for table rows via generic `tr` or `[class*=table]`
- Use TreeWalker to find text nodes: `document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)`

### Clicking action buttons in a table row
```javascript
// Pattern: find row by text content, then click button by text
var rows = document.querySelectorAll('tr, .el-table__row');
for(var i=0; i<rows.length; i++) {
    if(rows[i].innerText.indexOf('TARGET_ID') >= 0) {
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

## Handling Confirmation Dialogs (Element UI)

After clicking an action button, a dialog often appears. Detect and confirm:

```javascript
// Detect dialog
var dlg = document.querySelector('.el-dialog__wrapper:not([style*=none]), .el-message-box__wrapper:not([style*=none])');
// Read dialog content
dlg.innerText;
// Click confirm button
var btns = dlg.querySelectorAll('button');
for(var i=0; i<btns.length; i++) {
    if(btns[i].innerText.trim() === '确定') { btns[i].click(); break; }
}
```

## Approval Workflow Pattern

Typical steps for approving a ticket in an Element UI management platform:

1. Navigate to list page
2. Find target row by ID text
3. Click "详情" or "展开" button in that row
4. On detail page, find "同意" button: `document.querySelectorAll('button').filter(b => b.innerText.trim() === '同意')`
5. Click "同意" — a confirmation dialog appears
6. Click "确定" in the dialog
7. Verify status changed (e.g. "待审批" → "已审批")

## Workflow Pattern (Python)

```python
import subprocess

def chrome_js(js_code):
    """Execute JavaScript in Chrome's active tab, return string result."""
    r = subprocess.run(['osascript', '-e', f'''
tell application "Google Chrome"
    tell active tab of front window
        set result to execute javascript "{js_code}"
        return result
    end tell
end tell'''], capture_output=True, text=True, timeout=10)
    return r.stdout.strip()

# Example usage
title = chrome_js("document.title")
chrome_js('document.querySelector("textarea").value = "text"; "ok"')
chrome_js('document.querySelector(".send-btn").click(); "sent"')
```

## Typical interaction flow

1. Open URL (new tab or navigate current tab)
2. Wait for page load (`time.sleep(3-5)` for SPA)
3. Query DOM to find elements: `JSON.stringify(Array.from(...).map(...))`
4. Interact: set values, dispatch events, click buttons
5. Screenshot to verify: `screencapture -x /tmp/hermes/cache/result.png`

## User preference & approach rules

1. **Do NOT over-engineer.** The working stack is: AppleScript tab management + `execute javascript` + `screencapture`. Use it directly.
2. **Never attempt CDP/Puppeteer/Playwright/headless Chrome** when the goal is to interact with the user's live logged-in browser. Those approaches lose session cookies and waste time.
3. **Never attempt `--remote-debugging-port`** on an existing Chrome instance — macOS Chrome requires a non-default `--user-data-dir` for this to work, making it useless for accessing the user's session.
4. When permissions are missing (Screen Recording, Accessibility, JS from Apple Events), open the relevant settings panel and tell the user what to grant — don't try workarounds.
5. When user says "stop" or "别瞎搞了", immediately halt the current approach.
