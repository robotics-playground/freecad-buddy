# CI fix 14.3b: `headless (26.3, 3.11)` probe test

## Failure

CI run 48415948072, commit 66e8d77b, step `Two-process headless host`:
`test_should_hold_no_mcp_when_the_worker_has_built_its_registry` exited with status 1. The
test did not print the child stderr.

## Verified cause

The test child runs `python -c <_WORKER_PROBE>`. Its namespace is `__main__`.
`worker.verify_freecad_importable()` runs the first `import FreeCAD`. On FreeCAD 26.3 that import
runs `Transient.cleanup` (`docs/references/FreeCAD/src/App/FreeCADInit.py:740`). It deletes every
module-valued global except `__builtins__`, `FreeCAD`, `App`, `os`, `sys`, `traceback`, `inspect`.
The probe bound `worker` and `json` as modules. Both were gone on the next line.

Evidence, conda 26.3 container, same env as `ci.yml`:

    File "<string>", line 8, in <module>
    NameError: name 'worker' is not defined

Same effect as story 14.3 (`python -m ...headless.worker`). Product code is not affected:
`worker.py` already imports `run` from the module copy.

## Fix

Test only, `tests/external/test_headless_two_process.py`:

- `_WORKER_PROBE` binds functions and classes (`build_registry`, `verify_freecad_importable`,
  `dumps`), which cleanup keeps. It uses `sys` for `sys.modules`.
- `_probe_modules` now asserts the child return code and shows the child stderr on failure.

## Proof (throwaway container `mambaorg/micromamba:2.0.5`, `freecad=26.3 python=3.11`)

- Before: `1 failed, 2 passed` (`hold_no_mcp` FAILED).
- After: `3 passed` (`single_process_surface`, `hold_no_freecad`, `hold_no_mcp`).
