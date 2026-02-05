# Setup Guide

This guide covers the detailed requirements to get Apex Sentinel running fully.

## 1. System Requirements

*   **OS**: Linux (Recommended), macOS, or Windows (via WSL2).
*   **Python**: Version 3.10 or higher.
*   **Docker**: Required for Sandbox modes.

## 2. External Tools Installation

Apex Sentinel relies on industry-standard security tools. Ensure these are in your system `$PATH`.

### Nmap
*   **Ubuntu/Debian**: `sudo apt install nmap`
*   **macOS**: `brew install nmap`

### Nuclei & Go Tools
You need Go installed (1.21+ recommended).

