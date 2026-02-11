import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import asyncio
import threading
import logging
import os
from datetime import datetime

from apex_sentinel.core.orchestrator import Orchestrator
from apex_sentinel.agents.attacker import ScriptIntelligence, AttackToolchain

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
        
        self.scan_btn = ttk.Button(top_frame, text="Run Scan (Simulate)", command=self.run_scan)
        self.scan_btn.pack(side="left", padx=5)

        # Middle Frame: Vulnerabilities & Selection
        mid_frame = ttk.Frame(self.root, padding=5)
        mid_frame.pack(fill="both", expand=True, padx=10)
        
        # Left: Vuln List
        left_panel = ttk.LabelFrame(mid_frame, text="Vulnerabilities", padding=5)
        left_panel.pack(side="left", fill="both", expand=True)
        
        self.vuln_list = tk.Listbox(left_panel)
        self.vuln_list.pack(fill="both", expand=True)
        self.vuln_list.bind('<<ListboxSelect>>', self.on_vuln_select)
        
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
        
        self.status_lbl = ttk.Label(action_frame, text="Ready")
        self.status_lbl.pack(side="right")

        # Data Store
        self.vulnerabilities = []
        self.selected_vuln = None

    def run_scan(self):
        """Populates list with real signatures for demonstration."""
        self.status_lbl.config(text="Scanning...")
        # In a real run, we'd call orchestrator._run_scanner
        # Here we populate with data that matches ScriptIntelligence signatures
        self.vulnerabilities = [
            {"cve_id": "CVE-2011-2523", "name": "VSFTPD 2.3.4 Backdoor", "description": "vsftpd 2.3.4 malicious backdoor"},
            {"cve_id": "CVE-2004-2687", "name": "DistCC Exec", "description": "distcc v1 remote command execution"},
            {"cve_id": "CVE-2017-0144", "name": "EternalBlue", "description": "MS17-010 EternalBlue SMB Remote Code Execution"}
        ]
        
        self.vuln_list.delete(0, tk.END)
        for v in self.vulnerabilities:
            self.vuln_list.insert(tk.END, f"{v['cve_id']} - {v['name']}")
        
        self.status_lbl.config(text="Scan Complete. Select a vulnerability.")

    def on_vuln_select(self, event):
        selection = self.vuln_list.curselection()
        if selection:
            index = selection[0]
            self.selected_vuln = self.vulnerabilities[index]
            self.gen_btn.config(state="normal")
            self.status_lbl.config(text=f"Selected: {self.selected_vuln['cve_id']}")

    def generate_attack(self):
        if not self.selected_vuln:
            return

        target = self.target_entry.get()
        
        # 1. Use ScriptIntelligence to get plan
        plan = ScriptIntelligence.analyze([self.selected_vuln])
        
        if not plan:
            messagebox.showerror("Error", "No matching exploit signature found for this vulnerability.")
            return

        # 2. Generate Script via Toolchain
        try:
            self.generated_script_path = AttackToolchain.generate_script(target, plan)
            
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
                "vulnerabilities": self.vulnerabilities,
                "last_script": self.generated_script_path,
                "timestamp": datetime.now().isoformat()
            }
            
            # Call the backend autosave
            self.orchestrator.save_mission_state()
            
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ApexSentinelGUI(root)
    root.mainloop()
