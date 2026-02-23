import asyncio
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Literal, Optional, Tuple

try:
    import gradio as gr  # type: ignore
except ModuleNotFoundError:  # pragma: no cover
    gr = None

from pydantic import BaseModel, Field

from apex_sentinel.tools.shell import ShellTool
from apex_sentinel.tools.registry import registry


MANUAL_RESULTS_DIR = Path("scans") / "manual"
PRESETS_PATH = Path(__file__).resolve().parent / "presets.json"


class NmapManualConfig(BaseModel):
    target: str = Field(..., description="Target hostname/IP or URL host")
    profile: Literal["quick", "service", "full", "stealth"] = Field("quick")
    ports: str = Field("1-1000", description="Port range, e.g. 1-1000 or 80,443")
    sudo: bool = Field(False)
    extra_flags: str = Field("", description="Raw nmap flags appended as-is (advanced)")
    targets_file: Optional[str] = Field(
        None, description="Path to a file with targets (nmap -iL)"
    )
    save_xml: bool = Field(False, description="Write XML output alongside JSON")


class NucleiManualConfig(BaseModel):
    target: str = Field(..., description="Target (URL/host)")
    options: str = Field("", description="Raw nuclei flags appended as-is (advanced)")
    targets_file: Optional[str] = Field(
        None, description="Path to a file with targets (nuclei -l)"
    )


class MasscanManualConfig(BaseModel):
    target: str = Field(..., description="Target CIDR/IP, e.g. 192.168.1.0/24")
    ports: str = Field("1-1000", description="Ports to scan, e.g. 80,443 or 1-65535")
    rate: int = Field(2000, description="Packets per second (be careful on WAN)")
    extra_flags: str = Field("", description="Raw masscan flags, e.g. --banners")
    targets_file: Optional[str] = Field(
        None, description="Path to file with targets (masscan -iL)"
    )


def _load_presets() -> Dict[str, Dict[str, Dict[str, Any]]]:
    if not PRESETS_PATH.exists():
        return {}
    try:
        return json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _safe_tool_name(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", name).strip("_") or "tool"


def _ensure_manual_dir() -> None:
    MANUAL_RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def _detect_upload_kind(path: Optional[str]) -> Tuple[str, str]:
    """
    Heuristic detector for uploaded text files.
    Returns (kind, hint) where kind is one of: targets, wordlist, unknown.
    """
    if not path:
        return ("unknown", "")
    try:
        p = Path(path)
        if not p.exists() or p.stat().st_size == 0:
            return ("unknown", "")
        sample = p.read_text(errors="ignore").splitlines()
        sample = [ln.strip() for ln in sample if ln.strip()][:10]
        if not sample:
            return ("unknown", "")

        urlish = sum(1 for ln in sample if ln.startswith("http://") or ln.startswith("https://"))
        ipish = sum(1 for ln in sample if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ln))
        hostish = sum(1 for ln in sample if "." in ln and " " not in ln and "/" not in ln)

        if urlish + ipish + hostish >= max(2, len(sample) // 2):
            return ("targets", "Looks like a list of targets/URLs/hosts.")

        return ("wordlist", "Looks like a generic wordlist (non-target strings).")
    except Exception:
        return ("unknown", "")


def _nmap_options_from_config(cfg: NmapManualConfig, xml_out: Optional[Path] = None) -> str:
    base = {
        "quick": "-T4 -F",
        "service": "-sV -sC -T4 --top-ports 1000",
        "full": "-sV -sC -T4 -p-",
        "stealth": "-sS -sV -T3 --top-ports 1000",
    }[cfg.profile]

    parts = [base]

    if cfg.profile != "quick" and cfg.ports and cfg.ports != "1-1000":
        parts.append(f"-p {cfg.ports}")
    elif cfg.profile == "quick" and cfg.ports and cfg.ports != "1-1000":
        parts.append(f"-p {cfg.ports}")

    if cfg.targets_file:
        parts.append(f"-iL {shlex_quote(cfg.targets_file)}")

    if xml_out is not None:
        parts.append(f"-oX {shlex_quote(str(xml_out))}")

    extra = (cfg.extra_flags or "").strip()
    if extra:
        parts.append(extra)

    return " ".join(parts).strip()


def _nmap_command(cfg: NmapManualConfig, xml_out: Optional[Path] = None) -> str:
    sudo = "sudo " if cfg.sudo else ""
    opts = _nmap_options_from_config(cfg, xml_out=xml_out)
    if cfg.targets_file:
        return f"{sudo}nmap {opts}".strip()
    return f"{sudo}nmap {opts} {cfg.target}".strip()


def _parse_nmap_stdout(stdout: str) -> Dict[str, Any]:
    open_ports = []
    services = []
    in_table = False
    for raw in stdout.splitlines():
        line = raw.rstrip("\n")
        if line.startswith("PORT ") and "STATE" in line and "SERVICE" in line:
            in_table = True
            continue
        if in_table and (not line.strip() or line.startswith("Nmap done:")):
            in_table = False
            continue
        if not in_table:
            continue

        parts = re.split(r"\s+", line.strip())
        if len(parts) < 3:
            continue
        port_proto, state, service = parts[0], parts[1], parts[2]
        if state != "open":
            continue
        m = re.match(r"^(?P<port>\d+)\/(?P<proto>\w+)$", port_proto)
        if not m:
            continue
        port = int(m.group("port"))
        proto = m.group("proto")
        version = " ".join(parts[3:]).strip() if len(parts) > 3 else ""
        open_ports.append({"port": port, "proto": proto, "service": service})
        services.append({"port": port, "name": service, "version": version})
    return {"open_ports": open_ports, "services": services}


def _nuclei_command(cfg: NucleiManualConfig) -> str:
    parts = ["nuclei"]
    if cfg.targets_file:
        parts.extend(["-l", cfg.targets_file])
    else:
        parts.extend(["-target", cfg.target])
    extra = (cfg.options or "").strip()
    if extra:
        parts.append(extra)
    return " ".join(parts).strip()


def _masscan_command(cfg: MasscanManualConfig) -> str:
    parts = ["masscan"]
    if cfg.targets_file:
        parts.extend(["-iL", cfg.targets_file])
    else:
        parts.append(cfg.target)
    if cfg.ports:
        parts.extend(["-p", cfg.ports])
    parts.extend(["--rate", str(cfg.rate)])
    extra = (cfg.extra_flags or "").strip()
    if extra:
        parts.append(extra)
    return " ".join(parts).strip()


def shlex_quote(s: str) -> str:
    # local lightweight quote helper; avoids importing shlex just for 1 function
    if s == "":
        return "''"
    if re.fullmatch(r"[A-Za-z0-9_@%+=:,./-]+", s):
        return s
    return "'" + s.replace("'", "'\"'\"'") + "'"


async def _run_shell(command: str, timeout_s: int = 120) -> Dict[str, Any]:
    shell = ShellTool()
    return await shell.execute(command, timeout=timeout_s)


def _save_result(tool: str, payload: Dict[str, Any]) -> Path:
    _ensure_manual_dir()
    stamp = _now_stamp()
    tool_safe = _safe_tool_name(tool)
    out = MANUAL_RESULTS_DIR / f"{stamp}_{tool_safe}.json"
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return out


def _tool_choices() -> list[str]:
    # Discover from registry but keep MVP list first.
    preferred = ["nmap", "nuclei"]
    discovered = registry.list_tools()
    ordered = []
    for t in preferred:
        if t in discovered and t not in ordered:
            ordered.append(t)
    for t in discovered:
        if t not in ordered:
            ordered.append(t)
    return ordered


def build_demo() -> "gr.Blocks":
    if gr is None:  # pragma: no cover
        raise RuntimeError("Gradio is not installed. `pip install gradio` first.")

    presets = _load_presets()

    with gr.Blocks(title="Apex Manual Tester") as demo:
        gr.Markdown("## Manual Tester\nClick-based tool cards. Runs locally and saves under `scans/manual/`.")

        tool = gr.Dropdown(label="Tool", choices=_tool_choices(), value="nmap")

        # Upload shared across tools (targets list / wordlist)
        upload = gr.File(label="Upload (targets list / wordlist)", file_count="single")
        upload_kind = gr.Textbox(label="Upload detector", interactive=False)

        # --- Nmap card ---
        with gr.Group(visible=True) as nmap_card:
            gr.Markdown("### Nmap")
            nmap_preset = gr.Dropdown(
                label="Preset",
                choices=list((presets.get("nmap") or {}).keys()),
                value=None,
            )
            nmap_target = gr.Textbox(label="Target", placeholder="127.0.0.1 or example.com")
            nmap_profile = gr.Dropdown(label="Profile", choices=["quick", "service", "full", "stealth"], value="quick")
            nmap_ports = gr.Textbox(label="Ports", value="1-1000")
            nmap_sudo = gr.Checkbox(label="sudo", value=False)
            nmap_save_xml = gr.Checkbox(label="Also save XML output", value=False)
            nmap_extra = gr.Textbox(label="Extra flags", placeholder="-Pn --reason")
            nmap_targets_file = gr.Textbox(
                label="Targets file path (auto from upload if detected)",
                placeholder="(optional) path to file for -iL",
            )

            nmap_preview = gr.Textbox(label="Command preview", interactive=False)
            nmap_run = gr.Button("Run Nmap", variant="primary")
            nmap_out = gr.Textbox(label="Output", lines=18)
            nmap_saved = gr.Textbox(label="Saved to", interactive=False)

        # --- Nuclei card ---
        with gr.Group(visible=False) as nuclei_card:
            gr.Markdown("### Nuclei")
            nuclei_preset = gr.Dropdown(
                label="Preset",
                choices=list((presets.get("nuclei") or {}).keys()),
                value=None,
            )
            nuclei_target = gr.Textbox(label="Target", placeholder="https://example.com")
            nuclei_options = gr.Textbox(label="Options", placeholder="-severity high,critical -rl 50")
            nuclei_targets_file = gr.Textbox(
                label="Targets file path (auto from upload if detected)",
                placeholder="(optional) path to file for -l",
            )
            nuclei_preview = gr.Textbox(label="Command preview", interactive=False)
            nuclei_run = gr.Button("Run Nuclei", variant="primary")
            nuclei_out = gr.Textbox(label="Output", lines=18)
            nuclei_saved = gr.Textbox(label="Saved to", interactive=False)

        # --- Masscan card ---
        with gr.Group(visible=False) as masscan_card:
            gr.Markdown("### Masscan")
            masscan_preset = gr.Dropdown(
                label="Preset",
                choices=list((presets.get("masscan") or {}).keys()),
                value=None,
            )
            masscan_target = gr.Textbox(label="Target", placeholder="192.168.1.0/24")
            masscan_ports = gr.Textbox(label="Ports", value="1-1000")
            masscan_rate = gr.Number(label="Rate (pps)", value=2000, precision=0)
            masscan_extra = gr.Textbox(label="Extra flags", placeholder="--banners")
            masscan_targets_file = gr.Textbox(
                label="Targets file path (auto from upload if detected)",
                placeholder="(optional) path to file for -iL",
            )
            masscan_preview = gr.Textbox(label="Command preview", interactive=False)
            masscan_run = gr.Button("Run Masscan", variant="secondary")
            masscan_out = gr.Textbox(label="Output", lines=18)
            masscan_saved = gr.Textbox(label="Saved to", interactive=False)

        def on_tool_change(t: str):
            return (
                gr.update(visible=(t == "nmap")),
                gr.update(visible=(t == "nuclei")),
                gr.update(visible=(t == "masscan")),
            )

        tool.change(on_tool_change, inputs=[tool], outputs=[nmap_card, nuclei_card, masscan_card])

        def on_upload_change(file_obj: Any):
            path = getattr(file_obj, "name", None) if file_obj else None
            kind, hint = _detect_upload_kind(path)
            text = f"{kind}: {hint}" if hint else kind
            # If it's targets, auto-fill per-tool targets_file fields (path)
            return (
                text,
                path if kind == "targets" else "",
                path if kind == "targets" else "",
                path if kind == "targets" else "",
            )

        upload.change(
            on_upload_change,
            inputs=[upload],
            outputs=[upload_kind, nmap_targets_file, nuclei_targets_file, masscan_targets_file],
        )

        # --- Preset application ---
        def apply_nmap_preset(preset_name: Optional[str]):
            if not preset_name:
                return (
                    gr.update(),
                    gr.update(),
                    gr.update(),
                    gr.update(),
                )
            p = (presets.get("nmap") or {}).get(preset_name) or {}
            return (
                gr.update(value=p.get("profile", "quick")),
                gr.update(value=p.get("ports", "1-1000")),
                gr.update(value=bool(p.get("sudo", False))),
                gr.update(value=p.get("extra_flags", "")),
            )

        nmap_preset.change(
            apply_nmap_preset,
            inputs=[nmap_preset],
            outputs=[nmap_profile, nmap_ports, nmap_sudo, nmap_extra],
        )

        def apply_nuclei_preset(preset_name: Optional[str]):
            if not preset_name:
                return gr.update()
            p = (presets.get("nuclei") or {}).get(preset_name) or {}
            return gr.update(value=p.get("options", ""))

        nuclei_preset.change(apply_nuclei_preset, inputs=[nuclei_preset], outputs=[nuclei_options])

        def apply_masscan_preset(preset_name: Optional[str]):
            if not preset_name:
                return gr.update(), gr.update(), gr.update()
            p = (presets.get("masscan") or {}).get(preset_name) or {}
            return (
                gr.update(value=p.get("ports", "1-1000")),
                gr.update(value=p.get("rate", 2000)),
                gr.update(value=p.get("extra_flags", "")),
            )

        masscan_preset.change(
            apply_masscan_preset,
            inputs=[masscan_preset],
            outputs=[masscan_ports, masscan_rate, masscan_extra],
        )

        # --- Live previews ---
        def update_nmap_preview(
            target: str,
            profile: str,
            ports: str,
            sudo: bool,
            extra: str,
            targets_file: str,
            save_xml: bool,
        ) -> str:
            try:
                cfg = NmapManualConfig(
                    target=(target or "").strip() or "TARGET",
                    profile=profile,  # type: ignore[arg-type]
                    ports=(ports or "").strip() or "1-1000",
                    sudo=bool(sudo),
                    extra_flags=(extra or "").strip(),
                    targets_file=(targets_file or "").strip() or None,
                    save_xml=bool(save_xml),
                )
                xml_out = None
                if cfg.save_xml:
                    _ensure_manual_dir()
                    xml_out = MANUAL_RESULTS_DIR / f"{_now_stamp()}_nmap.xml"
                return _nmap_command(cfg, xml_out=xml_out)
            except Exception as e:
                return f"(invalid config) {e}"

        for comp in [nmap_target, nmap_profile, nmap_ports, nmap_sudo, nmap_extra, nmap_targets_file, nmap_save_xml]:
            comp.change(
                update_nmap_preview,
                inputs=[nmap_target, nmap_profile, nmap_ports, nmap_sudo, nmap_extra, nmap_targets_file, nmap_save_xml],
                outputs=[nmap_preview],
            )

        def update_nuclei_preview(target: str, options: str, targets_file: str) -> str:
            try:
                cfg = NucleiManualConfig(
                    target=(target or "").strip() or "TARGET",
                    options=(options or "").strip(),
                    targets_file=(targets_file or "").strip() or None,
                )
                return _nuclei_command(cfg)
            except Exception as e:
                return f"(invalid config) {e}"

        for comp in [nuclei_target, nuclei_options, nuclei_targets_file]:
            comp.change(
                update_nuclei_preview,
                inputs=[nuclei_target, nuclei_options, nuclei_targets_file],
                outputs=[nuclei_preview],
            )

        def update_masscan_preview(
            target: str, ports: str, rate: float, extra: str, targets_file: str
        ) -> str:
            try:
                cfg = MasscanManualConfig(
                    target=(target or "").strip() or "192.168.1.0/24",
                    ports=(ports or "").strip() or "1-1000",
                    rate=int(rate or 2000),
                    extra_flags=(extra or "").strip(),
                    targets_file=(targets_file or "").strip() or None,
                )
                return _masscan_command(cfg)
            except Exception as e:
                return f"(invalid config) {e}"

        for comp in [masscan_target, masscan_ports, masscan_rate, masscan_extra, masscan_targets_file]:
            comp.change(
                update_masscan_preview,
                inputs=[masscan_target, masscan_ports, masscan_rate, masscan_extra, masscan_targets_file],
                outputs=[masscan_preview],
            )

        # --- Run actions ---
        async def run_nmap(
            target: str,
            profile: str,
            ports: str,
            sudo: bool,
            extra: str,
            targets_file: str,
            save_xml: bool,
        ):
            cfg = NmapManualConfig(
                target=(target or "").strip(),
                profile=profile,  # type: ignore[arg-type]
                ports=(ports or "").strip() or "1-1000",
                sudo=bool(sudo),
                extra_flags=(extra or "").strip(),
                targets_file=(targets_file or "").strip() or None,
                save_xml=bool(save_xml),
            )

            xml_out = None
            if cfg.save_xml:
                _ensure_manual_dir()
                xml_out = MANUAL_RESULTS_DIR / f"{_now_stamp()}_nmap.xml"

            command = _nmap_command(cfg, xml_out=xml_out)
            res = await _run_shell(command, timeout_s=300)
            stdout = res.get("stdout", "") or ""
            stderr = res.get("stderr", "") or ""

            parsed = _parse_nmap_stdout(stdout)
            payload = {
                "tool": "nmap",
                "timestamp": datetime.now().isoformat(),
                "config": cfg.model_dump(),
                "command": command,
                "result": {
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": res.get("exit_code", 1),
                    "error": res.get("error"),
                },
                "parsed": parsed,
                "artifacts": {"xml_path": str(xml_out) if xml_out else None},
            }
            saved_path = _save_result("nmap", payload)

            combined = stdout
            if stderr.strip():
                combined = (combined + "\n\n--- STDERR ---\n" + stderr).strip()
            if not combined.strip():
                combined = "(no output)"

            return combined, str(saved_path)

        nmap_run.click(
            run_nmap,
            inputs=[nmap_target, nmap_profile, nmap_ports, nmap_sudo, nmap_extra, nmap_targets_file, nmap_save_xml],
            outputs=[nmap_out, nmap_saved],
        )

        async def run_nuclei(target: str, options: str, targets_file: str):
            cfg = NucleiManualConfig(
                target=(target or "").strip(),
                options=(options or "").strip(),
                targets_file=(targets_file or "").strip() or None,
            )
            command = _nuclei_command(cfg)
            res = await _run_shell(command, timeout_s=600)
            stdout = res.get("stdout", "") or ""
            stderr = res.get("stderr", "") or ""

            payload = {
                "tool": "nuclei",
                "timestamp": datetime.now().isoformat(),
                "config": cfg.model_dump(),
                "command": command,
                "result": {
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": res.get("exit_code", 1),
                    "error": res.get("error"),
                },
            }
            saved_path = _save_result("nuclei", payload)

            combined = stdout
            if stderr.strip():
                combined = (combined + "\n\n--- STDERR ---\n" + stderr).strip()
            if not combined.strip():
                combined = "(no output)"

            return combined, str(saved_path)

        nuclei_run.click(
            run_nuclei,
            inputs=[nuclei_target, nuclei_options, nuclei_targets_file],
            outputs=[nuclei_out, nuclei_saved],
        )

        async def run_masscan(
            target: str, ports: str, rate: float, extra: str, targets_file: str
        ):
            cfg = MasscanManualConfig(
                target=(target or "").strip(),
                ports=(ports or "").strip() or "1-1000",
                rate=int(rate or 2000),
                extra_flags=(extra or "").strip(),
                targets_file=(targets_file or "").strip() or None,
            )
            command = _masscan_command(cfg)
            res = await _run_shell(command, timeout_s=300)
            stdout = res.get("stdout", "") or ""
            stderr = res.get("stderr", "") or ""

            payload = {
                "tool": "masscan",
                "timestamp": datetime.now().isoformat(),
                "config": cfg.model_dump(),
                "command": command,
                "result": {
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": res.get("exit_code", 1),
                    "error": res.get("error"),
                },
            }
            saved_path = _save_result("masscan", payload)

            combined = stdout
            if stderr.strip():
                combined = (combined + "\n\n--- STDERR ---\n" + stderr).strip()
            if not combined.strip():
                combined = "(no output)"

            return combined, str(saved_path)

        masscan_run.click(
            run_masscan,
            inputs=[masscan_target, masscan_ports, masscan_rate, masscan_extra, masscan_targets_file],
            outputs=[masscan_out, masscan_saved],
        )

    return demo


def main():
    if gr is None:
        raise SystemExit("Gradio is not installed. Install with: pip install gradio")
    demo = build_demo()
    demo.queue(concurrency_count=4).launch(server_name="127.0.0.1", server_port=7860)


if __name__ == "__main__":
    main()

