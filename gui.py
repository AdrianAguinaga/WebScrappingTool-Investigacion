import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import subprocess
import threading
import os
import sys
import yaml
import time
from pathlib import Path

# Important inner imports to query db
sys.path.append(str(Path(__file__).parent.resolve() / "src"))
try:
    from wscrap.config import get_settings
    from wscrap.storage.db import Db
except ImportError:
    pass # If we fail, the progress DB polling simply won't work

# Paths to figure out available topics
BASE_DIR = Path(__file__).parent.resolve()
CONFIG_SEEDS_DIR = BASE_DIR / "config" / "seeds"

def get_available_topics():
    topics = []
    if CONFIG_SEEDS_DIR.exists():
        for f in CONFIG_SEEDS_DIR.glob("*.yaml"):
            if f.name != "social.yaml":
                topics.append(f.stem)
    return topics

class WScrapGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("WebScrappingTool GUI")
        self.root.geometry("850x700")
        
        self.python_exe = sys.executable
        venv_python = BASE_DIR / ".venv" / "Scripts" / "python.exe"
        if venv_python.exists():
            self.python_exe = str(venv_python)
        
        self.process = None
        self.is_running = False

        self.create_widgets()

    def create_widgets(self):
        # Top Frame for controls
        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill=tk.X)

        # Topic selection
        ttk.Label(top_frame, text="Topic:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.topic_var = tk.StringVar()
        self.topic_combo = ttk.Combobox(top_frame, textvariable=self.topic_var, state="normal", width=25)
        self.refresh_topics()
        self.topic_combo.grid(row=0, column=1, padx=5, pady=5, sticky="w")

        # Edit/Add URLs button
        self.add_urls_btn = ttk.Button(top_frame, text="➕ Add/Edit Topic URLs (Seeds)", command=self.open_url_manager)
        self.add_urls_btn.grid(row=0, column=2, padx=10, pady=5, sticky="w")

        # Clear Database button
        self.clear_db_btn = ttk.Button(top_frame, text="🗑️ Clear Data for Topic", command=self.clear_database)
        self.clear_db_btn.grid(row=0, column=3, padx=10, pady=5, sticky="w")

        # Command selection
        ttk.Label(top_frame, text="Command:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.cmd_var = tk.StringVar()
        self.cmd_combo = ttk.Combobox(top_frame, textvariable=self.cmd_var, state="readonly", width=25)
        self.cmd_combo['values'] = ("discover", "extract", "fallback", "run-all", "stats", "export")
        self.cmd_combo.current(3) # Default to run-all
        self.cmd_combo.grid(row=1, column=1, padx=5, pady=5, sticky="w")
        self.cmd_combo.bind("<<ComboboxSelected>>", self.on_command_change)

        # Sources Frame (only for discover and run-all)
        self.sources_frame = ttk.LabelFrame(top_frame, text="Sources to Search", padding=5)
        self.sources_frame.grid(row=2, column=0, columnspan=3, pady=5, sticky="ew")
        
        ttk.Label(self.sources_frame, text="(Only check 'Seeds' if you just want to use the URLs you provided)").grid(row=0, column=0, columnspan=5, sticky='w')
        
        self.source_vars = {
            "seeds": tk.BooleanVar(value=True),
            "feeds": tk.BooleanVar(value=False),
            "sitemaps": tk.BooleanVar(value=False),
            "search": tk.BooleanVar(value=False),
            "social": tk.BooleanVar(value=False),
        }
        
        col = 0
        for src, var in self.source_vars.items():
            ttk.Checkbutton(self.sources_frame, text=src.capitalize(), variable=var).grid(row=1, column=col, padx=10, pady=2)
            col += 1

        # Export Output File (only for export command)
        self.export_lbl = ttk.Label(top_frame, text="Export File:")
        self.export_var = tk.StringVar(value="data/exports/output.jsonl")
        self.export_entry = ttk.Entry(top_frame, textvariable=self.export_var, width=30)
        self.export_lbl.grid(row=1, column=3, padx=15, pady=5, sticky="w")
        self.export_entry.grid(row=1, column=4, padx=5, pady=5, sticky="w")
        self.export_lbl.grid_remove()
        self.export_entry.grid_remove()

        # Run Button
        self.run_btn = ttk.Button(top_frame, text="🚀 Run Command", command=self.run_command)
        self.run_btn.grid(row=3, column=0, columnspan=3, pady=10)

        # Progress bar frame
        prog_frame = ttk.Frame(self.root, padding=10)
        prog_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.prog_label = ttk.Label(prog_frame, text="Progress: Ready")
        self.prog_label.pack(side=tk.LEFT)
        
        self.prog_time_label = ttk.Label(prog_frame, text="ETA: --")
        self.prog_time_label.pack(side=tk.RIGHT)
        
        self.prog_bar = ttk.Progressbar(prog_frame, mode='determinate', length=100)
        self.prog_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=5)

        # Text area for output logs
        self.log_area = scrolledtext.ScrolledText(self.root, state='disabled', wrap='word', bg='black', fg='lightgreen', font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)


    def refresh_topics(self):
        topics = get_available_topics()
        self.topic_combo['values'] = topics
        if topics and not self.topic_var.get():
            self.topic_combo.current(0)
            
    def open_url_manager(self):
        manager_win = tk.Toplevel(self.root)
        manager_win.title("Add or Edit Topic URLs")
        manager_win.geometry("500x450")
        manager_win.grab_set() # Modal
        
        ttk.Label(manager_win, text="Topic Name:").pack(pady=(10, 0), padx=10, anchor="w")
        
        top_name_var = tk.StringVar()
        current_topic = self.topic_var.get().strip()
        if current_topic:
            top_name_var.set(current_topic)
            
        top_entry = ttk.Entry(manager_win, textvariable=top_name_var, width=40)
        top_entry.pack(pady=5, padx=10, anchor="w")
        
        ttk.Label(manager_win, text="URLs (one per line):").pack(pady=(10, 0), padx=10, anchor="w")
        
        url_text = scrolledtext.ScrolledText(manager_win, width=60, height=15)
        url_text.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

        if current_topic:
            topic_file = CONFIG_SEEDS_DIR / f"{current_topic}.yaml"
            if topic_file.exists():
                try:
                    with open(topic_file, "r", encoding="utf-8") as f:
                        data = yaml.safe_load(f)
                        if data and current_topic in data:
                            urls = data[current_topic]
                            if isinstance(urls, list):
                                url_text.insert(tk.END, "\n".join(urls))
                except Exception as e:
                    messagebox.showwarning("Warning", f"Could not load existing file: {e}")

        def save_urls():
            topic = top_name_var.get().strip()
            if not topic:
                messagebox.showerror("Error", "Topic name is required.", parent=manager_win)
                return
                
            raw_urls = url_text.get(1.0, tk.END).strip().split('\n')
            urls = [u.strip() for u in raw_urls if u.strip()]
            
            if not urls:
                messagebox.showerror("Error", "Please enter at least one URL.", parent=manager_win)
                return
            
            CONFIG_SEEDS_DIR.mkdir(parents=True, exist_ok=True)
            topic_file = CONFIG_SEEDS_DIR / f"{topic}.yaml"
            
            data = {topic: urls}
            try:
                with open(topic_file, "w", encoding="utf-8") as f:
                    f.write(f"# Auto-generated seeds for topic '{topic}'\n")
                    yaml.dump(data, f, default_flow_style=False, sort_keys=False)
                
                self.topic_var.set(topic)
                self.refresh_topics()
                messagebox.showinfo("Success", f"Saved {len(urls)} URLs to {topic}.yaml\n\nTip: To ONLY run these URLs, uncheck everything except 'Seeds' in Sources.", parent=manager_win)
                manager_win.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save file: {e}", parent=manager_win)
                
        btn_frame = ttk.Frame(manager_win)
        btn_frame.pack(pady=10)
        
        ttk.Button(btn_frame, text="Save Topic URLs", command=save_urls).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=manager_win.destroy).pack(side=tk.LEFT, padx=5)

    def on_command_change(self, event=None):
        cmd = self.cmd_var.get()
        if cmd == "export":
            self.export_lbl.grid()
            self.export_entry.grid()
        else:
            self.export_lbl.grid_remove()
            self.export_entry.grid_remove()
            
        if cmd in ("discover", "run-all"):
            self.sources_frame.grid()
        else:
            self.sources_frame.grid_remove()

    def clear_database(self):
        topic = self.topic_var.get().strip()
        if not topic:
            messagebox.showerror("Error", "Please select a topic to clear.")
            return
            
        if not messagebox.askyesno("Confirm", f"This will delete all progress data for '{topic}' from the database. The raw download files will remain, but the queue will start from scratch.\n\nContinue?"):
            return
            
        try:
            from wscrap.config import get_settings
            import sqlite3
            s = get_settings()
            db_path = s.sqlite_file
            if Path(db_path).exists():
                with sqlite3.connect(db_path) as conn:
                    conn.execute("DELETE FROM urls WHERE topic=?", (topic,))
                    conn.execute("DELETE FROM runs WHERE topic=?", (topic,))
                messagebox.showinfo("Success", f"Database cleared for topic: {topic}\nYou can now run a fresh extraction.", parent=self.root)
            else:
                messagebox.showinfo("Wait", "Database file does not exist yet. Nothing to clear.", parent=self.root)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to clear database: {e}", parent=self.root)

    def log_message(self, msg):
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, msg)
        self.log_area.configure(state='disabled')
        self.log_area.see(tk.END)

    def run_command(self):
        if self.process and self.process.poll() is None:
            messagebox.showwarning("Warning", "A command is already running!")
            return

        topic = self.topic_var.get().strip()
        if not topic:
            messagebox.showerror("Error", "Please select or type a topic.")
            return

        cmdName = self.cmd_var.get()
        args = [self.python_exe, "-m", "wscrap.cli", cmdName]

        if cmdName != "stats":
             args.extend(["--topic", topic])
        elif topic:
             args.extend(["--topic", topic])

        if cmdName in ("discover", "run-all"):
            # Format sources string based on selection
            sources_list = [src for src, var in self.source_vars.items() if var.get()]
            if not sources_list:
                messagebox.showerror("Error", "Please select at least one source (e.g. Seeds).")
                return
            args.extend(["--sources", ",".join(sources_list)])

        if cmdName == "export":
            out_file = self.export_var.get().strip()
            if not out_file:
                messagebox.showerror("Error", "Please provide an export file path.")
                return
            args.extend(["--out", os.path.abspath(out_file)])

        self.log_area.configure(state='normal')
        self.log_area.delete(1.0, tk.END)
        self.log_area.configure(state='disabled')
        
        self.log_message(f"Executing: {' '.join(args)}\n")
        self.log_message("-" * 60 + "\n")

        self.run_btn.config(state="disabled")
        
        # Reset progress bar state
        self.prog_bar['value'] = 0
        self.prog_bar.config(mode='determinate')
        self.prog_label.config(text="Progress: Starting...")
        self.prog_time_label.config(text="ETA: --")
        self.is_running = True

        thread = threading.Thread(target=self._execute_process, args=(args, topic))
        thread.daemon = True
        thread.start()
        
        # Poller thread for DB progress
        poll_thread = threading.Thread(target=self._poll_progress, args=(topic,))
        poll_thread.daemon = True
        poll_thread.start()

    def _poll_progress(self, topic):
        try:
            from wscrap.config import get_settings
            from wscrap.storage.db import Db
            settings = get_settings()
            db = Db(settings.sqlite_file)
        except Exception:
            return # Missing deps or not in right root

        start_time = time.time()
        initial_stats = None

        while self.is_running:
            time.sleep(1)
            try:
                stats = db.stats(topic)
            except Exception:
                continue

            pending = stats.get('pending', 0)
            ok = stats.get('ok', 0)
            failed = stats.get('failed', 0)
            needs_fb = stats.get('needs_fallback', 0)
            
            total_processed = ok + failed + needs_fb
            total = pending + total_processed
            
            if total > 0:
                progress = (total_processed / total) * 100
                self.root.after(0, lambda p=progress, t=total_processed, tot=total: self.prog_bar.config(value=p) or self.prog_label.config(text=f"Progress: {t}/{tot} URLs {p:.1f}%"))
                
                # Estimate time
                elapsed = time.time() - start_time
                if progress > 0 and progress < 100:
                    total_time_est = elapsed / (progress / 100)
                    rem_time = max(0, total_time_est - elapsed)
                    m, s = divmod(int(rem_time), 60)
                    self.root.after(0, lambda mm=m, ss=s: self.prog_time_label.config(text=f"ETA: {mm}:{ss:02d}"))
                elif progress >= 100:
                    self.root.after(0, lambda: self.prog_time_label.config(text="ETA: 0:00"))
            else:
                self.root.after(0, lambda: self.prog_bar.config(mode='indeterminate'))
                self.root.after(0, lambda: self.prog_bar.start(10) if total == 0 else self.prog_bar.stop())
                self.root.after(0, lambda: self.prog_label.config(text="Progress: Discovering/Waiting..."))

    def _execute_process(self, args, topic):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        
        try:
            self.process = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=str(BASE_DIR),
                env=env,
                encoding='utf-8',
                errors='replace'
            )
            
            for line in self.process.stdout:
                self.root.after(0, self.log_message, line)

            self.process.wait()
            self.is_running = False
            self.root.after(0, self.prog_bar.stop)
            self.root.after(0, lambda: self.prog_bar.config(value=100, mode='determinate'))
            self.root.after(0, lambda: self.prog_label.config(text="Progress: Done."))
            self.root.after(0, lambda: self.prog_time_label.config(text="ETA: 0:00"))
            self.root.after(0, self.log_message, f"\nProcess finished with exit code {self.process.returncode}\n")
        except Exception as e:
            self.is_running = False
            self.root.after(0, self.log_message, f"\nError executing process: {e}\n")
        finally:
            self.root.after(0, lambda: self.run_btn.config(state="normal"))

if __name__ == "__main__":
    root = tk.Tk()
    app = WScrapGUI(root)
    root.mainloop()

