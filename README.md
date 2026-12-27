# BASIC-SHELL

A small shell written in **Python**. You type a command and it runs it, like the terminal on your computer. It works on **Linux, macOS and Windows**, and has an optional window made with **Tkinter**.

It was made to learn how a shell works: processes, pipes, redirection, background commands and signals.

![The shell window on Linux](docs/screenshots/linux.png)

## Demo video



https://github.com/user-attachments/assets/09740f7d-a632-4f93-84bc-0e5e9ac6862d


[Watch the demo](docs/demo.mp4)

## Team

Mohamed Ahmed, Abdelrahman Ahmed Hamdy and Menna.

## Features

| Feature | Example |
|---|---|
| Built-in commands | `exit` `cd` `pwd` `mkdir` `clear` `echo` `history` `set` `whoami` `jobs` `fg` `help` |
| Any other program on the computer | `python --version` |
| Write to a file, or add to it | `echo one > list.txt` then `echo two >> list.txt` |
| Read from a file | `sort < list.txt` |
| Pipes, also together with files | `sort list.txt \| head -1 > first.txt` |
| Background commands | `sleep 10 &` then `jobs` and `fg` |
| Variables | `set name=Ali` then `echo Hello $name` |
| Names with spaces | `mkdir "my notes"` |
| History | The last 100 commands are kept in `~/.python_shell_history` |
| Ctrl+C | Stops the running command, not the shell |

A typing mistake shows a message, and the shell keeps working:

![Messages for typing mistakes](docs/screenshots/mistakes.png)

The same window on Windows:

![The shell window on Windows](docs/screenshots/windows.png)

## How it works

```mermaid
flowchart LR
    U([You]) --> G[GUI.py<br>window]
    U --> L
    U --> W
    G --> L[linux_shell.py]
    G --> W[windows_shell.py]
    L --> C[shell_core.py<br>split the line, built-in commands,<br>pipes, files, history]
    W --> C
    C --> P[Programs on the computer]
```

| File | What it is |
|---|---|
| `shell_core.py` | Everything that is the same on both systems |
| `linux_shell.py` | Linux and macOS. Background commands use `fork()` and `exec()` |
| `windows_shell.py` | Windows. Background commands use `subprocess`, because Windows has no `fork()` |
| `GUI.py` | The window. It runs the right shell for your system |
| `tests/` | Automated tests. GitHub runs them on Linux and Windows after every push |
| `BASIC SHELL.pdf` | The project's presentation |

## How to run

You need Python 3.7 or later. There is nothing else to install. On Linux, the window also needs Tkinter: `sudo apt install python3-tk`

| | Linux and macOS | Windows |
|---|---|---|
| Shell | `python3 linux_shell.py` | `python windows_shell.py` |
| Window | `python3 GUI.py` | `python GUI.py` |
| Tests | `python3 -m unittest discover -s tests` | `python -m unittest discover -s tests` |

## Good to know

- A program that waits for typing, such as `python`, does not work inside the window. Run it from the shell file.
- It is a learning project, not a replacement for Bash or PowerShell. It has no scripts, `*` patterns or `&&`.

## License

MIT. See [LICENSE](LICENSE).
