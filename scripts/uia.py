#!/usr/bin/env python3
import subprocess, sys, os, xml.etree.ElementTree as ET, json, re, tempfile
from xml.dom import minidom

ADB = os.environ.get("ADB_CMD", "adb")
REF_COUNTER = [0]
INTERACTIVE_TYPES = {
    "android.widget.Button", "android.widget.ImageButton", "android.widget.TextView",
    "android.widget.EditText", "android.widget.CheckBox", "android.widget.RadioButton",
    "android.widget.Switch", "android.widget.SeekBar", "android.widget.Spinner",
    "android.widget.ImageView", "android.widget.ListView", "android.widget.GridView",
    "android.widget.TabWidget", "android.widget.CheckedTextView",
    "android.support.v7.widget.RecyclerView", "androidx.recyclerview.widget.RecyclerView",
}

def adb(*args):
    r = subprocess.run([ADB, *args], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        print(f"ADB error: {r.stderr.strip()}", file=sys.stderr)
    return r.stdout.strip()

def get_center(bounds_str):
    m = re.search(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', bounds_str)
    if m:
        x1, y1, x2, y2 = map(int, m.groups())
        return (x1 + x2) // 2, (y1 + y2) // 2
    return None

def get_bounds_rect(bounds_str):
    m = re.search(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', bounds_str)
    if m:
        return tuple(map(int, m.groups()))
    return None

def next_ref():
    REF_COUNTER[0] += 1
    return f"@e{REF_COUNTER[0]}"

def is_interactive(el):
    attrs = el.attrib
    if attrs.get("clickable") == "true":
        return True
    if attrs.get("longClickable") == "true":
        return True
    if attrs.get("checkable") == "true":
        return True
    if attrs.get("focusable") == "true":
        return True
    if attrs.get("scrollable") == "true":
        return True
    cls = attrs.get("className", "")
    if cls in INTERACTIVE_TYPES:
        return True
    return False

def fmt_text(t):
    return t[:60].replace("\n", " ").strip() if t else ""

def parse_node(el, depth=0):
    attrs = el.attrib
    cls = attrs.get("className", "").split(".")[-1] if attrs.get("className") else "?"
    text = attrs.get("text", "")
    desc = attrs.get("content-desc", "")
    rid = attrs.get("resource-id", "").split("/")[-1] if attrs.get("resource-id") else ""
    bounds = attrs.get("bounds", "")
    interactive = is_interactive(el)
    pkg = attrs.get("package", "")

    label = text or desc or rid or cls
    info = {"class": cls, "text": text, "desc": desc, "id": rid,
            "bounds": bounds, "pkg": pkg, "interactive": interactive,
            "depth": depth, "children": []}

    for child in el:
        ci = parse_node(child, depth + 1)
        if ci:
            info["children"].append(ci)

    return info

def dump_ui(compact=False, scope=None):
    print("Dumping UI tree...", file=sys.stderr)
    adb("shell", "uiautomator", "dump", "/sdcard/ui_dump.xml")
    adb("shell", "chmod", "644", "/sdcard/ui_dump.xml")
    xml = adb("exec-out", "cat", "/sdcard/ui_dump.xml")
    if not xml:
        print("Failed to dump UI", file=sys.stderr)
        return None
    return xml

def print_elements(info, ref_map, prefix=""):
    if not info:
        return
    attrs = {}
    bounds = info.get("bounds", "")
    text = info.get("text", "")
    desc = info.get("desc", "")
    cls = info.get("class", "?")
    rid = info.get("id", "")
    interactive = info.get("interactive", False)
    children = info.get("children", [])

    if interactive:
        ref = next_ref()
        ref_map[ref] = info

        tags = []
        if text: tags.append(f'text="{fmt_text(text)}"')
        if desc and desc != text: tags.append(f'desc="{fmt_text(desc)}"')
        if rid: tags.append(f'id="{rid}"')
        if bounds: tags.append(f'[{bounds}]')

        tag_str = " ".join(tags)
        print(f"  {ref} [{cls}] {tag_str}")

    for child in children:
        print_elements(child, ref_map)

def cmd_dump(args):
    compact = "-c" in args or "--compact" in args
    scope = None
    for i, a in enumerate(args):
        if a in ("-s", "--scope") and i + 1 < len(args):
            scope = args[i + 1]

    xml = dump_ui(compact, scope)
    if not xml:
        return 1

    root = ET.fromstring(xml)
    info = parse_node(root)

    ref_map = {}
    print("\n=== UI Elements ===")
    print_elements(info, ref_map)
    print(f"\n=== {len(ref_map)} interactive elements found ===")

    if "--json" in args:
        print("\n=== JSON ===")
        print(json.dumps({k: {"text": v["text"], "bounds": v["bounds"],
                              "class": v["class"], "id": v["id"]}
                         for k, v in ref_map.items()}, indent=2))

def cmd_tap(args):
    if not args:
        print("Usage: uia.py tap <x y | @ref>")
        return 1
    if args[0].startswith("@"):
        ref_map = {}
        xml = dump_ui(False)
        if xml:
            root = ET.fromstring(xml)
            info = parse_node(root)
            print_elements(info, ref_map)
            if args[0] in ref_map:
                center = get_center(ref_map[args[0]]["bounds"])
                if center:
                    x, y = center
                    print(f"Tapping {args[0]} at ({x}, {y})", file=sys.stderr)
                    adb("shell", "input", "tap", str(x), str(y))
                    return 0
        print(f"Element {args[0]} not found")
        return 1
    elif len(args) >= 2:
        try:
            x, y = int(args[0]), int(args[1])
            print(f"Tapping at ({x}, {y})", file=sys.stderr)
            adb("shell", "input", "tap", str(x), str(y))
            return 0
        except ValueError:
            pass
    print("Usage: uia.py tap <x y | @ref>")
    return 1

def cmd_text(args):
    t = " ".join(args)
    if not t:
        print("Usage: uia.py text <string>")
        return 1

    print(f"Typing: {t}", file=sys.stderr)

    # Close IME keyboard first, then input text (IME intercepts otherwise)
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    import time as _time
    _time.sleep(0.5)

    escaped = t.replace(" ", "%s").replace("'", "'\\''").replace('"', '\\"').replace("$", "\\$")
    r = adb("shell", "input", "text", escaped)
    if "Exception" in r:
        print(f"Direct input failed. Try: switch to English keyboard layout.", file=sys.stderr)
        return 1
    return 0

def cmd_key(args):
    key_map = {
        "home": "KEYCODE_HOME", "back": "KEYCODE_BACK", "recent": "KEYCODE_APP_SWITCH",
        "enter": "KEYCODE_ENTER", "space": "KEYCODE_SPACE", "del": "KEYCODE_DEL",
        "clear": "KEYCODE_CLEAR", "search": "KEYCODE_SEARCH", "menu": "KEYCODE_MENU",
        "volume_up": "KEYCODE_VOLUME_UP", "volume_down": "KEYCODE_VOLUME_DOWN",
        "power": "KEYCODE_POWER", "camera": "KEYCODE_CAMERA",
        "up": "KEYCODE_DPAD_UP", "down": "KEYCODE_DPAD_DOWN",
        "left": "KEYCODE_DPAD_LEFT", "right": "KEYCODE_DPAD_RIGHT",
        "center": "KEYCODE_DPAD_CENTER", "ok": "KEYCODE_DPAD_CENTER",
    }
    k = args[0].lower() if args else "back"
    keycode = key_map.get(k, k)
    if not keycode.startswith("KEYCODE_"):
        keycode = f"KEYCODE_{keycode.upper()}"
    print(f"Key: {keycode}", file=sys.stderr)
    adb("shell", "input", "keyevent", keycode)
    return 0

def cmd_swipe(args):
    DIR = args[0] if args else "up"
    d = adb("shell", "wm", "size").replace("Physical size:", "").strip()
    if "x" not in d:
        d = adb("shell", "wm", "size").strip()
        if ":" in d:
            d = d.split(":")[1].strip()
    w, h = map(int, d.split("x"))
    cx, cy = w // 2, h // 2
    dist = int(h * 0.3)

    swipe_map = {
        "up": (cx, cy + dist, cx, cy - dist),
        "down": (cx, cy - dist, cx, cy + dist),
        "left": (cx + dist, cy, cx - dist, cy),
        "right": (cx - dist, cy, cx + dist, cy),
    }
    if DIR in swipe_map:
        x1, y1, x2, y2 = swipe_map[DIR]
    else:
        print(f"Usage: uia.py swipe <up|down|left|right>")
        return 1

    print(f"Swipe {DIR} on {d}", file=sys.stderr)
    adb("shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), "300")
    return 0

def cmd_screenshot(args):
    path = args[0] if args else "/sdcard/adb-ui-screen.png"
    print(f"Screenshot -> {path}", file=sys.stderr)
    r = subprocess.run([ADB, "exec-out", "screencap", "-p"],
                      capture_output=True, timeout=15)
    if r.returncode == 0:
        with open(path, "wb") as f:
            f.write(r.stdout)
        print(f"Saved: {path}")
    else:
        print(f"Screenshot failed: {r.stderr.decode(errors='ignore')}", file=sys.stderr)
        return 1
    return 0

def cmd_info(args):
    focus = adb("shell", "dumpsys", "window", "windows", "|", "grep", "-E",
                "'mCurrentFocus|mFocusedApp'")
    pkg = adb("shell", "dumpsys", "window", "|", "grep", "mCurrentFocus")
    size = adb("shell", "wm", "size")
    density = adb("shell", "wm", "density")
    print(f"\n=== Device Info ===")
    print(f"  Size:    {size}")
    print(f"  Density: {density}")
    print(f"\n=== Current Focus ===")
    print(f"  {focus}" if focus else "  (no window info)")
    print(f"\n=== Packages ===")
    pkgs = adb("shell", "dumpsys", "activity", "activities", "|",
               "grep", "-E", "'mResumed|mFocused'")
    if pkgs:
        for line in pkgs.split("\n"):
            print(f"  {line.strip()}")
    return 0

def cmd_open(args):
    uri = " ".join(args)
    if not uri:
        print("Usage: uia.py open <package|url>")
        return 1
    if "." in uri and "/" not in uri and not uri.startswith("http"):
        print(f"Opening app: {uri}", file=sys.stderr)
        adb("shell", "monkey", "-p", uri, "-c", "android.intent.category.LAUNCHER", "1")
    elif uri.startswith("http") or uri.startswith("https"):
        print(f"Opening URL: {uri}", file=sys.stderr)
        adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", uri)
    else:
        print(f"Opening: {uri}", file=sys.stderr)
        adb("shell", "am", "start", uri)
    return 0

def cmd_scroll(args):
    d = adb("shell", "wm", "size").strip()
    if "x" in d:
        w, h = map(int, d.split("x") if " " not in d else d.split()[-1].split("x"))
    else:
        w, h = 1080, 2400
    cx = w // 2
    dur = args[1] if len(args) > 1 else "500"
    action = args[0] if args else "down"
    if action == "down":
        adb("shell", "input", "swipe", str(cx), str(int(h * 0.4)),
            str(cx), str(int(h * 0.7)), dur)
    else:
        adb("shell", "input", "swipe", str(cx), str(int(h * 0.7)),
            str(cx), str(int(h * 0.4)), dur)
    return 0

def cmd_find(args):
    if not args:
        print("Usage: uia.py find <text>")
        return 1
    query = " ".join(args).lower()
    xml = dump_ui(False)
    if not xml:
        return 1
    root = ET.fromstring(xml)
    info = parse_node(root)
    ref_map = {}
    print_elements(info, ref_map)

    matches = []
    for ref, el in ref_map.items():
        t = el.get("text", "").lower()
        d = el.get("desc", "").lower()
        c = el.get("class", "").lower()
        if query in t or query in d or query in c:
            matches.append((ref, el))

    if matches:
        print(f"\n=== Found {len(matches)} matches for '{query}' ===")
        for ref, el in matches:
            b = el.get("bounds", "")
            t = fmt_text(el.get("text", ""))
            print(f"  {ref} [{el.get('class','')}] text=\"{t}\" [{b}]")
    else:
        print(f"No matches found for '{query}'")
    return 0

def cmd_text_clip(args):
    """Paste from clipboard (must already be set via `adb-ui text`)."""
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    adb("shell", "input", "swipe", "500", "500", "500", "500", "1500")
    print("Long-press applied. If paste menu appears, dump & tap paste.", file=sys.stderr)
    return 0

def cmd_shell(args):
    cmd = " ".join(args) if args else ""
    if cmd:
        r = adb("shell", cmd)
        print(r)
    return 0

PAIR_FILE = "/tmp/.droidcli_last_connect"

def cmd_pair(args):
    """Usage: pair <host:port> <code>"""
    if len(args) < 2:
        print("Usage: droidcli pair <host:port> <code>", file=sys.stderr)
        return 1
    hostport = args[0]
    code = args[1]
    print(f"Pairing with {hostport}...", file=sys.stderr)
    r = subprocess.run([ADB, "pair", hostport, code], capture_output=True, text=True, timeout=15)
    print(r.stdout)
    if r.stderr:
        print(r.stderr, file=sys.stderr)
    return r.returncode

def cmd_connect(args):
    """Usage: connect <host:port>"""
    target = args[0] if args else ""
    if not target:
        print("Usage: droidcli connect <host:port>", file=sys.stderr)
        return 1
    print(f"Connecting to {target}...", file=sys.stderr)
    r = subprocess.run([ADB, "connect", target], capture_output=True, text=True, timeout=15)
    print(r.stdout)
    if r.stderr:
        print(r.stderr, file=sys.stderr)
    if "connected" in r.stdout.lower():
        with open(PAIR_FILE, "w") as f:
            f.write(target)
        print(f"Saved: {target}", file=sys.stderr)
    return r.returncode

def cmd_reconnect(args):
    """Reconnect to last used device."""
    try:
        with open(PAIR_FILE) as f:
            target = f.read().strip()
        if target:
            print(f"Reconnecting to {target}...", file=sys.stderr)
            return cmd_connect([target])
    except FileNotFoundError:
        pass
    print("No saved connection. Use `droidcli connect <host:port>` first.", file=sys.stderr)
    return 1

def cmd_disconnect(args):
    target = args[0] if args else ""
    if target:
        subprocess.run([ADB, "disconnect", target], capture_output=True, timeout=10)
    else:
        subprocess.run([ADB, "disconnect"], capture_output=True, timeout=10)
    print("Disconnected.", file=sys.stderr)
    if os.path.exists(PAIR_FILE):
        os.remove(PAIR_FILE)
    return 0

USAGE = """
droidCLI - Android UI Automation via ADB

Usage:
  droidcli pair <host:port> <code>   Pair with device (wireless debugging)
  droidcli connect <host:port>       Connect to paired device
  droidcli reconnect                 Reconnect to last device
  droidcli disconnect [host:port]    Disconnect
  droidcli info                      Show current app + screen info
  droidcli dump [-c] [--json]        Dump UI tree with @ref labels
  droidcli tap <x y | @ref>          Tap coordinate or @ref element
  droidcli text <string>             Type text (needs English keyboard)
  droidcli key <key>                 Send key event
  droidcli swipe <up|down|left|right> Swipe
  droidcli scroll <up|down>          Scroll list
  droidcli screenshot [file]         Take screenshot
  droidcli open <pkg|url>            Open app or URL
  droidcli find <text>               Find element by text/class
  droidcli shell <cmd>               Run adb shell command

Ref workflow:
  1. droidcli connect 127.0.0.1:38337   → connect to device
  2. droidcli dump                       → discover @refs
  3. droidcli tap @e3                    → tap element
  4. droidcli key back                   → go back
  5. droidcli screenshot                 → capture screen

Key shortcuts: home, back, recent, enter, menu, search, del, up/down/left/right
"""

def main():
    if not sys.argv[1:]:
        print(USAGE)
        return 0

    cmd = sys.argv[1]
    args = sys.argv[2:]

    cmds = {
        "dump": cmd_dump, "tap": cmd_tap, "text": cmd_text, "key": cmd_key,
        "swipe": cmd_swipe, "scroll": cmd_scroll, "screenshot": cmd_screenshot,
        "screencap": cmd_screenshot, "open": cmd_open, "find": cmd_find,
        "info": cmd_info, "shell": cmd_shell, "text-clip": cmd_text_clip,
        "paste": cmd_text_clip,
        "pair": cmd_pair, "connect": cmd_connect, "reconnect": cmd_reconnect,
        "disconnect": cmd_disconnect,
    }
    if cmd in cmds:
        return cmds[cmd](args)
    else:
        print(f"Unknown command: {cmd}")
        print(USAGE)
        return 1

if __name__ == "__main__":
    sys.exit(main())