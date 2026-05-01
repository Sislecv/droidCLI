---
name: droidcli
description: Android UI automation via ADB. Navigate, tap, type, swipe on Android screen. Uses uiautomator dump for @ref element discovery. Wireless debugging pairing built-in.
---

> **Script**: `scripts/uia.py` — symlinked as `droidcli`

## Quick start

```bash
droidcli connect 127.0.0.1:38337    # Connect to device
droidcli info                        # Check current app
droidcli dump                        # Discover @ref elements
droidcli tap @e3                     # Tap element
droidcli text "hello"                # Type text (English IME)
droidcli key back                    # Go back
droidcli screenshot                  # Capture screen
```

## Core workflow

```bash
# 1. Connect (wireless debugging)
droidcli pair 127.0.0.1:46771 111410   # First-time pairing
droidcli connect 127.0.0.1:38337       # Connect
droidcli reconnect                      # Reconnect later

# 2. Snapshot UI → discover @refs
droidcli dump
# @e1 [Button] text="确定" [0,100][200,150]
# @e2 [EditText] text="" [50,200][400,250]

# 3. Interact using refs (re-dump after UI change!)
droidcli tap @e1
droidcli text "my input"
droidcli key back

# 4. Re-dump after navigation
droidcli dump
```

## Commands

### Connection
```
droidcli pair <host:port> <code>      # Pair (wireless debugging)
droidcli connect <host:port>           # Connect to device
droidcli reconnect                     # Reconnect to last device
droidcli disconnect [host:port]        # Disconnect
```

### Discovery
```
droidcli dump                      # Dump all interactive @ref elements
droidcli dump --json               # JSON format
droidcli find <text>               # Search by text/class/desc
droidcli info                      # Current app, screen size, density
```

### Interaction
```
droidcli tap @e1                   # Tap by ref
droidcli tap 500 300               # Tap coordinates
droidcli text <string>             # Type text (close IME first)
droidcli key <keyname>             # Key event
droidcli swipe <up|down|left|right>
droidcli scroll <up|down>
```

### Screen & Apps
```
droidcli screenshot [path]
droidcli open com.termux
droidcli open https://example.com
```

### Debug
```
droidcli shell <cmd>
```

## Text Input Notes

`adb shell input text` works only when **English/Latin IME** is active.
Chinese IMEs intercept the text. Workflow:

```bash
droidcli tap @e6              # 1. Focus text field
sleep 1
droidcli key back             # 2. Close IME keyboard
sleep 1
droidcli text "opencode"      # 3. Text goes to field (IME closed)
```

## Key Events

| Shortcut | ADB Keycode |
|----------|-------------|
| `home` | KEYCODE_HOME |
| `back` | KEYCODE_BACK |
| `recent` | KEYCODE_APP_SWITCH |
| `enter` | KEYCODE_ENTER |
| `menu` | KEYCODE_MENU |
| `search` | KEYCODE_SEARCH |
| `del` | KEYCODE_DEL |
| `up/down/left/right` | KEYCODE_DPAD_* |

## Keep Termux alive (background)

```bash
droidcli shell dumpsys deviceidle whitelist +com.termux
droidcli shell appops set com.termux RUN_ANY_IN_BACKGROUND allow
```

## Environment

| Variable | Purpose |
|----------|---------|
| `ADB_CMD` | ADB command (default: `adb`) |

## Troubleshooting

- **no devices**: run `droidcli connect 127.0.0.1:<port>` or `droidcli reconnect`
- **uiautomator dump fails**: unlock phone first (`droidcli key home`)
- **text not working**: IME intercepting. Close IME (`droidcli key back`), ensure English keyboard layout
- **@ref not found**: re-dump (refs change after UI navigation)
- **tap misses**: use `droidcli dump --json` to check bounds, tap exact coords

## Examples

### Open Bilibili and search
```bash
droidcli open tv.danmaku.bili
sleep 3
droidcli dump
droidcli tap @e3          # tap search bar
droidcli key back         # close IME
sleep 1
droidcli text "opencode"
droidcli key enter
```

### Create Keep note
```bash
droidcli open com.google.android.keep
sleep 4
droidcli dump
droidcli tap @e1          # FAB → speed dial
sleep 2
droidcli dump
droidcli tap @e5          # "New text note"
sleep 2
droidcli tap @e6          # title field
droidcli key back         # close IME
sleep 1
droidcli text "hello"
```