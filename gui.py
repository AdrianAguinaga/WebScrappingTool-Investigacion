import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import subprocess
import threading
import os
import sys
import yaml
import time
import csv
import json
from pathlib import Path

sys.path.append(str(Path(__file__).parent.resolve() / "src"))
try:
    from wscrap.config import get_settings
    from wscrap.storage.db import Db
except ImportError:
    pass 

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
        self.root.title("WebScrappingTool GUI - Alto Contraste y Letras Grandes")
        # Ventana más grande para acomodar fuentes enormes
        self.root.geometry("1400x1200")
        try:
            self.root.state("zoomed") # Maximiza la ventana en Windows
        except:
            pass
        
        # --- ESTILO GLOBAL DE ACCESIBILIDAD ---
        style = ttk.Style(self.root)
        try:
            style.theme_use('clam')  
        except:
            pass
            
        LARGE_FONT = ('Segoe UI', 16)
        BOLD_FONT = ('Segoe UI', 16, 'bold')
        
        style.configure('.', font=LARGE_FONT)
        style.configure('Treeview', font=('Segoe UI', 14), rowheight=45)
        style.configure('Treeview.Heading', font=BOLD_FONT)
        style.configure('TButton', font=BOLD_FONT, padding=10)
        style.configure('TLabel', font=LARGE_FONT)
        style.configure('TLabelframe.Label', font=BOLD_FONT)
        style.configure('TCheckbutton', font=LARGE_FONT)
        style.configure('TNotebook.Tab', font=BOLD_FONT, padding=[10, 5])
        
        self.LARGE_FONT = LARGE_FONT
        self.log_font = ("Consolas", 14)
        
        self.python_exe = sys.executable
        venv_python = BASE_DIR / ".venv" / "Scripts" / "python.exe"
        if venv_python.exists():
            self.python_exe = str(venv_python)
        
        self.process = None
        self.is_running = False
        self.csv_processing = False
        self.t3_processing = False

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.tab1 = ttk.Frame(self.notebook)
        self.notebook.add(self.tab1, text="Standard Pipeline")

        self.tab2 = ttk.Frame(self.notebook)
        self.notebook.add(self.tab2, text="CSV Automático (Fijo)")
        
        self.tab3 = ttk.Frame(self.notebook)
        self.notebook.add(self.tab3, text="CSV Avanzado (Mapeo Flexible)")

        self.create_widgets_tab1()
        self.create_widgets_tab2()
        self.create_widgets_tab3()

    # ================== TAB 1: STANDARD PIPELINE ==================
    def create_widgets_tab1(self):
        parent = self.tab1
        top_frame = ttk.Frame(parent, padding=20)
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Topic:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.topic_var = tk.StringVar()
        self.topic_combo = ttk.Combobox(top_frame, textvariable=self.topic_var, state="normal", width=25, font=self.LARGE_FONT)
        self.refresh_topics()
        self.topic_combo.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        self.add_urls_btn = ttk.Button(top_frame, text="➕ Agregar URLs", command=self.open_url_manager)
        self.add_urls_btn.grid(row=0, column=2, padx=10, pady=10, sticky="w")

        self.clear_db_btn = ttk.Button(top_frame, text="🗑️ Borrar DB del Topic", command=self.clear_database)
        self.clear_db_btn.grid(row=0, column=3, padx=10, pady=10, sticky="w")

        ttk.Label(top_frame, text="Command:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.cmd_var = tk.StringVar()
        self.cmd_combo = ttk.Combobox(top_frame, textvariable=self.cmd_var, state="readonly", width=25, font=self.LARGE_FONT)
        self.cmd_combo['values'] = ("discover", "extract", "fallback", "run-all", "stats", "export")
        self.cmd_combo.current(3)
        self.cmd_combo.grid(row=1, column=1, padx=10, pady=10, sticky="w")
        self.cmd_combo.bind("<<ComboboxSelected>>", self.on_command_change)

        self.sources_frame = ttk.LabelFrame(top_frame, text="Sources to Search", padding=10)
        self.sources_frame.grid(row=2, column=0, columnspan=4, pady=10, sticky="ew")
        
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
            ttk.Checkbutton(self.sources_frame, text=src.capitalize(), variable=var).grid(row=1, column=col, padx=15, pady=10)
            col += 1

        self.export_lbl = ttk.Label(top_frame, text="Export File:")
        self.export_var = tk.StringVar(value="data/exports/output.jsonl")
        self.export_entry = ttk.Entry(top_frame, textvariable=self.export_var, width=30, font=self.LARGE_FONT)
        self.export_lbl.grid(row=1, column=2, padx=15, pady=10, sticky="w")
        self.export_entry.grid(row=1, column=3, padx=10, pady=10, sticky="w")
        self.export_lbl.grid_remove()
        self.export_entry.grid_remove()

        self.run_btn = ttk.Button(top_frame, text="🚀 Run Command", command=self.run_command)
        self.run_btn.grid(row=3, column=0, columnspan=4, pady=20)

        prog_frame = ttk.Frame(parent, padding=20)
        prog_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.prog_label = ttk.Label(prog_frame, text="Progress: Ready", font=('Segoe UI', 16, 'bold'))
        self.prog_label.pack(side=tk.LEFT)
        
        self.prog_time_label = ttk.Label(prog_frame, text="ETA: --", font=('Segoe UI', 16, 'bold'))
        self.prog_time_label.pack(side=tk.RIGHT)
        
        self.prog_bar = ttk.Progressbar(prog_frame, mode='determinate', length=200)
        self.prog_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=10)

        self.log_area = scrolledtext.ScrolledText(parent, state='disabled', wrap='word', bg='#1E1E1E', fg='#00FF00', font=self.log_font)
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

    # ... Tab 1 Logic ...
    def refresh_topics(self):
        topics = get_available_topics()
        self.topic_combo['values'] = topics
        if topics and not self.topic_var.get():
            self.topic_combo.current(0)
            
    def open_url_manager(self):
        manager_win = tk.Toplevel(self.root)
        manager_win.title("Add or Edit Topic URLs")
        manager_win.geometry("800x600")
        manager_win.grab_set()
        
        ttk.Label(manager_win, text="Topic Name:", font=self.LARGE_FONT).pack(pady=(20, 0), padx=20, anchor="w")
        top_name_var = tk.StringVar(value=self.topic_var.get().strip())
        ttk.Entry(manager_win, textvariable=top_name_var, width=40, font=self.LARGE_FONT).pack(pady=10, padx=20, anchor="w")
        
        ttk.Label(manager_win, text="URLs (one per line):", font=self.LARGE_FONT).pack(pady=(20, 0), padx=20, anchor="w")
        url_text = scrolledtext.ScrolledText(manager_win, width=60, height=15, font=self.LARGE_FONT)
        url_text.pack(pady=10, padx=20, fill=tk.BOTH, expand=True)

        if top_name_var.get():
            topic_file = CONFIG_SEEDS_DIR / f"{top_name_var.get()}.yaml"
            if topic_file.exists():
                try:
                    with open(topic_file, "r", encoding="utf-8") as f:
                        data = yaml.safe_load(f)
                        if data and top_name_var.get() in data:
                            vals = data[top_name_var.get()]
                            if isinstance(vals, list): url_text.insert(tk.END, "\n".join(vals))
                except Exception:
                    pass

        def save_urls():
            topic = top_name_var.get().strip()
            if not topic: return
            raw_urls = url_text.get(1.0, tk.END).strip().split('\n')
            urls = [u.strip() for u in raw_urls if u.strip()]
            if not urls: return
            CONFIG_SEEDS_DIR.mkdir(parents=True, exist_ok=True)
            topic_file = CONFIG_SEEDS_DIR / f"{topic}.yaml"
            data = {topic: urls}
            try:
                with open(topic_file, "w", encoding="utf-8") as f:
                    f.write(f"# Auto-generated seeds for topic '{topic}'\n")
                    yaml.dump(data, f, default_flow_style=False, sort_keys=False)
                self.topic_var.set(topic)
                self.refresh_topics()
                manager_win.destroy()
            except Exception: pass

        btn_frame = ttk.Frame(manager_win)
        btn_frame.pack(pady=20)
        ttk.Button(btn_frame, text="Save", command=save_urls).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Cancel", command=manager_win.destroy).pack(side=tk.LEFT, padx=10)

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
        if not topic: return
        if not messagebox.askyesno("Confirm", "Delete all progress data for this topic?"): return
        try:
            from wscrap.config import get_settings
            import sqlite3
            s = get_settings()
            db_path = s.sqlite_file
            if Path(db_path).exists():
                with sqlite3.connect(db_path) as conn:
                    conn.execute("DELETE FROM urls WHERE topic=?", (topic,))
                    conn.execute("DELETE FROM runs WHERE topic=?", (topic,))
                messagebox.showinfo("Success", "Cleared.")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def log_message(self, msg):
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, msg)
        self.log_area.configure(state='disabled')
        self.log_area.see(tk.END)

    def run_command(self):
        if self.process and self.process.poll() is None: return
        topic = self.topic_var.get().strip()
        if not topic: return
        cmdName = self.cmd_var.get()
        args = [self.python_exe, "-m", "wscrap.cli", cmdName]
        if cmdName != "stats": args.extend(["--topic", topic])
        elif topic: args.extend(["--topic", topic])

        if cmdName in ("discover", "run-all"):
            sources_list = [src for src, var in self.source_vars.items() if var.get()]
            if not sources_list: return
            args.extend(["--sources", ",".join(sources_list)])

        if cmdName == "export":
            args.extend(["--out", os.path.abspath(self.export_var.get().strip())])

        self.log_area.configure(state='normal')
        self.log_area.delete(1.0, tk.END)
        self.log_area.configure(state='disabled')
        self.run_btn.config(state="disabled")
        self.prog_bar['value'] = 0
        self.is_running = True

        threading.Thread(target=self._execute_process, args=(args, topic), daemon=True).start()
        threading.Thread(target=self._poll_progress, args=(topic,), daemon=True).start()

    def _poll_progress(self, topic):
        try:
            from wscrap.config import get_settings
            from wscrap.storage.db import Db
            db = Db(get_settings().sqlite_file)
        except Exception: return
        start_time = time.time()

        while self.is_running:
            time.sleep(1)
            try: stats = db.stats(topic)
            except: continue
            total_processed = stats.get('ok',0) + stats.get('failed',0) + stats.get('needs_fallback',0)
            total = stats.get('pending',0) + total_processed
            
            if total > 0:
                p = (total_processed / total) * 100
                self.root.after(0, lambda p=p, t=total_processed, tot=total: self.prog_bar.config(value=p) or self.prog_label.config(text=f"Progress: {t}/{tot} ({p:.1f}%)"))
            else:
                self.root.after(0, lambda: self.prog_bar.config(mode='indeterminate'))

    def _execute_process(self, args, topic):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            self.process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=str(BASE_DIR), env=env, encoding='utf-8', errors='replace')
            for line in self.process.stdout: self.root.after(0, self.log_message, line)
            self.process.wait()
            self.root.after(0, lambda: self.prog_bar.config(value=100, mode='determinate') or self.prog_label.config(text="Done."))
        except Exception:
            pass
        finally:
            self.is_running = False
            self.root.after(0, lambda: self.run_btn.config(state="normal"))

    # ================== TAB 2: CSV NORMAL ==================
    def create_widgets_tab2(self):
        parent = self.tab2
        top_frame = ttk.Frame(parent, padding=20)
        top_frame.pack(fill=tk.X)
        
        ttk.Label(top_frame, text="Input CSV File:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.in_csv_var = tk.StringVar(value="")
        ttk.Entry(top_frame, textvariable=self.in_csv_var, width=50, font=self.LARGE_FONT).grid(row=0, column=1, padx=10, pady=10)
        ttk.Button(top_frame, text="Browse...", command=self.browse_in_csv).grid(row=0, column=2, padx=10, pady=10)

        ttk.Label(top_frame, text="Output CSV File:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.out_csv_var = tk.StringVar(value=str(BASE_DIR / "data/exports/procesado.csv"))
        ttk.Entry(top_frame, textvariable=self.out_csv_var, width=50, font=self.LARGE_FONT).grid(row=1, column=1, padx=10, pady=10)
        ttk.Button(top_frame, text="Browse...", command=self.browse_out_csv).grid(row=1, column=2, padx=10, pady=10)

        btn_frame = ttk.Frame(top_frame)
        btn_frame.grid(row=2, column=1, pady=20)
        
        self.csv_run_btn = ttk.Button(btn_frame, text="▶ Start Processing", command=self.start_csv_processing)
        self.csv_run_btn.pack(side=tk.LEFT, padx=10)
        
        self.csv_stop_btn = ttk.Button(btn_frame, text="⏹ Stop", command=self.stop_csv_processing, state="disabled")
        self.csv_stop_btn.pack(side=tk.LEFT, padx=10)
        
        self.t2_clean_text = tk.BooleanVar(value=True)
        ttk.Checkbutton(btn_frame, text="Limpiar texto (quitar saltos de línea y múltiples espacios)", variable=self.t2_clean_text).pack(side=tk.LEFT, padx=10)
        
        tree_frame = ttk.Frame(parent, padding=20)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        columns = ("row", "url", "year", "status", "text")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.tree.heading("row", text="Row #")
        self.tree.heading("url", text="URL (Col I)")
        self.tree.heading("year", text="Year (Col N)")
        self.tree.heading("status", text="Status")
        self.tree.heading("text", text="Extracted Text (Col AR)")

        self.tree.column("row", width=80, anchor="center")
        self.tree.column("url", width=300)
        self.tree.column("year", width=120, anchor="center")
        self.tree.column("status", width=200)
        self.tree.column("text", width=400)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(fill=tk.BOTH, expand=True)

    def browse_in_csv(self):
        f = filedialog.askopenfilename(title="Select Input CSV", filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if f: self.in_csv_var.set(f)

    def browse_out_csv(self):
        f = filedialog.asksaveasfilename(title="Save Output CSV As", defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if f: self.out_csv_var.set(f)

    def start_csv_processing(self):
        in_path = self.in_csv_var.get()
        out_path = self.out_csv_var.get()
        if not in_path or not os.path.exists(in_path): return
        if not out_path: return

        self.csv_processing = True
        self.csv_run_btn.config(state="disabled")
        self.csv_stop_btn.config(state="normal")
        
        for item in self.tree.get_children():
            self.tree.delete(item)

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._process_csv_thread, args=(in_path, out_path), daemon=True).start()

    def stop_csv_processing(self):
        self.csv_processing = False

    def _process_csv_thread(self, in_path, out_path):
        try:
            import trafilatura
            with open(in_path, mode="r", encoding="utf-8-sig", errors="replace") as f_in, \
                 open(out_path, mode="w", encoding="utf-8-sig", newline="", errors="replace") as f_out:
                
                reader = csv.reader(f_in)
                writer = csv.writer(f_out)
                try: header = next(reader)
                except StopIteration: return
                
                while len(header) <= 43: header.append(f"Col_{len(header) + 1}")
                header[43] = "Extracted_Text_AR"
                writer.writerow(header)

                row_idx = 2
                for row in reader:
                    if not self.csv_processing: break
                    while len(row) <= 43: row.append("")
                    url = row[8].strip() if len(row) > 8 else ""
                    existing_year = row[13].strip() if len(row) > 13 else ""
                    status = "Skipped"
                    extracted_text = ""
                    new_year = existing_year
                    
                    if url and (url.startswith("http://") or url.startswith("https://")):
                        item_id = self.tree.insert("", tk.END, values=(row_idx, url, existing_year, "Downloading...", ""))
                        self.tree.yview_moveto(1)
                        try:
                            downloaded = trafilatura.fetch_url(url)
                            if downloaded:
                                result = trafilatura.extract(
                                    downloaded, 
                                    output_format="json",
                                    include_images=False,
                                    include_links=False,
                                    include_comments=False,
                                    favor_precision=True
                                )
                                if result:
                                    data = json.loads(result)
                                    extracted_text = data.get("text", "")
                                    if self.t2_clean_text.get():
                                        extracted_text = self._clean_extracted_text(extracted_text)
                                    if not existing_year:
                                        date_str = data.get("date", "")
                                        if date_str:
                                            new_year = date_str[:4]
                                            row[13] = new_year
                                    status = "Success"
                                else: status = "Error: No text"
                            else: status = "Error: Fetch failed"
                        except Exception as e: status = "Error"
                        row[43] = extracted_text
                        snippet = extracted_text.replace('\n', ' ')[:100]
                        self.tree.item(item_id, values=(row_idx, url, new_year, status, snippet))
                    else:
                        self.tree.insert("", tk.END, values=(row_idx, url, existing_year, "Invalid URL", ""))
                        
                    writer.writerow(row)
                    f_out.flush()
                    row_idx += 1
        except Exception: pass
        finally:
            self.csv_processing = False
            self.root.after(0, lambda: self.csv_run_btn.config(state="normal"))
            self.root.after(0, lambda: self.csv_stop_btn.config(state="disabled"))


    # ================== TAB 3: CSV AVANZADO (MAPEADOR FLEXIBLE) ==================
    def create_widgets_tab3(self):
        parent = self.tab3
        top_frame = ttk.Frame(parent, padding=20)
        top_frame.pack(fill=tk.X)
        
        # 1. Archivos
        ttk.Label(top_frame, text="Input CSV File:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.t3_in_csv_var = tk.StringVar()
        ttk.Entry(top_frame, textvariable=self.t3_in_csv_var, width=50, font=self.LARGE_FONT).grid(row=0, column=1, padx=10, pady=10)
        ttk.Button(top_frame, text="Browse...", command=self.browse_in_csv_t3).grid(row=0, column=2, padx=10, pady=10)

        ttk.Label(top_frame, text="Output CSV File:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.t3_out_csv_var = tk.StringVar(value=str(BASE_DIR / "data/exports/avanzado.csv"))
        ttk.Entry(top_frame, textvariable=self.t3_out_csv_var, width=50, font=self.LARGE_FONT).grid(row=1, column=1, padx=10, pady=10)
        ttk.Button(top_frame, text="Browse...", command=self.browse_out_csv_t3).grid(row=1, column=2, padx=10, pady=10)

        # 2. Boton Leer Columnas
        self.load_cols_btn = ttk.Button(top_frame, text="Desplegar Columnas", command=self.load_csv_headers_t3)
        self.load_cols_btn.grid(row=2, column=1, pady=15, sticky="w")

        # 3. Mapeador
        map_frame = ttk.LabelFrame(top_frame, text="Mapeo de Columnas", padding=15)
        map_frame.grid(row=3, column=0, columnspan=3, pady=10, sticky="ew")

        ttk.Label(map_frame, text="Columna con URLs:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.t3_url_col_var = tk.StringVar()
        self.t3_url_col_combo = ttk.Combobox(map_frame, textvariable=self.t3_url_col_var, state="readonly", width=40, font=self.LARGE_FONT)
        self.t3_url_col_combo.grid(row=0, column=1, padx=10, pady=10)

        ttk.Label(map_frame, text="Columna para Año (Opcional):").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.t3_year_col_var = tk.StringVar()
        self.t3_year_col_combo = ttk.Combobox(map_frame, textvariable=self.t3_year_col_var, state="readonly", width=40, font=self.LARGE_FONT)
        self.t3_year_col_combo.grid(row=1, column=1, padx=10, pady=10)

        # 4. Filtro de Errores
        self.t3_filter_errors = tk.BooleanVar(value=True)
        ttk.Checkbutton(map_frame, text="Ignorar/Borrar final si hubo ERROR (Filter out)", variable=self.t3_filter_errors).grid(row=2, column=0, padx=10, pady=20, sticky="w")

        self.t3_clean_text = tk.BooleanVar(value=True)
        ttk.Checkbutton(map_frame, text="Limpiar texto (quitar saltos de línea y múltiples espacios)", variable=self.t3_clean_text).grid(row=2, column=1, padx=10, pady=20, sticky="w")

        # 5. Controles Run
        btn_frame = ttk.Frame(top_frame)
        btn_frame.grid(row=4, column=1, pady=20)
        
        self.t3_run_btn = ttk.Button(btn_frame, text="▶ Start Processing", command=self.start_t3_processing)
        self.t3_run_btn.pack(side=tk.LEFT, padx=10)
        
        self.t3_stop_btn = ttk.Button(btn_frame, text="⏹ Stop", command=self.stop_t3_processing, state="disabled")
        self.t3_stop_btn.pack(side=tk.LEFT, padx=10)
        
        # 6. Treeview
        tree_frame = ttk.Frame(parent, padding=20)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        columns = ("row", "url", "year", "status", "text")
        self.t3_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.t3_tree.heading("row", text="Row #")
        self.t3_tree.heading("url", text="URL")
        self.t3_tree.heading("year", text="Year")
        self.t3_tree.heading("status", text="Status")
        self.t3_tree.heading("text", text="Extracted Text")

        self.t3_tree.column("row", width=80, anchor="center")
        self.t3_tree.column("url", width=300)
        self.t3_tree.column("year", width=120, anchor="center")
        self.t3_tree.column("status", width=200)
        self.t3_tree.column("text", width=400)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.t3_tree.yview)
        self.t3_tree.configure(yscroll=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.t3_tree.pack(fill=tk.BOTH, expand=True)

        self.t3_headers = []

    def browse_in_csv_t3(self):
        f = filedialog.askopenfilename(title="Select Input CSV", filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if f: 
            self.t3_in_csv_var.set(f)
            self.load_csv_headers_t3()

    def browse_out_csv_t3(self):
        f = filedialog.asksaveasfilename(title="Save Output CSV As", defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if f: self.t3_out_csv_var.set(f)

    def load_csv_headers_t3(self):
        in_path = self.t3_in_csv_var.get()
        if not in_path or not os.path.exists(in_path):
            messagebox.showerror("Error", "Please select a valid input CSV file first.")
            return

        try:
            with open(in_path, mode="r", encoding="utf-8-sig", errors="replace") as f:
                reader = csv.reader(f)
                headers = next(reader)
                
            self.t3_headers = [f"Col_{i}: {h}" if h else f"Col_{i}: [Empty]" for i, h in enumerate(headers)]
            
            self.t3_url_col_combo['values'] = self.t3_headers
            self.t3_year_col_combo['values'] = ["-- NINGUNA --"] + self.t3_headers
            
            if len(self.t3_headers) > 0:
                self.t3_url_col_combo.current(0)
            if len(self.t3_headers) > 0:
                self.t3_year_col_combo.current(0)
                
            messagebox.showinfo("Listo", "Cabeceras cargadas correctamente. Por favor selecciona tu columna URL.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read CSV headers: {e}")

    def start_t3_processing(self):
        in_path = self.t3_in_csv_var.get()
        out_path = self.t3_out_csv_var.get()
        url_col_sel = self.t3_url_col_var.get()
        year_col_sel = self.t3_year_col_var.get()

        if not in_path or not out_path: return
        if not url_col_sel:
            messagebox.showerror("Error", "Debes seleccionar la columna de donde sacaré las URLs.")
            return

        try:
            url_idx = self.t3_headers.index(url_col_sel)
        except ValueError:
            messagebox.showerror("Error", "Columna URL inválida.")
            return

        year_idx = None
        if year_col_sel != "-- NINGUNA --" and year_col_sel in self.t3_headers:
            year_idx = self.t3_headers.index(year_col_sel)

        self.t3_processing = True
        self.t3_run_btn.config(state="disabled")
        self.t3_stop_btn.config(state="normal")
        
        for item in self.t3_tree.get_children():
            self.t3_tree.delete(item)

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._process_t3_thread, args=(in_path, out_path, url_idx, year_idx), daemon=True).start()

    def stop_t3_processing(self):
        self.t3_processing = False

    def _process_t3_thread(self, in_path, out_path, url_idx, year_idx):
        try:
            import trafilatura
            filter_errors = self.t3_filter_errors.get()

            with open(in_path, mode="r", encoding="utf-8-sig", errors="replace") as f_in, \
                 open(out_path, mode="w", encoding="utf-8-sig", newline="", errors="replace") as f_out:
                
                reader = csv.reader(f_in)
                writer = csv.writer(f_out)
                
                try: header = next(reader)
                except StopIteration: return
                
                # Expandimos la cabecera hasta AR (índice 43) como regla base
                while len(header) <= 43: header.append(f"Col_{len(header) + 1}")
                header[43] = "Extracted_Text_AR"
                writer.writerow(header)

                row_idx = 2
                for row in reader:
                    if not self.t3_processing: break
                    
                    while len(row) <= 43: row.append("")

                    url = row[url_idx].strip() if url_idx < len(row) else ""
                    existing_year = row[year_idx].strip() if year_idx is not None and year_idx < len(row) else ""
                    
                    status = "Skipped"
                    extracted_text = ""
                    new_year = existing_year
                    is_error = False
                    
                    if url and (url.startswith("http://") or url.startswith("https://")):
                        item_id = self.t3_tree.insert("", tk.END, values=(row_idx, url, existing_year, "Downloading...", ""))
                        self.t3_tree.yview_moveto(1)
                        
                        try:
                            downloaded = trafilatura.fetch_url(url)
                            if downloaded:
                                result = trafilatura.extract(
                                    downloaded, 
                                    output_format="json",
                                    include_images=False,
                                    include_links=False,
                                    include_comments=False,
                                    favor_precision=True
                                )
                                if result:
                                    data = json.loads(result)
                                    extracted_text = data.get("text", "")
                                    
                                    if self.t3_clean_text.get():
                                        extracted_text = self._clean_extracted_text(extracted_text)
                                        
                                    if not existing_year and year_idx is not None:
                                        date_str = data.get("date", "")
                                        if date_str:
                                            new_year = date_str[:4]
                                            row[year_idx] = new_year
                                            
                                    status = "Success"
                                else:
                                    status = "Error: No text"
                                    extracted_text = "[ERROR: No content extracted]"
                                    is_error = True
                            else:
                                status = "Error: Fetch failed"
                                extracted_text = "[ERROR: Fetch timeout/failed]"
                                is_error = True
                        except Exception as e:
                            status = "Error"
                            extracted_text = f"[ERROR: {str(e)}]"
                            is_error = True
                            
                        row[43] = extracted_text
                        snippet = extracted_text.replace('\n', ' ')[:100]
                        self.t3_tree.item(item_id, values=(row_idx, url, new_year, status, snippet))
                    else:
                        self.t3_tree.insert("", tk.END, values=(row_idx, url, existing_year, "Invalid URL", ""))
                        is_error = True
                        
                    # Filtrar errores si está activada la opción
                    if filter_errors and is_error:
                        row_idx += 1
                        continue
                        
                    writer.writerow(row)
                    f_out.flush()
                    row_idx += 1
                    
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Processing Error", str(e)))
        finally:
            self.t3_processing = False
            self.root.after(0, lambda: self.t3_run_btn.config(state="normal"))
            self.root.after(0, lambda: self.t3_stop_btn.config(state="disabled"))


    def _clean_extracted_text(self, text):
        if not text:
            return ""
        import re
        # Remover cualquier etiqueta HTML que se haya filtrado
        text = re.sub(r'<[^>]+>', ' ', text)
        # Quitar referencias de estilo markdown o captions de imágenes/enlaces que pueden quedar huérfanos
        text = re.sub(r'\[.*?\]\(.*?\)', ' ', text)
        # Reemplazar saltos de línea y retornos de carro por espacios
        text = text.replace('\n', ' ').replace('\r', ' ')
        # Eliminar múltiples espacios
        text = re.sub(r'\s+', ' ', text)
        return text.strip()


if __name__ == "__main__":
    root = tk.Tk()
    app = WScrapGUI(root)
    root.mainloop()
