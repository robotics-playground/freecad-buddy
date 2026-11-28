---
title: 'Make CI green on main before release 0.2.0'
type: 'bugfix'
created: '2026-11-28'
status: 'done'
route: 'oneshot'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** CI run 45733284067 on main fails 4 tests, and release 0.2.0 waits on green CI. Two tests decode UTF-8 text with the CI's ASCII locale. One test needs a `RecursionError` from `json.loads` that Python 3.14 on Linux does not raise at 50,000 levels. `feature_set_expression` accepts an integer past int32 on x86-64 Linux, and stores -2147483648.

**Approach:** Give the two decoding tests an explicit `utf-8` encoding. Make the nested-file test raise `RecursionError` from the decoder on every platform. Refuse an integer property value whose magnitude exceeds 2147483647 with `expression.value_out_of_range`, the same bound `feature_set_parameters` uses.

</frozen-after-approval>

## Implementation Notes

Evidence:
- `python:3.14-slim`: `json.loads('['*50000)` raises `JSONDecodeError`; `RecursionError` comes only near 5,000,000 levels, beyond the 64 KiB `_DISCOVERY_FILE_LIMIT_BYTES`. Product guard `except Exception` in `RpcListener._sweep_orphan_discovery` is correct; only the test is platform-bound.
- FreeCAD `src/App/Expression.cpp:350-351` `essentiallyInteger`: `l = static_cast<int>(intpart);` for a whole number above `INT_MAX`. On x86-64 Linux, `3000000000` evaluates to `-2147483648` (container FreeCAD 1.1.4 probe: `evalExpression("3000000000") -> -2147483648`, stored `-2147483648`). Windows `long` is 32-bit, so the value stays a float and the scratch probe clamps it: the host suite passed.
- The guard rejects `abs(value) > 2147483647`, so the wrapped `-2147483648` and the negated wrap `2147483648` are both refused on every platform.

Files:
- `src/freecad_buddy/usecases/features.py` -- `_range_problem`: integer bound before the scratch probe.
- `tests/infc/test_feature_expressions.py` -- a test that refuses `-2147483648`, and a test that binds `+-2147483647`.
- `tests/external/test_feature_contract.py`, `tests/external/test_gate_g1_exit.py` -- explicit `utf-8`.
- `tests/external/test_rpc_listener.py` -- decoder raises `RecursionError`.
- `mcp-tools-design.md` -- the `expression.value_out_of_range` line states the int32 bound.

## Verification

- Host (Windows, FreeCAD 1.1.4, Python 3.13): ruff check, check_imports, check_status_vocab, gen_schemas --check, check_skill_shape, check_provenance OK; pytest external 2123 passed (the GIL timing test failed once, passed alone: known flaky); infc 1531 OK.
- `python:3.14-slim` with `LC_ALL=C PYTHONUTF8=0 PYTHONCOERCECLOCALE=0` (encoding `ANSI_X3.4-1968`): the 3 external test targets 76 passed; with the origin/main test files, `test_feature_contract` and `test_rpc_listener` fail as on CI. The `test_gate_g1_exit` failure did not reproduce there (the child wrote ASCII); the explicit decode is correct for either output.
- Container FreeCAD 1.1.4 (Linux): `RoundTwoRefusalTest` fails 2 on origin/main code as on CI, passes 13/13 with the fix; Windows FreeCAD 1.1.4 passes 13/13.
- Success condition: the `ci` workflow is green on the PR.

## Review Triage Log

- ARM64 saturates to 2147483647 -- medium, real by the C++ rule, not probed; old behaviour; deferred. Comment and spec now say x86-64.
- `_binding_problems` cannot see the wrap -- maybe-false (needs a whole-number float result); deferred.
- Guard belongs in `_value_problem` for non-root paths -- false: an integer property has no sub-path; a non-root leaf (`.Placement.Base.x`) is a float.
- Test name wrong for -2147483648 -- low; patched: own test.
- No accepted-boundary test -- low; patched.
- Message shows the wrapped value -- low; patched: wrap hint when the value is -2147483648.
- `json.loads` patch is global and ignores the payload -- low, rejected: monkeypatch restores it after the test, the listener passes `str` only, and the test targets the `RecursionError` path.
- Other `text=True` calls -- low; deferred, they pass today.
- Unrelated ruff reformat in `test_feature_contract.py` -- low; patched: reverted.
- Spec has no verification section -- low; patched.
- Mixed `±` and `+-` in one design-doc line -- low; patched.
