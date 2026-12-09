# Story 14.3: red team

Diff: `557364f1...5f08692f` (branch `feat/gui-responsiveness-14-3`). Code read at `5f08692f` from a `git archive` copy in the red-team scratchpad. Host tests ran in that copy with the repo `.venv` (Python 3.13.14) and `PYTHONPATH=<copy>/src`. FreeCAD did not run on the host. The `fcb-desktop` container was not used.

## Reproduced

| Id | Severity | Q | Where |
| --- | --- | --- | --- |
| RT-1 | medium (product) | Q5 | `src/freecad_buddy/adapters/rpc_client.py:143-149` |
| RT-2 | low (test gap) | Q5 (ledger R3-a, triage row 30) | `src/freecad_buddy/adapters/rpc_client.py:127-133` |

### RT-1: one malformed record in an older version folder makes discovery raise

`5f08692f` reads the records of every `v*` folder in file-time order. A record that is valid JSON but not a listener record now stops the scan before the live record is reached:

```python
# rpc_client.py:143-149
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pid = record.get("pid")                                   # AttributeError for a list / null
        if not isinstance(pid, int) or not pid_alive(pid):        # OverflowError for pid >= 2**63
```

The exception leaves `discover()`, `RpcClient.pin()` and `RpcClient.call()`. `hosts/gui_external/entry.py:146` calls `client.pin()` with no guard, so the GUI MCP proxy exits at start. The design says clients skip such a file (`integration-mcp-freecad.md` §2.6: "clients skip a file on liveness failure"). The `RpcClient` docstring says `call` never raises. The listener's own sweep already treats both inputs as possible (`rpc_listener.py:270-299` catches `AttributeError` and notes that a big pid makes `pid_alive` raise).

Regression: on `557364f1` and `882125f2` the same layout returns the live record. On `557364f1` the old folder is never read. On `882125f2` the newer folder is walked first. Only the cross-folder ranking of `5f08692f` reads the junk first.

Likelihood: low. The listener never writes such a file. It needs a hand-made, foreign or corrupt-but-parseable file in any FreeCAD user-data folder, with a newer file time than the live record.

Reproduction (`repro_rt1.py`, run with `PYTHONPATH=<checkout>/src python repro_rt1.py '<junk>'`):

```python
import json, os, sys, tempfile
from pathlib import Path
home = Path(tempfile.mkdtemp())
for n in ("FREECAD_BUDDY_RPC_DIR", "APPDATA", "XDG_DATA_HOME"):
    os.environ.pop(n, None)
os.environ["XDG_DATA_HOME"] = str(home / ".local/share")
root = home / ".local/share/FreeCAD"
def put(version, name, text, mtime):
    folder = root / version / "freecad-buddy"; folder.mkdir(parents=True, exist_ok=True)
    p = folder / name; p.write_text(text); os.utime(p, (mtime, mtime))
put("v26-3", f"rpc-{os.getpid()}.json", json.dumps({"schema": 1, "pid": os.getpid(), "host": "127.0.0.1", "port": 1, "token": "live"}), 1_000)
put("v1-1", "rpc-1.json", sys.argv[1], 2_000)
from freecad_buddy.adapters.rpc_client import RpcClient
try:
    print("pin ->", (RpcClient(pin=True).pin() or {}).get("token"))
except Exception as e:
    print("pin raised", type(e).__name__, e)
```

Output:

```
base     [1, 2]                             pin -> live
base     {"pid": 18446744073709551616}      pin -> live
mid      [1, 2]                             pin -> live
mid      {"pid": 18446744073709551616}      pin -> live
rt-14-3  [1, 2]                             pin raised AttributeError 'list' object has no attribute 'get'
rt-14-3  {"pid": 18446744073709551616}      pin raised OverflowError Python int too large to convert to C long
```

(`base` = `557364f1`, `mid` = `882125f2`, `rt-14-3` = `5f08692f`.) The same two cases as pytest (`discover()` with the live record in `v26-3`, junk in `v1-1`): `test_rt6_overflow_pid_in_an_old_folder_breaks_discovery` and `test_rt7_non_object_json_in_an_old_folder_breaks_discovery` fail on `5f08692f` and pass on `557364f1` and `882125f2`.

Fix direction (not applied): skip a record that is not a `dict`, and treat an exception from `pid_alive` as "skip this file", as the listener sweep does.

### RT-2: the per-file `stat` guard and the outer glob guard have no test

Triage row 30 says "patched: per-file `stat` guard". No test fails when either guard is removed. Mutations of the `5f08692f` copy, then `pytest tests/external/test_rpc_client.py`:

```
== M1 drop per-file stat guard: 22 passed in 0.24s
== M2 drop outer glob guard: 22 passed in 0.20s
== M3 no numeric folder key: 2 failed, 20 passed in 0.24s
== M4 ascending file time: 1 failed, 21 passed in 0.20s
== M5 rank by folder order only: 1 failed, 21 passed in 0.23s
```

The guard itself works: a red-team probe that patches `Path.stat` to raise `FileNotFoundError` for the newer file still finds the live record (`test_rt2_stat_race_file_removed_between_glob_and_stat` passed). Only the regression test is missing.

## Checked and held (with evidence)

- `_live_records` probes that pass on `5f08692f`: equal file times across folders (stable sort, newest version wins); file deleted between glob and `stat`; file deleted between `stat` and read; unreadable `v26-10/freecad-buddy/` (chmod 0) beside a live `v26-3`; unreadable `FreeCAD/` root (no raise); pinned client keeps its pid+token when another folder gets a newer record; darwin `~/Library/Application Support` branch; `APPDATA` with versioned folders (win32); `FREECAD_BUDDY_RPC_DIR` override ignores versioned folders. 10 of 14 probes passed.
- R1-5 proven: `tests/external/test_headless_worker_main.py` fails on the `557364f1` guard (`NameError: name 'confirm' is not defined`) and passes on `5f08692f`. Direct script run (`python src/freecad_buddy/hosts/headless/worker.py` with the stub on `PYTHONPATH`) prints `{"port": ...}`, exit 0. Without FreeCAD, `-m` run exits 2 with `headless host requires \`import FreeCAD\` ...`.
- Stub FreeCAD fidelity: the real `Transient.cleanup` (`docs/references/FreeCAD/src/App/FreeCADInit.py:740-752`) also deletes class/function names (`Path`, `Callable`, `utils`, ...) from `__main__`. The stub deletes only modules. The fix calls `run` from the imported copy, so it does not depend on that difference. No false pass found.
- `swap-qt-gui.sh` allow-list, run on the host with fake `readelf`/`objdump` (BSD grep, bash): 3 allowed symbols pass (exit 0); 6 rejects stop the script (exit 1): Vulkan method with tag `@@Qt_6`, `vkMapMemory2X`, `vkMapMemory`, `QWindow::hide`, `_init@Qt_6`, same method on `QVulkanWindowFunctions`.
- Dockerfile checksum (read): `echo "${FREECAD_SHA256}  /tmp/freecad.AppImage" | sha256sum -c -` in an `&&` chain; an empty or wrong digest fails the step. Builder's break-once output is in `build-14-3.md`.
- Q5 grep at `5f08692f` over `src scripts tests/close-loop tests/uat/runner tests/external`: no `v1-1` path read at run time. Hits are tests that create a `v1-1` folder on purpose and FreeCAD 1.1 measurement comments.
- Q9: `pytest tests/external` in the copy: 15 failed, 2115 passed, 6 skipped. All 15 are known host failures (13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`).
- Test doubles: patched `pid_alive` (`lambda pid: ...`) matches `pid_alive(pid: int) -> bool`. Faked `sys.platform` is the only platform read in `_appdata_dirs`. `HOME` and `USERPROFILE` set together cover `Path.home()` on POSIX and Windows.

## Not reproduced / not new

- low: `uat_watchdog.default_workdir` picks `v26-3.bak` over `v26-3` (reproduced on host). Already triage row 20, rejected. Not re-reported.
- low: `rpc_client` scans a non-version `v*` sibling (`vendor-backup`). File-time ranking makes it harmless unless the pid is alive. Close to triage row 27.
- low: a record with a reused live pid and a newer file time wins over the live listener. This is the design rule ("newest file whose pid is alive"), not a defect.
- low: `RpcClient.call` raises `OverflowError` when the only record has a huge pid. Exists on `557364f1`. RT-1 is the part this Story makes worse.
- low: `test_Should_list_the_one_base_folder_When_a_base_variable_is_set[APPDATA|XDG_DATA_HOME]` name says "one base folder", but with a `FreeCAD/` subfolder those branches return the versioned list. No wrong assertion.
- low: `scripts/automation/run_mcp_e2e.py:11` docstring still says "AppImage's FreeCAD 1.1.4 Python".
- not checked (container owned by verifier): Q1 order (baseline before image change), Q2 break-once, Q3, Q4, Q6 timing, Q7, Q8 sweeps, Q11 process list.

## Verdict

FAIL. RT-1 is a reproduced product medium. It is a regression of `5f08692f` against `882125f2` and `557364f1`, with low likelihood. No high found.
