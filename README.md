# BASIC-SHELL
This project is a custom-built shell implemented in **Python**, featuring a full command-line interface and an optional **Tkinter-based GUI**. The shell supports common built-in commands, external command execution, piping, redirection, background processes, and a GUI frontend for enhanced usability.

### 📁 Files

| File | What it is |
|---|---|
| `linux_shell.py` | The shell for Linux and macOS (background commands use `fork()` and `exec()`) |
| `windows_shell.py` | The shell for Windows (background commands use `subprocess`) |
| `shell_core.py` | Everything that is the same on both systems |
| `GUI.py` | The window. It runs the right shell for your system |
| `tests/` | Automated tests |

### ✅ Shell Core

- **Built-in Commands:**
  - `exit`, `cd`, `pwd`, `mkdir`, `clear`, `echo`, `history`, `set VAR=VALUE`, `whoami`, `jobs`, `fg`, `help`
- **External Commands:**
  - Executes any command found in system PATH using `subprocess`
- **Redirection:**
  - `>` write, `>>` append, `<` read from file
- **Piping:**
  - Supports `cmd1 | cmd2` style piping, together with redirection
- **Quotes:**
  - `mkdir "two words"` keeps the spaces, and `"a | b"` is plain text
- **Background Execution:**
  - Appends `&` to run command in background
- **Job Control:**
  - `jobs` lists the background commands, and `fg` brings one to the foreground
- **Environment Variable Support**
- **History:**
  - Keeps the last 100 commands in `~/.python_shell_history`
- **Signal Handling:**
  - Gracefully handles `Ctrl+C` (SIGINT)

## 🔧 Prerequisites
- Python 3.7 or later. There is nothing else to install.
- On Linux, the window also needs Tkinter: `sudo apt install python3-tk`

## ▶️ How to run

| | Linux and macOS | Windows |
|---|---|---|
| Shell | `python3 linux_shell.py` | `python windows_shell.py` |
| Window | `python3 GUI.py` | `python GUI.py` |
| Tests | `python3 -m unittest discover -s tests` | `python -m unittest discover -s tests` |

## License
MIT. See [LICENSE](LICENSE).
