# droidCLI

Android UI automation via ADB — tap, type, swipe, screenshot, and discover UI elements using `@ref` labels, right from your terminal.

```
droidcli connect 127.0.0.1:38337    # connect to device
droidcli dump                        # discover @ref elements
droidcli tap @e3                     # tap element by ref
droidcli text "hello"                # type text
droidcli key back                    # go back
droidcli screenshot                  # capture screen
```

## Features

- **@ref workflow** — dump UI tree, get `@e1`, `@e2`… labels, interact by ref
- **Wireless debugging** — `pair` + `connect` commands included
- **Screenshot** — capture device screen to file
- **App control** — open apps and URLs
- **Key events** — home, back, recent, enter, menu, etc.
- **No dependencies** — only needs `adb` installed

## Install

```bash
# Prerequisite: adb
apt install adb          # Debian/Ubuntu
pkg install android-tools # Termux

# Install droidCLI
curl -sSL https://raw.githubusercontent.com/openclaw/droidcli/main/scripts/uia.py -o /usr/local/bin/droidcli
chmod +x /usr/local/bin/droidcli
```

## Usage

### Connect to device

Enable **Developer options** → **Wireless debugging** on your Android phone:

```bash
# Pair (first time only)
droidcli pair 127.0.0.1:<pairing_port> <pairing_code>

# Connect
droidcli connect 127.0.0.1:<service_port>

# Reconnect later
droidcli reconnect
```

### UI Workflow

```bash
# Check device state
droidcli info

# Dump interactive elements
droidcli dump
# @e1 [Button] text="确定"
# @e2 [EditText] text=""
# @e3 [TextView] text="设置"

# Interact
droidcli tap @e3              # tap element
droidcli tap 500 300          # tap coordinates
droidcli text "hello"         # type text (close IME first!)
droidcli key back             # key event
droidcli swipe up             # swipe
droidcli screenshot           # screenshot

# Re-dump after navigation (refs become stale!)
droidcli dump
```

### Text Input

`adb shell input text` is intercepted by Chinese IMEs. Close the keyboard first:

```bash
droidcli tap @e6              # focus text field
droidcli key back             # close IME
sleep 1
droidcli text "opencode"      # text now goes to the field
```

## Commands

| Command | Description |
|---------|-------------|
| `pair <host:port> <code>` | Pair with device (wireless debugging) |
| `connect <host:port>` | Connect to device |
| `reconnect` | Reconnect to last device |
| `disconnect [host:port]` | Disconnect |
| `info` | Current app, screen size, density |
| `dump` | Dump UI tree with @ref labels |
| `dump --json` | JSON output |
| `find <text>` | Search elements by text/class |
| `tap <x y \| @ref>` | Tap coordinate or @ref element |
| `text <string>` | Type text (close IME first) |
| `key <keyname>` | Key event (home, back, recent, enter…) |
| `swipe <direction>` | Swipe (up/down/left/right) |
| `scroll <up\|down>` | Scroll list |
| `screenshot [path]` | Take screenshot |
| `open <pkg\|url>` | Open app or URL |
| `shell <cmd>` | Run adb shell command |

## Environment

- `ADB_CMD` — ADB binary path (default: `adb`)

## License

MIT