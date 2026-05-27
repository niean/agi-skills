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
    """Restore focus to the given app using double-restore pattern.
    
    CRITICAL: Just `tell application X to activate` is NOT enough.
    Chrome's `tell application "Google Chrome"` blocks can cause Chrome to steal focus.
    Must first force Chrome out of frontmost via System Events, then activate the original app.
    """
    # Step 1: Force Chrome out of frontmost
    subprocess.run(['osascript', '-e', '''
tell application "System Events"
    set frontmost of application process "Google Chrome" to false
end tell'''], capture_output=True, text=True, timeout=5)
    # Step 2: Activate original app
    if app_name and app_name != "Google Chrome":
        subprocess.run(['osascript', '-e', f'''
tell application "{app_name}" to activate'''], capture_output=True, text=True, timeout=5)


def open_background_tab(url: str) -> int:
    """Open a new Chrome tab with URL without affecting active tab or system focus.
    
    make new tab auto-switches active tab, so we immediately switch back.
    This is the ONLY place where set active tab index is used.
    Returns the tab index of the new tab.
    """
    r = subprocess.run(['osascript', '-e', f'''
tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        make new tab with properties {{URL:"{url}"}}
        set active tab index to origIdx
        set tabCount to count of tabs
    end tell
end tell
return tabCount'''], capture_output=True, text=True, timeout=10)
    tab_idx = int(r.stdout.strip()) if r.stdout.strip().isdigit() else -1
    return tab_idx


def execute_js_in_tab(tab_index: int, js_code: str, wait_before: float = 0.0) -> str:
    """Execute JavaScript in a specific Chrome tab WITHOUT switching active tab.
    
    Uses `tell tab N of front window` which works perfectly and does NOT
    affect active tab or system focus. No need to switch active tab index at all.
    
    Previous belief that `tell tab N` returns empty was WRONG — that was only
    for `execute javascript "..." in tab N` syntax (which gives -1723 error).
    The correct `tell tab N ... execute javascript "..."` block syntax works fine.
    """
    if wait_before > 0:
        time.sleep(wait_before)
    script = f'''
tell application "Google Chrome"
    tell front window
        tell tab {tab_index}
            set jsResult to execute javascript "{js_code}"
        end tell
    end tell
end tell
return jsResult'''
    r = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=15)
    return r.stdout.strip()


def close_tab(tab_index: int):
    """Close a specific Chrome tab by index. No focus manipulation needed."""
    script = f'''
tell application "Google Chrome"
    tell front window
        close tab {tab_index}
    end tell
end tell'''
    subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=5)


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
# tab_idx = open_background_tab("https://op.zuoyebang.cc/static/odin/index.html#/cm/wait?onlyFirstVerify=true")
# time.sleep(5)  # Wait for SPA to load
# user = get_login_user(tab_idx)
# content = execute_js_in_tab(tab_idx, "String(document.body.innerText.substring(0, 3000))")
# close_tab(tab_idx)
"""