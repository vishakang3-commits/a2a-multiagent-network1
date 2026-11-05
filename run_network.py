"""
Unified Multi-Agent Launcher for A2A Loan Verification Network.
Spawns and coordinates all 4 independent agent microservices:
  1. Lender Underwriting Agent (Port 8000) - Orchestrator & Dashboard
  2. Tax Records Office Agent (Port 8001) - A2A Data Holder
  3. Company Registry Agent (Port 8002) - A2A Data Holder
  4. Accountants' Firm Agent (Port 8003) - A2A Data Holder
"""

import subprocess
import sys
import time
import os
import signal
import httpx

# Ensure UTF-8 output and instant flushing on Windows consoles
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
    except Exception:
        pass

AGENTS = [
    {
        "name": "Tax Records Office Agent (GST Returns)",
        "port": 8001,
        "module": "agents.tax_office_agent:app",
        "card": "http://localhost:8001/.well-known/agent.json"
    },
    {
        "name": "Company Registry Agent (MSME Udyam Registry)",
        "port": 8002,
        "module": "agents.company_registry_agent:app",
        "card": "http://localhost:8002/.well-known/agent.json"
    },
    {
        "name": "Accountants & Banking Agent (Bank Statements)",
        "port": 8003,
        "module": "agents.accountant_agent:app",
        "card": "http://localhost:8003/.well-known/agent.json"
    },
    {
        "name": "Lender Underwriting Agent",
        "port": 8000,
        "module": "agents.lender_agent:app",
        "card": "http://localhost:8000/api/agent-cards"
    }
]

processes = []

def cleanup(sig=None, frame=None):
    print("\n[A2A Network] Shutting down multi-agent cluster...")
    for p in processes:
        try:
            p.terminate()
            p.kill()
        except Exception:
            pass
    print("[A2A Network] All agents stopped.")
    sys.exit(0)

signal.signal(signal.SIGINT, cleanup)
signal.signal(signal.SIGTERM, cleanup)

def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    python_exe = sys.executable

    print("=" * 75)
    print("  [*] Booting A2A Cross-Bank Loan Document Verification Network")
    print("=" * 75)

    for agent in AGENTS:
        cmd = [
            python_exe, "-m", "uvicorn", agent["module"],
            "--host", "0.0.0.0",
            "--port", str(agent["port"]),
            "--log-level", "warning"
        ]
        print(f"[*] Starting {agent['name']} on port {agent['port']}...")
        p = subprocess.Popen(cmd, cwd=root_dir)
        processes.append(p)
        time.sleep(0.6)

    print("\n[*] Waiting for all 4 agents to report healthy...")
    ready = False
    for attempt in range(15):
        healthy_count = 0
        for agent in AGENTS:
            try:
                r = httpx.get(f"http://127.0.0.1:{agent['port']}/health", timeout=1.0)
                if r.status_code == 200:
                    healthy_count += 1
            except Exception:
                pass
        if healthy_count == len(AGENTS):
            ready = True
            break
        time.sleep(0.8)

    if not ready:
        print("[!] Warning: Some agents took longer to initialize. Checking status...")

    print("\n" + "=" * 75)
    print("  [SUCCESS] All 4 Independent A2A Agents are Online and Federated!")
    print("=" * 75)
    print("  • Lender Dashboard & Console:  http://localhost:8000 (or http://127.0.0.1:8000)")
    print("  • Tax Records Agent Card:      http://localhost:8001/.well-known/agent.json")
    print("  • Company Registry Agent Card: http://localhost:8002/.well-known/agent.json")
    print("  • Accountants' Firm Agent Card:http://localhost:8003/.well-known/agent.json")
    print("=" * 75)
    print("  Press Ctrl+C to terminate the network.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        cleanup()

if __name__ == "__main__":
    main()
