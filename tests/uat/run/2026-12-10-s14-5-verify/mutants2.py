"""Apply one mutant at a time to the export, run the related tests, restore, record the verdict."""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(sys.argv[1])
CP = "src/freecad_buddy/adapters/call_progress.py"
RQ = "src/freecad_buddy/hosts/rpc_proxy.py"
MS = "src/freecad_buddy/adapters/mcp_server.py"
GE = "src/freecad_buddy/hosts/gui_external/entry.py"
HE = "src/freecad_buddy/hosts/headless/entry.py"
RL = "scripts/automation/mcp_cache_proxy.py"
TESTS = [
    "tests/external/test_call_progress.py",
    "tests/external/test_call_queue.py",
    "tests/external/test_run_read_margin.py",
    "tests/external/test_mcp_cache_proxy.py",
    "tests/external/test_headless_two_process.py",
    "tests/external/test_mcp_surface.py",
]

MUTANTS = [
    ("R1 post-envelope cancel swallow removed", [(CP,
        "        except anyio.get_cancelled_exc_class():\n            # A cancel that lands after FreeCAD answered must not discard the answer: the caller\n            # records it (audit, suspect set) and then raises the cancel through surface_cancel.\n            if envelope is None:\n                raise\n",
        "")]),
    ("R1b swallow always re-raises", [(CP,
        "            if envelope is None:\n                raise\n",
        "            raise\n")]),
    ("R2 not-sent audit close dropped", [(MS,
        "            if before_first:\n                _audit_safe(audit.after, event, tool_name, doc, args, None)\n            raise",
        "            raise")]),
    ("M1 ticker sends without a token", [(CP,
        "    if token is None:\n        return None\n    return ProgressTarget(",
        "    return ProgressTarget(")]),
    ("M1b dispatch ticks with a dummy target when none given", [(CP,
        "                if target is not None:\n                    group.start_soon(_tick, progress, target, PROGRESS_INTERVAL_S)",
        "                if target is None:\n                    target = ProgressTarget(session=None, request_id=None, token='x')\n                group.start_soon(_tick, progress, target, PROGRESS_INTERVAL_S)")]),
    ("M2 interval constant 6 s", [(CP, "PROGRESS_INTERVAL_S = 5.0", "PROGRESS_INTERVAL_S = 6.0")]),
    ("M2b ticker ignores the interval constant (hard 6 s)", [(CP,
        "group.start_soon(_tick, progress, target, PROGRESS_INTERVAL_S)",
        "group.start_soon(_tick, progress, target, 6.0)")]),
    ("M3 ticker not stopped at completion (one shielded extra tick)", [(CP,
        "        await anyio.sleep(interval_s)\n",
        "        with anyio.CancelScope(shield=True):\n            await anyio.sleep(interval_s)\n")]),
    ("M3b ticker detached from the call (keeps ticking after return)", [(CP,
        "                    group.start_soon(_tick, progress, target, PROGRESS_INTERVAL_S)",
        "                    import asyncio; asyncio.ensure_future(_tick(progress, target, PROGRESS_INTERVAL_S))")]),
    ("M4 send failure fails the call", [(CP,
        '            logger.warning("progress notification failed; no more are sent", exc_info=True)\n            return',
        '            raise')]),
    ("M5a cancel flag never set", [(CP,
        "    finally:\n        progress.cancelled.set()",
        "    finally:\n        pass")]),
    ("M5b queue ignores cancel while waiting and at the turn", [(RQ,
        "            if progress is not None and progress.cancelled.is_set():\n                return False\n",
        ""), (RQ,
        "                if progress.cancelled.is_set():\n                    return _bridge_busy_cancelled()\n                refusal",
        "                refusal")]),
    ("M5c queue ignores cancel at the turn only", [(RQ,
        "                if progress.cancelled.is_set():\n                    return _bridge_busy_cancelled()\n                refusal",
        "                refusal")]),
    ("M6 surface_cancel is a no-op", [(CP,
        "    await anyio.lowlevel.checkpoint_if_cancelled()",
        "    return")]),
    ("M6b surface_cancel call removed from GUI proxy only", [(GE,
        "        await surface_cancel()\n", "")]),
    ("M6c surface_cancel call removed from headless only", [(MS,
        "        await surface_cancel()\n", "")]),
    ("M7 suspect mark after the queue frees (after_send not called)", [(RQ,
        "            if progress is not None and progress.after_send is not None:\n                progress.after_send(envelope)\n",
        "")]),
    ("M7b before_send check skipped at the turn", [(RQ,
        "                refusal = progress.before_send() if progress.before_send is not None else None",
        "                refusal = None")]),
    ("M8 hung hint after 2", [(RQ, "_HUNG_AFTER_REFUSALS = 3", "_HUNG_AFTER_REFUSALS = 2")]),
    ("M8b hung hint after 4", [(RQ, "_HUNG_AFTER_REFUSALS = 3", "_HUNG_AFTER_REFUSALS = 4")]),
    ("M8c hung counter never resets", [(RQ,
        "            self._handshake_refusals = 0\n            return envelope",
        "            return envelope")]),
    ("M9a GUI margin 0", [(GE, "read_margin_s=_READ_MARGIN_S,", "read_margin_s=0.0,")]),
    ("M9b headless margin 5", [(HE, "read_margin_s=0.0,", "read_margin_s=5.0,")]),
    ("M10a relay drops progress (no callback)", [(RL,
        "                params.name, params.arguments, self._progress_relay(params)",
        "                params.name, params.arguments, None")]),
    ("M10b relay sends under a wrong token", [(RL,
        "                    token, progress, total, message, related_request_id=context.request_id",
        "                    'relay', progress, total, message, related_request_id=context.request_id")]),
    ("M10c relay sends progress even without a token", [(RL,
        "        if token is None:\n            return None\n        context = self.server.request_context",
        "        context = self.server.request_context")]),
    ("M10d relay drops related_request_id", [(RL,
        "                    token, progress, total, message, related_request_id=context.request_id",
        "                    token, progress, total, message")]),
]


def main() -> None:
    only = set(sys.argv[2:])
    for label, edits in MUTANTS:
        if only and label.split()[0] not in only:
            continue
        saved = {}
        try:
            for rel, old, new in edits:
                path = ROOT / rel
                text = saved.setdefault(rel, path.read_text())
                current = path.read_text()
                assert current.count(old) == 1, f"{label}: anchor count {current.count(old)} in {rel}"
                path.write_text(current.replace(old, new))
            run = subprocess.run(
                ["uv", "run", "--no-sync", "pytest", "-q", "-p", "no:cacheprovider", "-x", "--timeout=60", *TESTS]
                if False else
                ["uv", "run", "--no-sync", "pytest", "-q", "-p", "no:cacheprovider", *TESTS],
                cwd=ROOT, capture_output=True, text=True, timeout=600,
            )
            tail = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else run.stderr[-200:]
            failed = [line.split(" - ")[0].split("::")[-1] for line in run.stdout.splitlines() if line.startswith("FAILED")]
            verdict = "KILLED" if run.returncode != 0 else "SURVIVED"
            print(f"{verdict} | {label} | {tail} | {'; '.join(failed[:4])}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"KILLED(timeout) | {label} | suite hung >600 s", flush=True)
        finally:
            for rel, text in saved.items():
                (ROOT / rel).write_text(text)


main()
