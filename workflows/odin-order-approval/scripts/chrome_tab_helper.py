"""
Helper for executing JavaScript in a Chrome background tab without disturbing the user.
Used by odin-order-approval workflows.

Pattern: open a new tab, record its index, temporarily switch active tab to execute JS,
then switch back. Close the tab when done.
"""
import subprocess
import time


def open_background_tab(url: str) -> int:
    """Open a new Chrome tab with URL without switching the user's active tab.
    Returns the tab index of the new tab (typically last tab = count of tabs)."""
    r = subprocess.run(['osascript', '-e', f'''
tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        make new tab with properties {{URL:"{url}"}}
        set active tab index to origIdx
        return count of tabs
    end tell
end tell
'''], capture_output=True, text=True, timeout=10)
    return int(r.stdout.strip()) if r.stdout.strip().isdigit() else -1


def execute_js_in_tab(tab_index: int, js_code: str, wait_before: float = 0.3) -> str:
    """Execute JavaScript in a specific Chrome tab by temporarily switching active tab.
    
    IMPORTANT: `execute javascript "..." in tab N` does NOT work in osascript.
    Must temporarily switch active tab index, execute, then switch back.
    The three tell blocks must be separate (nested tell front window causes -1728 error).
    """
    script = f'''
tell application "Google Chrome"
    tell front window
        set origIdx to active tab index
        set active tab index to {tab_index}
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
    return jsResult
end tell
'''
    r = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=15)
    return r.stdout.strip()


def close_tab(tab_index: int):
    """Close a specific Chrome tab by index."""
    subprocess.run(['osascript', '-e', f'''
tell application "Google Chrome"
    tell front window
        close tab {tab_index}
    end tell
end tell
'''], capture_output=True, text=True, timeout=5)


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
