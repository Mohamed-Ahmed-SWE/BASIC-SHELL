"""The part of the shell that is the same on Linux and Windows."""
import getpass
import io
import os
import re
import subprocess
import sys
import tempfile
from collections import deque

HISTORY_FILE = os.path.expanduser("~/.python_shell_history")
HISTORY_SIZE = 100

HELP = """Available commands:
  exit            - Exit the shell
  clear           - Clear the screen
  whoami          - Display the current user
  pwd             - Display the current directory
  cd <path>       - Change the current directory
  mkdir <name>    - Create a new directory
  set VAR=VALUE   - Set an environment variable
  echo $VAR       - Display an environment variable's value
  history         - Show command history
  jobs            - List the background commands
  fg [PID]        - Wait for a background command
  help            - Display this help message

Any other command runs from the system PATH.
  cmd1 | cmd2     - Send the output of one command to another
  cmd > file      - Write the output to a file (>> adds to it)
  cmd < file      - Read the input from a file
  cmd &           - Run in the background
  "two words"     - Quotes keep a name with spaces together"""


class ShellError(Exception):
    """A mistake in the command. The shell shows it and continues."""


class Operator(str):
    """One of | < > >> &. A quoted "|" is a normal word, not an Operator."""


class Command:
    """One command of a line, such as: sort < names.txt > sorted.txt"""

    def __init__(self):
        self.words = []
        self.input_file = None
        self.output_file = None
        self.append = False


def split_line(line, variables, backslash_escapes):
    """Split a line into words and Operators. Quotes and $VARIABLES are understood"""
    parts, word, quote, i = [], None, None, 0
    while i < len(line):
        char = line[i]
        if quote:
            if char == quote:
                quote = None
                i += 1
                continue
        elif char in "\"'":
            quote, word = char, word or ""
            i += 1
            continue
        elif char.isspace():
            if word is not None:
                parts.append(word)
            word = None
            i += 1
            continue
        elif char in "|<>&":
            if word is not None:
                parts.append(word)
            word = None
            operator = ">>" if line.startswith(">>", i) else char
            parts.append(Operator(operator))
            i += len(operator)
            continue

        if char == "\\" and backslash_escapes and quote != "'" and i + 1 < len(line):
            following = line[i + 1]
            if not quote or following in "\"\\$":
                word = (word or "") + following
                i += 2
                continue
        variable = re.match(r"\$(\w+)", line[i:]) if quote != "'" else None
        if variable:
            word = (word or "") + variables(variable.group(1))
            i += variable.end()
        else:
            word = (word or "") + char
            i += 1

    if quote:
        raise ShellError(f"Missing closing quote: {quote}")
    if word is not None:
        parts.append(word)
    return parts


def read_commands(parts):
    """Turn the words and Operators into (commands of the pipeline, runs in the background)"""
    background = bool(parts) and isinstance(parts[-1], Operator) and parts[-1] == "&"
    if background:
        parts = parts[:-1]

    commands = [Command()]
    parts = iter(parts)
    for part in parts:
        if not isinstance(part, Operator):
            commands[-1].words.append(part)
        elif part == "|":
            commands.append(Command())
        elif part == "&":
            raise ShellError("'&' can only be at the end of the line.")
        else:
            file_name = next(parts, None)
            if file_name is None or isinstance(file_name, Operator):
                raise ShellError(f"Please write a file name after '{part}'.")
            if part == "<":
                commands[-1].input_file = file_name
            else:
                commands[-1].output_file = file_name
                commands[-1].append = part == ">>"

    if not all(command.words for command in commands):
        raise ShellError("A command is missing.")
    return commands, background


class Shell:
    """linux_shell.py and windows_shell.py complete this class with what differs between the systems"""

    prompt = "Basic Python Shell> "
    backslash_escapes = True

    def __init__(self):
        self.variables = os.environ.copy()
        self.history = deque(maxlen=HISTORY_SIZE)
        self.jobs = []
        # The window has no keyboard for programs. Without this, a program that waits for typing would block it
        self.has_keyboard = "--no-prompt" not in sys.argv
        self.builtins = {
            "exit": self.exit, "clear": self.clear, "whoami": self.whoami, "pwd": self.pwd, "cd": self.cd,
            "mkdir": self.mkdir, "set": self.set, "echo": self.echo, "history": self.show_history,
            "jobs": self.show_jobs, "fg": self.fg, "help": self.help,
        }

    # ---- What differs between the systems ----

    def clear(self, words, output):
        raise NotImplementedError

    def find_program(self, words):
        """Return the words to run, or None when there is no such program"""
        raise NotImplementedError

    def start_background(self, commands):
        """Start the commands and return a job with: pid, is_running(), wait() and interrupt()"""
        raise NotImplementedError

    def variable_name(self, name):
        return name

    # ---- Built-in commands ----

    def exit(self, words, output):
        print("Exiting the shell.", file=output)
        self.save_history()
        sys.exit()

    def whoami(self, words, output):
        print(getpass.getuser(), file=output)

    def pwd(self, words, output):
        print(os.getcwd(), file=output)

    def cd(self, words, output):
        if len(words) < 2:
            self.pwd(words, output)
            return
        try:
            os.chdir(os.path.expanduser(words[1]))
        except OSError as error:
            raise ShellError(f"cd: {error}")

    def mkdir(self, words, output):
        names = [word for word in words[1:] if word != "-p"]
        if not names:
            raise ShellError("Please specify the folder name.")
        for name in names:
            try:
                os.makedirs(name, exist_ok="-p" in words)
            except OSError as error:
                raise ShellError(f"Could not create the directory: {error}")
            print(f"Directory '{name}' created successfully.", file=output)

    def set(self, words, output):
        name, equals, value = " ".join(words[1:]).partition("=")
        if not equals or not re.fullmatch(r"\w+", name):
            raise ShellError("Please specify a variable in the format VAR=VALUE.")
        self.variables[self.variable_name(name)] = value
        print(f"Set {name} to {value}", file=output)

    def echo(self, words, output):
        print(" ".join(words[1:]), file=output)

    def show_history(self, words, output):
        for number, line in enumerate(self.history, 1):
            print(f"{number}: {line}", file=output)

    def show_jobs(self, words, output):
        self.remove_finished_jobs()
        for job in self.jobs:
            print(f"{job.pid}: {job.line}", file=output)
        if not self.jobs:
            print("No background jobs.", file=output)

    def fg(self, words, output):
        if not self.jobs:
            raise ShellError("No background jobs to bring to the foreground.")
        if len(words) < 2:
            job = self.jobs[-1]
        else:
            job = next((job for job in self.jobs if str(job.pid) == words[1]), None)
            if job is None:
                raise ShellError(f"There is no background job with PID {words[1]}.")
        print(f"Bringing background job with PID {job.pid} to the foreground.", file=output, flush=True)
        try:
            job.wait()
        except KeyboardInterrupt:
            job.interrupt()
            job.wait()
        self.jobs.remove(job)

    def help(self, words, output):
        print(HELP, file=output)

    # ---- Running a line ----

    def get_variable(self, name):
        return self.variables.get(self.variable_name(name), "")

    def is_builtin(self, command):
        return command.words[0].lower() in self.builtins

    def remove_finished_jobs(self):
        self.jobs = [job for job in self.jobs if job.is_running()]

    def run_line(self, line):
        """Run one line. A mistake is shown and never closes the shell"""
        line = line.strip()
        if not line:
            return
        self.remember(line)
        try:
            commands, background = read_commands(split_line(line, self.get_variable, self.backslash_escapes))
            for command in commands:
                if not self.is_builtin(command) and self.find_program(command.words) is None:
                    raise ShellError(f"Command '{command.words[0]}' not found.")
            if background and not (len(commands) == 1 and self.is_builtin(commands[0])):
                self.run_in_background(commands, line[:-1].strip())
            else:
                code = self.run_commands(commands)
                if code:
                    print(f"Command '{commands[-1].words[0]}' ended with error code {code}.")
        except ShellError as error:
            print(f"Error: {error}")
        except KeyboardInterrupt:
            print()
        except Exception as error:
            print(f"Error: {error}")

    def run_in_background(self, commands, line):
        sys.stdout.flush()
        job = self.start_background(commands)
        job.line = line
        self.jobs.append(job)
        print(f"Command '{line}' is running in the background with PID {job.pid}.")

    def run_commands(self, commands):
        """Run a pipeline, wait for it, and return the exit code of its last command"""
        processes, code = self.start_commands(commands)
        for process in processes:
            try:
                process.wait()
            except KeyboardInterrupt:
                # Ctrl+C reached the program too, so give it time to finish
                process.wait()
                code = 0
        return processes[-1].returncode if processes and code is None else code

    def start_commands(self, commands, background=False, **options):
        """Start every command, each one reading the output of the one before it"""
        processes, code, previous = [], None, None
        try:
            for command in commands:
                is_last = command is commands[-1]
                source, target = previous, None
                try:
                    if command.input_file:
                        if previous:
                            previous.close()
                        source = open(command.input_file, "rb")
                    if command.output_file:
                        target = open(command.output_file, "ab" if command.append else "wb")
                    if self.is_builtin(command):
                        previous = self.run_builtin(command, target, is_last)
                        code = 0
                    else:
                        sys.stdout.flush()
                        # Only the first command of the line may read the keyboard
                        reads_keyboard = self.has_keyboard and command is commands[0] and not background
                        no_input = None if reads_keyboard else subprocess.DEVNULL
                        process = subprocess.Popen(self.find_program(command.words), env=self.variables,
                                                   stdin=source or no_input,
                                                   stdout=target or (None if is_last else subprocess.PIPE), **options)
                        processes.append(process)
                        previous = process.stdout
                        code = None
                finally:
                    for file in (source, target):
                        if file:
                            file.close()
        except OSError as error:
            if previous:
                previous.close()
            for process in processes:
                process.wait()
            raise ShellError(error)
        return processes, code

    def run_builtin(self, command, target, is_last):
        """Run a built-in command. Its output goes to the screen, a file, or the next command"""
        action = self.builtins[command.words[0].lower()]
        if is_last and not target:
            action(command.words, sys.stdout)
            return None
        text = io.StringIO()
        action(command.words, text)
        data = text.getvalue().replace("\n", os.linesep).encode("utf-8", "replace")
        if target:
            target.write(data)
            return None
        following = tempfile.TemporaryFile()
        following.write(data)
        following.seek(0)
        return following

    # ---- History ----

    def remember(self, line):
        self.history.append(line)

    def load_history(self):
        try:
            with open(HISTORY_FILE, encoding="utf-8", errors="replace") as file:
                self.history.extend(line.rstrip("\n") for line in file if line.strip())
        except OSError:
            pass

    def save_history(self):
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as file:
                file.writelines(line + "\n" for line in self.history)
        except OSError as error:
            print(f"Could not save the history: {error}")

    # ---- The main loop ----

    def main(self):
        """Read and run lines until exit. The window (GUI.py) uses --no-prompt"""
        prompt = self.prompt if self.has_keyboard else ""
        self.load_history()
        while True:
            try:
                self.run_line(input(prompt))
            except KeyboardInterrupt:
                print("\nUse 'exit' to quit the shell.")
            except EOFError:
                print("\nExiting shell.")
                self.save_history()
                break
