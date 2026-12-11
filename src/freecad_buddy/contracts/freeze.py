"""``feature_freeze`` / ``feature_unfreeze`` wire types (AD-38). Stdlib only."""

from __future__ import annotations

from typing import Literal, TypedDict

FreezeState = Literal["frozen", "unfrozen", "error"]


class FreezeObject(TypedDict, total=False):
    name: str  # required
    state: FreezeState  # required; the state after the call
    status: str | None  # required; the error text when state is error, else None
    toggled: bool  # required; true when this call changed the state


class FreezeResult(TypedDict, total=False):
    doc: str  # required
    objects: list[FreezeObject]  # required; one entry per named object, in request order
    frozen: list[str]  # required; every frozen object of the document after the call
    # required; the document's unverified set after the call. An unfrozen object joins it, and the
    # next call that recomputes rebuilds and verifies it once.
    unverified: list[str]


__all__ = ["FreezeObject", "FreezeResult", "FreezeState"]
