"""Operator settings: the preference page values and the precedence rule that merges them.

An environment variable that is already set wins; otherwise the preference applies; otherwise the
default. The GUI host turns the preferences into ``FREECAD_BUDDY_*`` variables once, at bridge
start, so every reader — including the MCP proxy child, which inherits the environment — sees one
effective value. Stdlib-only so pytest can import it without FreeCAD.
"""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from freecad_buddy.usecases.capabilities import (
    AUTO_APPROVE_VARIABLE,
    SCRIPT_EXEC_UNATTENDED_VARIABLE,
    SCRIPT_EXEC_VARIABLE,
    UNATTENDED_VARIABLE,
)

NO_AUTO_MCP_VARIABLE = "FREECAD_BUDDY_NO_AUTO_MCP"
MCP_CMD_VARIABLE = "FREECAD_BUDDY_MCP_CMD"
AUDIT_LOG_VARIABLE = "FREECAD_BUDDY_AUDIT_LOG"
WORKDIR_VARIABLE = "FREECAD_BUDDY_WORKDIR"
QUEUE_LIMIT_VARIABLE = "FREECAD_BUDDY_QUEUE_LIMIT_S"
SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE = "FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT"

logger = logging.getLogger("freecad_buddy.operator_settings")
_warned: set[tuple[str, str]] = set()

# The longest wait a lock or a socket accepts (about 9.2e9 s on Linux, 4.3e6 s on Windows), cut to
# 1e9 s so a read timeout of budget plus margin stays inside it.
_MAX_SECONDS = min(threading.TIMEOUT_MAX, 1e9)

DEFAULT_QUEUE_LIMIT_S = 60.0
DEFAULT_SCRIPT_EXEC_MAX_TIMEOUT_S = 600.0

OPERATOR_VARIABLES = (
    AUTO_APPROVE_VARIABLE,
    SCRIPT_EXEC_VARIABLE,
    UNATTENDED_VARIABLE,
    SCRIPT_EXEC_UNATTENDED_VARIABLE,
    NO_AUTO_MCP_VARIABLE,
    MCP_CMD_VARIABLE,
    AUDIT_LOG_VARIABLE,
    WORKDIR_VARIABLE,
    QUEUE_LIMIT_VARIABLE,
    SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE,
)


@dataclass(frozen=True)
class PreferenceValues:
    """The operator settings stored on the FreeCAD Buddy preference page."""

    auto_approve: bool = True
    script_exec: bool = True
    auto_start_mcp: bool = True
    mcp_command: str = ""
    uv_path: str = ""
    audit_log_path: str = ""
    queue_limit_s: float = DEFAULT_QUEUE_LIMIT_S
    script_exec_max_timeout_s: float = DEFAULT_SCRIPT_EXEC_MAX_TIMEOUT_S


def _positive_seconds(environ: Mapping[str, str], name: str, default_s: float) -> float:
    """The positive finite number of seconds ``environ[name]`` holds, else ``default_s``.

    A value that is set but unusable is named once in the log, so the operator sees why the
    default applies.
    """
    raw = environ.get(name, "")
    try:
        seconds = float(raw)
    except ValueError:
        seconds = math.nan
    if math.isfinite(seconds) and 0 < seconds <= _MAX_SECONDS:
        return seconds
    if raw and (name, raw) not in _warned:
        _warned.add((name, raw))
        logger.warning(
            "%s=%r is not a number of seconds between 0 and the platform limit; using %g",
            name,
            raw,
            default_s,
        )
    return default_s


def queue_limit_s(environ: Mapping[str, str]) -> float:
    """How long a call may wait in the proxy queue before ``bridge.busy`` refuses it (AD-27)."""
    return _positive_seconds(environ, QUEUE_LIMIT_VARIABLE, DEFAULT_QUEUE_LIMIT_S)


def script_exec_max_timeout_s(environ: Mapping[str, str]) -> float:
    """The operator cap on a ``script_exec`` call's ``timeout_s`` (AD-4)."""
    return _positive_seconds(
        environ, SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, DEFAULT_SCRIPT_EXEC_MAX_TIMEOUT_S
    )


def _flag(enabled: bool) -> str:
    return "1" if enabled else "0"


def variable_is_set(environ: Mapping[str, str], name: str) -> bool:
    """Whether ``environ`` sets the operator variable ``name``, so it wins over the preference.

    The flags count as set when present, even empty, because ``Capabilities.from_env`` reads
    an empty flag as off. A path or command counts only when non-empty: the host treats an empty
    one as absent, and an empty ``FREECAD_BUDDY_AUDIT_LOG`` would name no file.
    """
    if name in (
        AUTO_APPROVE_VARIABLE,
        SCRIPT_EXEC_VARIABLE,
        UNATTENDED_VARIABLE,
        SCRIPT_EXEC_UNATTENDED_VARIABLE,
    ):
        return name in environ
    return bool(environ.get(name))


def environment_overrides(environ: Mapping[str, str]) -> dict[str, str]:
    """The operator variables ``environ`` sets, which win over the matching preferences."""
    return {name: environ[name] for name in OPERATOR_VARIABLES if variable_is_set(environ, name)}


def resolve_env_overlay(
    environ: Mapping[str, str], prefs: PreferenceValues, default_dir: Path
) -> dict[str, str]:
    """The ``FREECAD_BUDDY_*`` variables to add to ``environ``: only the ones it does not set.

    ``default_dir`` is the per-user data folder that replaces the cwd-relative defaults of the
    audit log and the workdir, which fail when FreeCAD starts from its install directory.
    """
    wanted = {
        AUTO_APPROVE_VARIABLE: _flag(prefs.auto_approve),
        SCRIPT_EXEC_VARIABLE: _flag(prefs.script_exec),
        AUDIT_LOG_VARIABLE: prefs.audit_log_path or str(default_dir / "audit.jsonl"),
        WORKDIR_VARIABLE: str(default_dir / "workdir"),
        QUEUE_LIMIT_VARIABLE: str(prefs.queue_limit_s),
        SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE: str(prefs.script_exec_max_timeout_s),
    }
    # The host treats any non-empty value as "do not start", so the key is written only to opt out.
    if not prefs.auto_start_mcp:
        wanted[NO_AUTO_MCP_VARIABLE] = "1"
    if prefs.mcp_command:
        wanted[MCP_CMD_VARIABLE] = prefs.mcp_command
    overrides = environment_overrides(environ)
    return {key: value for key, value in wanted.items() if key not in overrides}
