import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import scrolledtext


CLI_PROGRAM = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "windows_shell.py" if os.name == "nt" else "linux_shell.py")

class GUIApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Basic Shell GUI")
        self.root.geometry("800x600")
        

        self.output_widget = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, font=("Courier", 12))
        self.output_widget.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.output_widget.insert(tk.END, "Welcome to the Basic Shell........\n")
        self.output_widget.configure(state="disabled")  
        self.output_widget.config(bg="#121212", fg='#FFFFFF')

        self.command_input = tk.Entry(self.root, font=("Courier", 12))
        self.command_input.pack(fill=tk.X, padx=5, pady=5)
        self.command_input.bind("<Return>", self.send_command)
        self.command_input.focus()

        self.process = None
        self.output_lines = queue.Queue()
        self.start_cli()
        self.show_output()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def start_cli(self):

        try:
            self.process = subprocess.Popen(
                [sys.executable, "-u", "-X", "utf8", CLI_PROGRAM, "--no-prompt"],
                stdin=subprocess.PIPE,   
                stdout=subprocess.PIPE,  
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                bufsize=1,                
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            
            threading.Thread(target=self.read_output, args=(self.process,), daemon=True).start()
        except OSError as error:
            self.write(f"Error: the shell could not start. {error}\n")

    def read_output(self, process):
        """Runs in its own thread. Only the window's thread may change the window"""

        for line in process.stdout:
            self.output_lines.put(line)
        process.stdout.close()
        self.output_lines.put(process.wait())

    def show_output(self):

        while not self.output_lines.empty():
            line = self.output_lines.get()
            if isinstance(line, str):
                self.write(line)
            elif line == 0:
                self.root.destroy()  # The user typed exit
                return
            else:
                self.write(f"The shell stopped (code {line}). Your next command starts it again.\n")
        self.root.after(50, self.show_output)

    def write(self, text):

        self.output_widget.configure(state="normal")
        self.output_widget.insert(tk.END, text)
        self.output_widget.see(tk.END)
        self.output_widget.configure(state="disabled")

    def send_command(self, event=None):

        command = self.command_input.get().strip()
        if not command:
            return 
        self.command_input.delete(0, tk.END)

        if command.lower() == "clear":
            self.output_widget.configure(state="normal")
            self.output_widget.delete(1.0, tk.END)  
            self.output_widget.configure(state="disabled")
            self.write("Terminal cleared.\n")
            return

        self.write(f"Command> {command}\n")
        if self.process is None or self.process.poll() is not None:
            self.start_cli()
        try:
            if self.process:
                self.process.stdin.write(command + "\n")
                self.process.stdin.flush()
        except OSError:
            self.write("Error: the shell did not receive the command. Please try again.\n")

    def on_close(self):

        if self.process and self.process.poll() is None:
            try:
                self.process.stdin.close()  # The shell saves its history and ends
                self.process.wait(1)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                self.process.wait()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = GUIApp(root)
    root.mainloop()
