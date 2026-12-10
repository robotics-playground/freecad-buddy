# H1 investigation: FreeCAD freezes after a long VarSet edit

Investigator: investigate-h1 (opus, high). Date: 2026-12-10 UTC (container clock).
Head: `797f700f` (`src/` equals `60192b92`). Method: `ultrathink-protocol`.
Evidence folder: `tests/uat/run/2026-12-11-h1-investigate/` (`drive.py`, `procmon.sh`, `fh-*.txt`, `proc-*.txt`, `addon-run1.log`).

## 1. Verdict

**Root cause (verified):** after a call times out, the listener posts the next call to the Qt main thread. FreeCAD runs a nested Qt event loop inside `FreeCAD.openDocument` (the snapshot restore of the timed-out mutation). That loop delivers the new call re-entrantly on the same thread. The new call then waits forever on the document registry lock (`threading.Lock`, not re-entrant), which the outer mutation on the same thread already holds. Result: a self-deadlock on the main thread.

Evidence (run 1, head image, `fh-run1.txt`, main thread `0x00007ffff6394400`, one stack, most recent call first):

```
File ".../usecases/documents.py", line 813 in document_list        <- with self._lock:   (waits)
File ".../hosts/gui_addon/pump.py", line 34 in customEvent          <- nested delivery
File ".../usecases/transaction.py", line 387 in _restore_from_snapshot  <- restored = FreeCAD.openDocument(snapshot_path)
File ".../usecases/transaction.py", line 451 in _prove_rollback
File ".../usecases/transaction.py", line 846 in _bracket
...
File ".../usecases/documents.py", line 456 in with_document         <- with self._lock:   (holds)
File ".../usecases/features.py", line 2856 in feature_set_parameters
File ".../hosts/gui_addon/pump.py", line 34 in customEvent          <- outer delivery
```

`documents.py:407` is `self._lock = threading.Lock()`. Same thread, second `acquire`, no timeout: it never returns. The thread state confirms a blocked wait, not a busy loop (`proc-run1.txt`):

```
=== 17:44:58Z  13974 [freecad] state,utime,stime=R 15484 294 wchan=0
=== 17:45:04Z  13974 [freecad] state,utime,stime=S 15994 314 wchan=futex_wait
=== 17:45:37Z  13974 [freecad] state,utime,stime=S 15994 314 wchan=futex_wait
```

So the answers to the three key questions:

1. **What the main thread does at 0 CPU:** it waits in `futex_wait` on the registry lock that it holds itself. It is a deadlock, not a slow wait. Nothing can wake it.
2. **A/B:** it reproduces on images built at `f57cd343` (before 14.7a) and `464549a8` (before 14.1/14.2/14.4/14.5), with the same stack. No bisect is needed: all parts are older than Epic 14.
3. **Bridge or FreeCAD:** the bridge. FreeCAD alone finishes the same work. In the control run (run 2) the client sent nothing during the long call. The main thread finished the whole edit plus rollback and went back to idle (`ppoll`). The next call answered in 0.14 s.

## 2. Symptom, stated precisely

- Setup: `fcb-desktop`, FreeCAD 26.3, amd64 under Rosetta. Copy of the reference document (`copy.FCStd`, 123 objects) at `/tmp/fcb-h1/bench.FCStd` in the container.
- Steps: `document_open`, then at once `feature_set_parameters` on VarSet `sensor_parameters.leg_bottom_left_minus_x = 31.2 mm` (normal path), then one more call (`document_list`) as soon as the edit returns `TIMEOUT`.
- Expected: the edit is slow, then FreeCAD comes back and the next call answers.
- Observed: the edit returns `TIMEOUT` at 123-130 s. The next call returns `TIMEOUT` with `marshal_timeout: true`. From then on, the main thread sits at 0 CPU in state `S` (`futex_wait`) and never runs again. Every later call times out. Only `fcb-freecad stop` (kill) recovers.

## 3. Steps

### Step 1. Is the main thread busy or blocked, and where?

THOUGHT: py-spy is denied. A `faulthandler` watchdog dumps every Python thread from its own C thread and does not need the GIL. If the main thread is in a deadlock, the dump shows the Python frame it waits in. `/proc/<pid>/task/*/stat` and `wchan` tell busy (`R`) from blocked (`S`, `futex_wait`).

ACTION: `drive.py recompute 60 fh-run1.txt` on the head image. The script creates a scratch document, arms `faulthandler.dump_traceback_later(60, repeat=True, file=...)` through `script_exec`, closes the scratch document, then runs the steps in section 2. `procmon.sh` samples every thread every 5 s.

OBSERVATION:

```
[   8.89] 17:42:31Z document_open: 7.96s status=OK
[ 132.28] 17:44:34Z feature_set_parameters: 123.39s status=TIMEOUT data={"marshal_timeout": true, "maybe_still_running": true}
[ 162.40] 17:45:04Z document_list: 30.12s status=TIMEOUT data={"marshal_timeout": true, "maybe_still_running": true}
```

Dumps of the main thread:
- at 60 s: `transaction.py, line 779 in _bracket` (`document.recompute()` of the edit);
- at 120 s: `transaction.py, line 833 in _bracket` (`document.recompute()` after `abortTransaction`: the edit failed and rolls back);
- at 180 s: the nested stack in section 1, `document_list` inside `_restore_from_snapshot`.

The main thread was `R` (100 % CPU) from 17:42:28Z to 17:44:58Z, then `S futex_wait` from 17:45:04Z with `utime` frozen at 15994. The model changes from "FreeCAD hangs in a slow recompute" to "a second bridge call runs inside the first one and blocks on a lock".

### Step 2. Source of the nested event loop

THOUGHT: `customEvent` can only run inside the outer call if FreeCAD processes Qt events on the main thread.

ACTION: read the frame line and grep the FreeCAD source clone for `processEvents`.

OBSERVATION: `transaction.py:387` is `restored = FreeCAD.openDocument(snapshot_path)`. FreeCAD's progress sequencer pumps events every 500 ms during long operations (`docs/references/FreeCAD/src/Gui/ProgressBar.cpp:178-189`, `SequencerBar::checkAbort`):

```
if (d->checkAbortTime.elapsed() < 500) { return; }
d->checkAbortTime.restart();
qApp->processEvents();
```

`processEvents` delivers posted events, so the `_CallEvent` that `pump.py:28` posted runs at once. The exact FreeCAD call that pumped (sequencer or another `processEvents` site) is not identified; the faulthandler stack shows only Python frames. The mechanism does not depend on it.

### Step 3. Control: same long edit, no second call (falsification)

THOUGHT: if the cause is the re-entrant second call, then the same edit with no call during it must not freeze. If FreeCAD itself hangs, this run freezes too.

ACTION: `drive.py recompute 60 fh-run2.txt 240`: identical to step 1, but the client waits 240 s after the `TIMEOUT` before `document_list`. One variable changed.

OBSERVATION:

```
[ 134.54] 17:49:23Z feature_set_parameters: 125.16s status=TIMEOUT ... "listener read timed out" data={"marshal_timeout": false, ...}
[ 374.68] 17:53:23Z document_list: 0.14s status=OK
```

`proc-run2.txt`: `R` until 17:50:13Z, then `S ... wchan=__arm64_sys_ppoll` (idle Qt loop) from 17:50:33Z. The third dump shows the main thread past the restore (`transaction.py, line 454 in _prove_rollback`, a fingerprint of the restored document): the restore ran with no nested call and completed. Hypothesis survives a test that could refute it. FreeCAD alone does not freeze; the full edit with rollback takes about 3 min 10 s on this container.

### Step 4. A/B on older images

THOUGHT: `pump.py` and `marshal.py` are identical at `464549a8`, `f57cd343` and the head (`git diff --stat` empty). The registry `threading.Lock()` and `FreeCAD.openDocument(snapshot_path)` exist at both commits. Prediction: both freeze with the same stack.

ACTION: `git archive <sha>`, `build_addon.py --release` in the export, `docker buildx build --platform linux/amd64 --build-context addon=<export>/dist/addon -t fcb-desktop:h1-<sha> tests/close-loop/docker` (the Dockerfile is the same at all three commits), retag as `fcb-desktop:local`, `docker compose up -d`. The installed `.py` files were compared by md5 with the export: identical (73 files at `f57cd343`, 72 at `464549a8`). The tool has no `recompute` argument before 14.7a, so `drive.py legacy` leaves it out.

OBSERVATION: both froze. Main-thread stack at 180 s on both (`fh-run3b-f57cd343.txt`, `fh-run4-464549a8.txt`):

```
File ".../usecases/documents.py", line 733 in document_list         <- with self._lock:
File ".../hosts/gui_addon/pump.py", line 34 in customEvent
File ".../usecases/transaction.py", line 357 in _restore_from_snapshot  <- FreeCAD.openDocument(snapshot_path)
File ".../usecases/transaction.py", line 417 in _prove_rollback
...
File ".../usecases/documents.py", line 432 in with_document
```

Thread state after the second call: `S ... wchan=futex_wait`, `utime` flat (`proc-run3b-f57cd343.txt`: 16195 at 18:03:37Z, 18:03:44Z, 18:03:50Z; `proc-run4-464549a8.txt`: 17263 at 18:08:19Z to 18:08:32Z).

Origin: the snapshot restore by `openDocument` came with `a66eb3db` (story 3-2, mutation protocol). The pump came with `aeec84d5` (story 1-8). The registry lock came with `d541eb52` (story 1-4).

## 4. A/B table

| Image | Addon md5 check | Runs | Second call | Froze | Main-thread stack in the freeze |
| --- | --- | --- | --- | --- | --- |
| head `797f700f` (`e9460cb55bb8`) | equal to `src/` at `60192b92` (verifier) | run 1 | `document_list` at once after `TIMEOUT` | yes | `document_list` (`documents.py:813`) inside `_restore_from_snapshot` (`transaction.py:387`) |
| head `797f700f` | same | run 2 (control) | `document_list` 240 s after `TIMEOUT` | no (`document_list` OK in 0.14 s) | idle `ppoll` from 17:50:33Z |
| `f57cd343` (before 14.7a) | 73 files identical | run 3 | at once | yes | (stack file lost; thread state `futex_wait`, `utime` flat at 17500) |
| `f57cd343` | same | run 3b | at once | yes | `document_list` (`documents.py:733`) inside `_restore_from_snapshot` (`transaction.py:357`) |
| `464549a8` (before 14.1/14.2/14.4/14.5) | 72 files identical | run 4 | at once | yes | same as run 3b |

Freeze rate when a second call arrives during the restore: 4 of 4. With no second call: 0 of 1.

## 5. Why only 2 of 3 earlier runs froze

- The freeze needs two things together: (a) a call that outlasts its budget, so that the listener stops waiting and accepts the next call; (b) the outer call reaches a FreeCAD routine that pumps Qt events while the next call is posted.
- Verifier run C (deferred, 28.47 s) stayed inside its budget. No second call was posted, so no freeze.
- Verifier runs A and B and runs 1, 3b, 4 here outlasted the budget, and a call followed.
- Run A (deferred path) is not reproduced here. The same mechanism explains it if the deferred call pumped events (for example in its `saveCopy`, fingerprint or the open) while the next call was posted. Not verified.

## 6. Side observations (not the cause)

- The edit is long because it fails and rolls back. The dumps show `document.recompute()` of the edit (line 779), then `abortTransaction` and a second recompute (line 833), then the restore from the snapshot and a third recompute and fingerprint (lines 451-454). `/tmp/freecad.log` holds `seat_plug: Null shape` (R3-O4). On this container one such call takes about 3 min 10 s, which exceeds the 120 s budget.
- The `TIMEOUT` reply sometimes comes from the proxy (`"listener read timed out"`, `marshal_timeout: false`, run 2 at 125.16 s; run 4 at 130.14 s) instead of the listener (run 1 at 123.39 s). Likely cause: the listener thread needs the GIL to wake from `done.wait` and the main thread holds it during the recompute. Not verified. It does not change the deadlock.
- The registry lock is the trigger that turns re-entry into a deadlock. Re-entry is the defect. A nested call that took no lock would run in the middle of another call's open transaction.

## 7. What was not run

- The same VarSet edit through FreeCAD's own Python console with `cua-driver` (no bridge). Not needed: run 2 shows that FreeCAD completes the identical work when no second bridge call arrives.
- A native stack dump. py-spy was denied by the permission classifier before this task; not retried.

## 8. Fix direction

- Do not make the registry lock re-entrant (`RLock`). That turns the deadlock into a nested mutation inside another mutation's transaction.
- Primary fix, `adapters/marshal.py` (`Marshal.call`), stdlib only, testable in `tests/external`: keep the completion event of the last submitted call. While a call that timed out has not finished, do not submit a new one. Answer at once with a refusal that states `started: false` (the call never ran), for example the 14.4 `bridge.busy` shape, or wait for the rest of the new call's budget and then refuse. So no second `_CallEvent` exists while the main thread is inside FreeCAD. This also stops late calls from piling up behind an abandoned call.
- Defence in depth, `hosts/gui_addon/pump.py` (`QtMainThreadExecutor.customEvent`): mark when a call is running. A `_CallEvent` that arrives while one runs goes to a Python queue and runs after the outer call returns, never nested. This also covers a future path that posts without the marshal.
- Test: an external test with a fake executor that runs the second submission inside the first (models `processEvents`). Today it deadlocks or nests; after the fix it is refused or deferred. A container UAT: repeat `drive.py recompute 60 <out>` (run 1). Expected after the fix: the `document_list` returns a busy refusal or waits, the main thread returns to `ppoll`, and the next call answers.
- Story fit: none of the planned stories. 14.9 is the FreeCAD object `Freeze` feature (CAP-7), 14.10 is the overhead budget, 14.8 is `document_batch`. The defect sits in the timeout path of CAP-2 (story 14.4: queue, `bridge.busy`, run budgets). Recommend its own story (for example 14.4b "no re-entrant main-thread dispatch after a timeout"), high priority: any slow call followed by any other call can kill the GUI. The slow failing VarSet edit (R3-O4 plus about 3 min of rollback) belongs to 14.10.

## 9. End state

- Container `fcb-desktop` runs the head image `fcb-desktop:local` (`sha256:e9460cb55bb8...`). Installed `.py` files equal `git archive 797f700f src` (74 files, md5). FreeCAD pid 263 started, `document_list` returns 0 documents.
- A/B images `fcb-desktop:h1-f57cd343` and `fcb-desktop:h1-464549a8` and the backup tag `fcb-desktop:h1-head` are removed. Scratch exports removed. No monitor or driver process runs. `/tmp/fcb-h1` went with the recreated container.
- Nothing committed. Main working tree unchanged except the new evidence folder and this file.
