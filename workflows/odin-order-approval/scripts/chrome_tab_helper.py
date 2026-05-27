"""
Helper for executing JavaScript in a Chrome background tab without disturbing the user.
Used by odin-order-approval workflows.

CRITICAL: All operations preserve the system GUI focus. Chrome must NOT steal focus
from whatever app the user is currently using (e.g. Feishu, Terminal, etc.).

Pattern: record frontmost app -> open a new tab -> record its index -> temporarily switch
active tab to execute JS -> switch back -> close tab -> restore frontmost app.
"""
import subprocess
import time


def _get_frontmost_app() -> str:
    """Get the name of the currently frontmost application."""
    r = subprocess.run(['osascript', '-e', '''
tell application "System Events"
    set frontApp to name of first application process whose frontmost is true
end tell
return frontApp'''], capture_output=True, text=True, timeout=5)
    return r.stdout.strip()


def _restore_focus(app_name: str):
    """Restore focus to the given app (if it's not Chrome)."""
    if app_name and app_name != "Google Chrome":
        subprocess.run(['osascript', '-e', f'''
tell application "{app_name}" to activate'''], capture_output=True, text=True, timeout=5)


def open_background_tab(url: str) -> tuple:
    """Open a new Chrome tab with URL without switching the user's active tab.
    Returns (tab_index, frontmost_app_name). Pass frontmost_app_name to close_tab() or
    _restore_focus() when done with all operations."""
    front_app = _get_frontmost_app()
    r = subprocess.run(['osascript', '-e', f'''
tell application "System Events"
    set frontApp to name of first application process whose frontmost is true
end tell

tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        make new tab with properties {{URL:"{url}"}}
        set active tab index to origIdx
        set tabCount to count of tabs
    end tell
end tell

if frontApp is not "Google Chrome" then
    tell application frontApp to activate
end if

return tabCount'''], capture_output=True, text=True, timeout=10)
    tab_idx = int(r.stdout.strip()) if r.stdout.strip().isdigit() else -1
    return tab_idx, front_app


def execute_js_in_tab(tab_index: int, js_code: str, wait_before: float = 0.3) -> str:
    """Execute JavaScript in a specific Chrome tab by temporarily switching active tab.
    
    IMPORTANT: `execute javascript "..." in tab N` does NOT work in osascript.
    Must temporarily switch active tab index, execute, then switch back.
    The three tell blocks must be separate (nested tell front window causes -1728 error).
    
    Focus is preserved: frontmost app before = frontmost app after.
    """
    script = f'''
tell application "System Events"
    set frontApp to name of first application process whose frontmost is true
end tell

tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        set active tab index to {tab_index}
    end tell
end tell
delay {wait_before}
tell application "Google Chrome"
    tell active tab of front window
        set jsResult to execute javascript "{js_code}"
    end tell
end tell
tell front window of application "Google Chrome"
    set active tab index to origIdx
end tell

if frontApp is not "Google Chrome" then
    tell application frontApp to activate
end if

return jsResult'''
    r = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=15)
    return r.stdout.strip()


def close_tab(tab_index: int, restore_app: str = None):
    """Close a specific Chrome tab by index. Optionally restore focus to given app."""
    script = f'''
tell application "System Events"
    set frontApp to name of first application process whose frontmost is true
end tell

tell application "Google Chrome"
    tell front window
        close tab {tab_index}
    end tell
end tell

if frontApp is not "Google Chrome" then
    tell application frontApp to activate
end if'''
    subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=5)
    if restore_app:
        _restore_focus(restore_app)


def get_login_user(tab_index: int) -> str:
    """Get the logged-in Odin user from the page (matches '你好 xxx')."""
    result = execute_js_in_tab(
        tab_index,
        "String((document.body.innerText.match(/你好 (\\\\\\\\w+)/) || [])[1] || 'unknown')"
    )
    # Fallback: search in broader content
    if result == 'unknown' or not result:
        content = execute_js_in_tab(tab_index, "String(document.body.innerText.substring(0, 500))")
        import re
        m = re.search(r'你好 (\w+)', content)
        if m:
            result = m.group(1)
    return result


# Usage example:
# tab_idx, front_app = open_background_tab("https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true")
# time.sleep(5)  # Wait for SPA to load
# user = get_login_user(tab_idx)
# content = execute_js_in_tab(tab_idx, "String(document.body.innerText.substring(0, 3000))")
# close_tab(tab_idx, front_app)
"""