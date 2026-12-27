"""The shell for Windows. Run it with: python windows_shell.py"""
import os
import shutil
import subprocess

import shell_core

# These have no program of their own on Windows. They live inside cmd.exe
CMD_COMMANDS = {"copy", "date", "del", "dir", "erase", "md", "move", "rd", "ren", "rename", "rmdir", "time", "type",
                "ver", "vol"}


class ProcessJob:
    """A background command"""

    def __init__(self, processes):
        self.processes = processes
        self.pid = processes[-1].pid

    def is_running(self):
        return any(process.poll() is None for process in self.processes)

    def wait(self):
        for process in self.processes:
            while process.poll() is None:
                try:
                    process.wait(0.2)
                except subprocess.TimeoutExpired:
                    pass

    def interrupt(self):
        for process in self.processes:
            process.terminate()


class WindowsShell(shell_core.Shell):
    # Windows paths use the backslash, as in C:\Users
    backslash_escapes = False

    def clear(self, words, output):
        os.system("cls")

    def variable_name(self, name):
        return name.upper()

    def find_program(self, words):
        # First, because programs such as Git bring their own "dir"
        if words[0].lower() in CMD_COMMANDS:
            return ["cmd", "/c"] + words
        program = shutil.which(words[0], path=self.variables.get("PATH"))
        return [program] + words[1:] if program else None

    def start_background(self, commands):
        processes, _ = self.start_commands(commands, background=True,
                                           creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        if not processes:
            raise shell_core.ShellError("Built-in commands do not run in the background.")
        return ProcessJob(processes)


if __name__ == "__main__":
    WindowsShell().main()
