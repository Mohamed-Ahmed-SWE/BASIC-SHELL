"""The shell for Linux and macOS. Run it with: python3 linux_shell.py"""
import os
import shutil
import signal
import sys

import shell_core

try:
    import readline
except ImportError:
    readline = None


class ForkedJob:
    """A background command, started with fork()"""

    def __init__(self, pid):
        self.pid = pid

    def is_running(self):
        return os.waitpid(self.pid, os.WNOHANG)[0] == 0

    def wait(self):
        os.waitpid(self.pid, 0)

    def interrupt(self):
        os.killpg(self.pid, signal.SIGINT)


class LinuxShell(shell_core.Shell):

    def clear(self, words, output):
        os.system("clear")

    def find_program(self, words):
        return words if shutil.which(words[0], path=self.variables.get("PATH")) else None

    def start_background(self, commands):
        pid = os.fork()
        if pid == 0:
            self.run_child(commands)
        try:
            os.setpgid(pid, pid)
        except OSError:
            pass  # The child has already done it
        return ForkedJob(pid)

    def run_child(self, commands):
        """The new process: become the program with exec(), or run the whole pipeline"""
        code = 1
        try:
            # Its own group, so Ctrl+C in the shell does not stop it
            os.setpgid(0, 0)
            os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
            command = commands[0]
            if len(commands) == 1 and not command.input_file and not command.output_file:
                os.execvpe(command.words[0], command.words, self.variables)
            code = self.run_commands(commands) or 0
        except (OSError, shell_core.ShellError) as error:
            print(f"Error: {error}")
        except KeyboardInterrupt:
            pass
        finally:
            sys.stdout.flush()
            os._exit(code)

    def load_history(self):
        super().load_history()
        if readline:
            readline.set_auto_history(False)
            for line in self.history:
                readline.add_history(line)

    def remember(self, line):
        super().remember(line)
        if readline:
            readline.add_history(line)


if __name__ == "__main__":
    LinuxShell().main()
