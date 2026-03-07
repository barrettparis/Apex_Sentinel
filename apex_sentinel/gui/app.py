import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import asyncio
import threading
import logging
import os
from datetime import datetime

from apex_sentinel.core.orchestrator import Orchestrator
from apex_sentinel.agents.attacker import ScriptIntelligence, AttackToolchain
from apex_sentinel.agents.scanner import scanner_agent

# Configure logging to show in console
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ApexSentinelGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Apex Sentinel - Attack Control")
        self.root.geometry("900x700")
        
        # Initialize Orchestrator
        self.orchestrator = Orchestrator(sandbox_mode="docker")
        self.current_target = "172.18.0.2" # Default/Placeholder until scan
        self.generated_script_path = None
        self.scan_results = {}
        
        # Setup UI
        self._setup_ui()
        
        # Handle Window Close -> Autosave
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _setup_ui(self):
        # Top Frame: Target & Scan
        top_frame = ttk.LabelFrame(self.root, text="Mission Control", padding=10)
        top_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(top_frame, text="Target IP:").pack(side="left")
        self.target_entry = ttk.Entry(top_frame)
        self.target_entry.insert(0, self.current_target)
        self.target_entry.pack(side="left", padx=5)
        
        self.scan_btn = ttk.Button(top_frame, text="Run Full Scan", command=self.run_scan)
        self.scan_btn.pack(side="left", padx=5)

        # Middle Frame: Vulnerabilities, Game Exploits & Selection
        mid_frame = ttk.Frame(self.root, padding=5)
        mid_frame.pack(fill="both", expand=True, padx=10)
        
        # Left: Vuln List
        left_panel = ttk.LabelFrame(mid_frame, text="Vulnerabilities", padding=5)
        left_panel.pack(side="left", fill="both", expand=True)
        
        self.vuln_list = tk.Listbox(left_panel)
        self.vuln_list.pack(fill="both", expand=True)
        self.vuln_list.bind('<<ListboxSelect>>', self.on_vuln_select)
        
        # Center: Game Exploit Tab
        game_panel = ttk.LabelFrame(mid_frame, text="Game Exploits", padding=5)
        game_panel.pack(side="left", fill="both", expand=True)
        self.game_exploit_list = tk.Listbox(game_panel)
        self.game_exploit_list.pack(fill="both", expand=True)
        self.game_exploit_list.bind('<<ListboxSelect>>', self.on_game_exploit_select)
        
        # Right: Script Editor
        right_panel = ttk.LabelFrame(mid_frame, text="Attack Script Editor", padding=5)
        right_panel.pack(side="right", fill="both", expand=True)
        
        self.script_editor = scrolledtext.ScrolledText(right_panel, height=20)
        self.script_editor.pack(fill="both", expand=True)

        # Bottom Frame: Actions
        action_frame = ttk.Frame(self.root, padding=10)
        action_frame.pack(fill="x")
        
        self.gen_btn = ttk.Button(action_frame, text="Generate Attack Script", command=self.generate_attack, state="disabled")
        self.gen_btn.pack(side="left", padx=5)
        
        self.exec_btn = ttk.Button(action_frame, text="Execute Attack", command=self.execute_attack, state="disabled")
        self.exec_btn.pack(side="left", padx=5)
        
        self.status_lbl = ttk.Label(action_frame, text="Hey! Ready to scan.")
        self.status_lbl.pack(side="right")

        # Data Store
        self.vulnerabilities = []
        self.selected_vuln = None
        self.game_exploits = []
        self.selected_game_exploit = None

    def run_scan(self):
        """Executes the actual scanner agent in a background thread."""
        target = self.target_entry.get()
        self.status_lbl.config(text="Scanning Target (Real)...")
        self.scan_btn.config(state="disabled")
        
        # Run in thread to keep GUI responsive
        threading.Thread(target=self._scan_thread, args=(target,), daemon=True).start()

    def _scan_thread(self, target):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            # Call the REAL scanner agent
            results = loop.run_until_complete(scanner_agent(target))
            self.root.after(0, lambda: self._on_scan_complete(results))
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda: self._on_scan_error(error_msg))
        finally:
            loop.close()

    def _on_scan_complete(self, results):
        self.scan_results = results
        self.vulnerabilities = results.get("vulnerabilities", [])
        
        self.vuln_list.delete(0, tk.END)
        if not self.vulnerabilities:
            self.vuln_list.insert(tk.END, "No vulnerabilities detected")
        else:
            for v in self.vulnerabilities:
                cve = v.get('cve_id') or v.get('id') or 'N/A'
                name = v.get('name') or v.get('description') or 'Unknown'
                label = f"{cve} - {name}"
                self.vuln_list.insert(tk.END, label)
        
        self.status_lbl.config(text="Scan Complete")
        self.scan_btn.config(state="normal")

    def _on_scan_error(self, error_msg):
        messagebox.showerror("Scan Failed", error_msg)
        self.status_lbl.config(text="Scan Failed")
        self.scan_btn.config(state="normal")

    def _on_generate_error(self, error_msg):
        messagebox.showerror("Generation Error", error_msg)
        self.status_lbl.config(text="Generation Failed")
        self.gen_btn.config(state="normal")

    def on_vuln_select(self, event):
        selection = self.vuln_list.curselection()
        if selection and self.vulnerabilities:
            index = selection[0]
            self.selected_vuln = self.vulnerabilities[index]
            self.gen_btn.config(state="normal")
            self.status_lbl.config(text=f"Selected: {self.selected_vuln.get('cve_id', 'Unknown')}")

    def on_game_exploit_select(self, event):
        selection = self.game_exploit_list.curselection()
        if selection:
            index = selection[0]
            self.selected_game_exploit = self.game_exploits[index]
            self.gen_btn.config(state="normal")
            self.status_lbl.config(text=f"Selected: {self.selected_game_exploit.get('name', 'Unknown')}")

    def generate_attack(self):
        if not self.selected_vuln:
            return
        
        target = self.target_entry.get()
        self.status_lbl.config(text="Analyzing vulnerability (AI fallback)...")
        self.gen_btn.config(state="disabled")

        # Run analysis in a thread
        threading.Thread(target=self._generate_attack_thread, args=(target,), daemon=True).start()

    def _generate_attack_thread(self, target):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            # 1. Use ScriptIntelligence to get plan (Async)
            plan = loop.run_until_complete(ScriptIntelligence.analyze([self.selected_vuln]))
            self.root.after(0, lambda: self._on_generate_complete(target, plan))
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda: self._on_generate_error(error_msg))
        finally:
            loop.close()

    def _on_generate_complete(self, target, plan):
        
        if not plan:
            messagebox.showerror("Error", "No matching exploit found for this vulnerability.")
            self.status_lbl.config(text="Generation failed.")
            self.gen_btn.config(state="normal")
            return

        # 2. Generate Script via Toolchain
        try:
            self.generated_script_path = AttackToolchain.generate_script(target, plan)
            self.gen_btn.config(state="normal")
            
            # 3. Load into Editor
            with open(self.generated_script_path, 'r') as f:
                content = f.read()
            
            self.script_editor.delete('1.0', tk.END)
            self.script_editor.insert('1.0', content)
            
            self.exec_btn.config(state="normal")
            self.status_lbl.config(text=f"Script generated at {self.generated_script_path}")
            
        except Exception as e:
            messagebox.showerror("Generation Error", str(e))

    def execute_attack(self):
        if not self.generated_script_path:
            return

        # 1. Save changes from Editor back to file
        content = self.script_editor.get('1.0', tk.END)
        with open(self.generated_script_path, 'w') as f:
            f.write(content)
        
        self.status_lbl.config(text="Executing...")
        
        # 2. Run in background thread to keep GUI responsive
        threading.Thread(target=self._run_execution_thread, daemon=True).start()

    def _run_execution_thread(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(AttackToolchain.execute_script(self.generated_script_path))
            
            # Update GUI safely
            self.root.after(0, lambda: self._show_execution_result(result))
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda: messagebox.showerror("Execution Error", error_msg))
        finally:
            loop.close()

    def _show_execution_result(self, result):
        if result['success']:
            messagebox.showinfo("Success", f"Exploit Launched!\nJob ID: {result['result'].get('job_id')}")
        else:
            messagebox.showwarning("Failure", f"Exploit Failed.\nOutput:\n{result['output']}")
        
        self.status_lbl.config(text="Execution finished.")

    def on_close(self):
        """Trigger Autosave on Window Close"""
        if messagebox.askokcancel("Quit", "Do you want to quit? Mission state will be autosaved."):
            self.status_lbl.config(text="Autosaving...")
            self.root.update()
            
            # Populate report for saving
            self.orchestrator.current_report = {
                "target": self.target_entry.get(),
                "scan_results": self.scan_results,
                "vulnerabilities": self.vulnerabilities,
                "last_script": self.generated_script_path,
                "timestamp": datetime.now().isoformat(),
                "status": "gui_closed"
            }
            
            # Call the backend autosave
            self.orchestrator.save_mission_state()
            
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ApexSentinelGUI(root)
    root.mainloop()
