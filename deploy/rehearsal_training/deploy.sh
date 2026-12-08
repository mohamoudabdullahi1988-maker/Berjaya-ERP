#!/usr/bin/env bash
# Run on the VPS as root. Execute the ERP code as the owner of the rehearsal Bench.
set -euo pipefail
bench=/home/frappe/berjaya-rehearsal-bench
site=training-rehearsal.berjaya.local
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $(id -u) == 0 ]] || { echo "Run this launcher with sudo." >&2; exit 1; }
cd "$bench/sites"
# A clone in a private root directory may not be readable by frappe.
worker=$(mktemp /tmp/berjaya-rehearsal-XXXXXXXX.py)
trap 'rm -f -- "$worker"' EXIT
install -o root -g "$(id -gn frappe)" -m 0640 "$here/seed.py" "$worker"
pong=$(curl --noproxy '*' --max-time 8 -fsS -H "Host: $site" http://127.0.0.1:8060/api/method/ping)
python3 -c 'import json,sys;sys.exit(json.loads(sys.argv[1]).get("message")!="pong")' "$pong"

# Some restores share an installed runtime and have no env/bin/python in the rehearsal Bench.
# Take only runtime paths from the process that actually owns port 8060.
python3 - "$bench" "$worker" <<'PY'
import os
import re
import subprocess
import sys
from pathlib import Path

bench, script = sys.argv[1:]
roots = [Path(bench) / name / "bin" for name in ("env", ".venv", "venv")]
listener = subprocess.run(["ss", "-Hltnp", "sport = :8060"], check=True, text=True, capture_output=True)
env = {}
for pid in re.findall(r"pid=(\d+)", listener.stdout):
    proc = Path("/proc") / pid
    try:
        process_env = dict(pair.split("=", 1) for pair in os.fsdecode((proc / "environ").read_bytes()).split("\0") if "=" in pair)
        argv = os.fsdecode((proc / "cmdline").read_bytes()).split("\0")
    except (OSError, ValueError):
        continue
    env = {k:process_env[k] for k in ("PATH","PYTHONPATH","VIRTUAL_ENV") if process_env.get(k)}
    if env.get("VIRTUAL_ENV"):
        roots.append(Path(env["VIRTUAL_ENV"]) / "bin")
    roots.extend(Path(arg).parent for arg in argv[:3] if arg.startswith("/") and "/bin/" in arg)
    roots.extend(Path(d) for d in env.get("PATH","").split(os.pathsep) if d)
    break
roots.append(Path("/usr/bin"))
run_as = ["sudo","-H","-u","frappe","--","env",*[f"{k}={v}" for k,v in env.items()]]
for root in dict.fromkeys(roots):
    for name in ("python","python3"):
        python = root / name
        if python.is_file() and subprocess.run(run_as + [str(python),"-c","import frappe, erpnext, sidra_realestate"],
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            sys.exit(subprocess.run(run_as + [str(python), "-u", script]).returncode)
sys.exit("Could not identify a Python runtime with the rehearsal apps from the Bench or port 8060.")
PY
ca=/root/berjaya-backup/berjaya-rehearsal-ca.crt
pong=$(curl --noproxy '*' --max-time 10 -fsS --cacert "$ca" --connect-to 5.253.233.218:8443:127.0.0.1:8443 https://5.253.233.218:8443/api/method/ping)
python3 -c 'import json,sys;sys.exit(json.loads(sys.argv[1]).get("message")!="pong")' "$pong"
echo "PASS: rehearsal data verified and local HTTPS proxy returned pong."
echo "Windows browser sign-in and reboot recovery require independent verification."
