"""Apply each mutant to the mutant copy, run the named tests, restore. Prints one line per mutant."""

import os
import subprocess
import sys
from pathlib import Path

SP = Path(sys.argv[1])
MUT = SP / "mut2"
PY = SP / "export2" / ".venv" / "bin" / "python"
EXT = ["tests/external/test_call_queue.py", "tests/external/test_rpc_client.py",
       "tests/external/test_proxy_logging.py", "tests/external/test_mcp_surface.py",
       "tests/external/test_headless_two_process.py", "tests/external/test_gui_external_proxy.py",
       "tests/external/test_rpc_listener.py", "tests/external/test_operator_settings.py"]

MUTANTS = [
    ("M1 queue limit ignored", "src/freecad_buddy/hosts/rpc_proxy.py",
     "if not self._lock.acquire(timeout=self._limit_s):",
     "if not self._lock.acquire():"),
    ("M2 refusal sends the call anyway", "src/freecad_buddy/hosts/rpc_proxy.py",
     "            return _bridge_busy(self._limit_s)\n",
     "            send()\n            return _bridge_busy(self._limit_s)\n"),
    ("M3 refusal sets a suspect mark", "src/freecad_buddy/adapters/mcp_server.py",
     "    return bool(isinstance(data, dict) and data.get(\"marshal_timeout\"))",
     "    return True"),
    ("M4 proxy read timeout claims started false", "src/freecad_buddy/adapters/rpc_client.py",
     "\"data\": {\"marshal_timeout\": False, \"maybe_still_running\": True},",
     "\"data\": {\"marshal_timeout\": False, \"maybe_still_running\": True, \"started\": False},"),
    ("M5 GUI read margin 0", "src/freecad_buddy/hosts/gui_external/entry.py",
     "_READ_MARGIN_S = 5.0", "_READ_MARGIN_S = 0.0"),
    ("M6 headless read margin 5", "src/freecad_buddy/hosts/headless/entry.py",
     "read_margin_s=0.0,", "read_margin_s=5.0,"),
    ("M7 timeout_s over cap clamped", "src/freecad_buddy/usecases/script_exec.py",
     "    if seconds > cap_s:\n        raise ValidationError(",
     "    if seconds > cap_s:\n        return cap_s\n        raise ValidationError("),
    ("M8 default 30 not 120", "src/freecad_buddy/usecases/script_exec.py",
     "DEFAULT_TIMEOUT_S = 120.0", "DEFAULT_TIMEOUT_S = 30.0"),
    ("M9 handshake timeout to WORKER_CRASHED", "src/freecad_buddy/adapters/rpc_client.py",
     "        except socket.timeout:\n            return _HELLO_TIMEOUT_MESSAGE\n", ""),
    ("M10 logger propagate True", "src/freecad_buddy/adapters/mcp_server.py",
     "    root.propagate = False", "    root.propagate = True"),
    ("M11 headless bridge.busy pass-through removed", "src/freecad_buddy/hosts/headless/entry.py",
     'if envelope.get("status") != "TIMEOUT" or never_sent:', 'if envelope.get("status") != "TIMEOUT":'),
    ("M12 settings upper bound removed", "src/freecad_buddy/usecases/operator_settings.py",
     "0 < seconds <= _MAX_SECONDS", "seconds > 0"),
    ("M13 worker propagate True", "src/freecad_buddy/hosts/headless/worker.py",
     "    root.propagate = False  #", "    root.propagate = True  #"),
]

only = set(sys.argv[2:])
env = dict(os.environ, PYTHONPATH=str(MUT / "src"))
for name, rel, old, new in MUTANTS:
    if only and name.split()[0] not in only:
        continue
    path = MUT / rel
    original = path.read_text()
    assert original.count(old) == 1, (name, original.count(old))
    path.write_text(original.replace(old, new))
    try:
        proc = subprocess.run([str(PY), "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *EXT],
                              cwd=MUT, env=env, capture_output=True, text=True, timeout=900)
        lines = [l for l in proc.stdout.splitlines() if l.startswith("FAILED") or " passed" in l or " failed" in l]
        verdict = "KILLED" if proc.returncode != 0 else "SURVIVED"
        print(f"{name}: {verdict} | " + " || ".join(lines[-3:]), flush=True)
    finally:
        path.write_text(original)
