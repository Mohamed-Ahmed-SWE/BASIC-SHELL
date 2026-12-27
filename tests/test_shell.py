"""Tests for the shell. They type real commands into the real program, in a temporary folder."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

PROJECT = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
PROGRAM = PROJECT / ("windows_shell.py" if WINDOWS else "linux_shell.py")
sys.path.insert(0, str(PROJECT))

import shell_core  # noqa: E402

# Small programs that work the same on both systems
PYTHON = f'"{sys.executable}"'
SHOW_INPUT = f'{PYTHON} -c "import sys; print(sys.stdin.read().upper())"'


class ShellTests(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name) / "home"
        self.work = Path(folder.name) / "work"
        self.home.mkdir()
        self.work.mkdir()

    def type(self, *lines):
        """Type the lines, then whoami to prove that the shell is still alive, then exit"""
        environment = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), USER="student",
                           LOGNAME="student", USERNAME="student")
        result = subprocess.run([sys.executable, "-u", "-X", "utf8", str(PROGRAM), "--no-prompt"],
                                input="\n".join(lines + ("whoami", "exit")) + "\n", cwd=self.work, env=environment,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("Traceback", result.stdout)
        self.assertTrue(result.stdout.endswith("student\nExiting the shell.\n"), result.stdout)
        return result.stdout[:-len("student\nExiting the shell.\n")]

    def test_capital_letters_stay(self):
        self.assertEqual(self.type("echo Hello World"), "Hello World\n")
        self.type("mkdir MyFolder")
        self.assertEqual([item.name for item in self.work.iterdir()], ["MyFolder"])

    def test_built_in_names_work_in_any_case(self):
        self.assertEqual(self.type("ECHO hi"), "hi\n")

    def test_typing_mistakes_do_not_close_the_shell(self):
        for line in ("echo", "set abc", "set", "set =5", "&", "|", "ls |", "| ls", "echo hi >", "> >", "a & b", 'echo "x',
                     "nosuch", "nosuch > f.txt", "nosuch < f.txt", "nosuch &", "echo hi | nosuch", "cd nosuch", "mkdir",
                     "sort < missing.txt", "echo hi > missing/f.txt", "fg", "fg abc", "fg 999"):
            with self.subTest(line=line):
                output = self.type(line)
                self.assertTrue(line == "echo" and output == "\n" or output.startswith("Error: "), output)

    def test_unknown_background_command_does_not_open_a_second_shell(self):
        self.assertEqual(self.type("nosuch &").count("Error"), 1)

    def test_names_with_spaces(self):
        self.type('mkdir "two words"', "cd 'two words'", "echo inside > file.txt")
        self.assertEqual((self.work / "two words" / "file.txt").read_text(), "inside\n")

    def test_operators_inside_quotes_are_text(self):
        self.assertEqual(self.type('echo "a | b > c & d"'), "a | b > c & d\n")

    def test_variables(self):
        output = self.type("set name=Ali", "echo Hello $name", "echo '$name'", "set full=Ali Omar", "echo $full", "echo $none.")
        self.assertEqual(output, "Set name to Ali\nHello Ali\n$name\nSet full to Ali Omar\nAli Omar\n.\n")

    def test_programs_see_the_variables(self):
        output = self.type("set COLOUR=red", f"""{PYTHON} -c "import os; print(os.environ['COLOUR'])" """)
        self.assertIn("\nred\n", output)

    def test_redirection(self):
        output = self.type("echo one > f.txt", "echo two >> f.txt", f"{SHOW_INPUT} < f.txt", "help > help.txt")
        self.assertIn("ONE\nTWO", output)
        self.assertIn("Available commands", (self.work / "help.txt").read_text())

    def test_pipes(self):
        self.assertIn("HELLO", self.type(f"echo hello | {SHOW_INPUT}"))
        self.assertIn("HELLO", self.type(f"""{PYTHON} -c "print('hello')" | {SHOW_INPUT}"""))

    def test_pipe_with_redirection(self):
        self.assertEqual(self.type(f"echo hello | {SHOW_INPUT} | {SHOW_INPUT} > out.txt"), "")
        self.assertIn("HELLO", (self.work / "out.txt").read_text())

    def test_error_code_is_shown(self):
        self.assertIn("ended with error code 3", self.type(f'{PYTHON} -c "raise SystemExit(3)"'))

    def test_a_program_that_waits_for_typing_does_not_block_the_window(self):
        self.assertEqual(self.type(SHOW_INPUT, "echo next").split(), ["next"])

    def test_folders(self):
        output = self.type("mkdir a", "mkdir a", "cd a", "pwd", "cd ..", "cd")
        self.assertIn("Could not create the directory", output)
        self.assertEqual([Path(line).name for line in output.splitlines()[-2:]], ["a", "work"])

    def test_background(self):
        slow = f"""{PYTHON} -c "import time; time.sleep(1.5); open('done.txt', 'w')" """
        start = time.time()
        output = self.type(slow + "&", "jobs", "fg", "jobs")
        self.assertGreater(time.time() - start, 1.4)
        self.assertIn("is running in the background with PID", output)
        self.assertIn(": " + PYTHON, output)
        self.assertTrue(output.endswith("to the foreground.\nNo background jobs.\n"), output)
        self.assertTrue((self.work / "done.txt").exists())

    def test_background_pipe_to_file(self):
        self.type(f"echo hello | {SHOW_INPUT} > out.txt &", "fg")
        self.assertIn("HELLO", (self.work / "out.txt").read_text())

    def test_history(self):
        self.assertEqual(self.type("echo A", "history"), "A\n1: echo A\n2: history\n")
        self.assertIn("1: echo A\n", self.type("history"))
        self.assertIn("echo A", (self.home / ".python_shell_history").read_text())

    def test_arabic(self):
        self.assertEqual(self.type("echo سلام > ملف.txt"), "")
        self.assertEqual((self.work / "ملف.txt").read_text(encoding="utf-8"), "سلام\n")

    @unittest.skipUnless(WINDOWS, "Only on Windows")
    def test_windows_commands_and_paths(self):
        self.type("mkdir sub", "echo hi > sub\\file.txt", "copy sub\\file.txt sub\\copy.txt > nul", 'mkdir "a b"')
        self.assertEqual((self.work / "sub" / "copy.txt").read_text(), "hi\n")
        self.assertEqual(self.type("dir /b sub"), "copy.txt\nfile.txt\n")
        self.assertIn("hi", self.type("type sub\\file.txt"))

    @unittest.skipIf(WINDOWS, "Only on Linux and macOS")
    def test_backslash_keeps_a_space(self):
        self.type("mkdir two\\ words")
        self.assertTrue((self.work / "two words").is_dir())


class WindowTests(unittest.TestCase):

    def setUp(self):
        import tkinter
        try:
            self.root = tkinter.Tk()
        except tkinter.TclError:
            self.skipTest("There is no screen")
        import GUI
        self.gui = GUI
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with mock.patch.dict(os.environ, HOME=folder.name, USERPROFILE=folder.name):
            self.app = GUI.GUIApp(self.root)
        self.addCleanup(self.close)

    def close(self):
        try:
            self.app.on_close()
        except self.gui.tk.TclError:
            pass  # The window is already closed

    def type(self, line, expected):
        self.app.command_input.insert(0, line)
        self.app.send_command()
        return self.wait_for(expected)

    def wait_for(self, expected):
        end = time.time() + 10
        while time.time() < end:
            self.root.update()
            text = self.app.output_widget.get("1.0", "end")
            if expected in text:
                return text
            time.sleep(0.02)
        self.fail(f"{expected!r} is not in the window:\n{text}")

    def test_commands_and_mistakes(self):
        self.type("echo Hello World", "\nHello World\n")
        self.type("nosuch", "Error: Command 'nosuch' not found.")
        self.type("echo still here", "\nstill here\n")
        self.assertNotIn("Hello", self.type("clear", "Terminal cleared."))

    def test_the_window_says_when_the_shell_stops(self):
        self.type("echo ready", "\nready\n")
        self.app.process.kill()
        self.wait_for("The shell stopped")
        self.type("echo back", "\nback\n")

    def test_exit_closes_the_window(self):
        self.app.command_input.insert(0, "exit")
        self.app.send_command()
        end = time.time() + 10
        with self.assertRaises(self.gui.tk.TclError):
            while time.time() < end:
                self.root.update()
                self.root.winfo_exists()
                time.sleep(0.02)


if __name__ == "__main__":
    unittest.main()
