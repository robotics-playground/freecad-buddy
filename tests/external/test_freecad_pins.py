"""The supported FreeCAD build is pinned in three places that must agree (AD-11).

``ci.yml`` solves the conda environment of both FreeCAD legs from it and ``addon/package.xml``
refuses an older FreeCAD at install. A pin left on the old line passes every other test and fails
only on GitHub, so the files are parsed here.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
PACKAGE_XML = ROOT / "addon" / "package.xml"
SUPPORTED_FREECAD = "26.3"


def _jobs() -> dict:
    return yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def _create_args(job: dict) -> str:
    setup = next(step for step in job["steps"] if "setup-micromamba" in step.get("uses", ""))
    return " ".join(setup["with"]["create-args"].split())


def test_should_pin_the_supported_freecad_when_the_headless_leg_is_read():
    # Arrange
    job = _jobs()["headless"]

    # Act
    versions = {entry["freecad"] for entry in job["strategy"]["matrix"]["include"]}
    specs = _create_args(job)

    # Assert
    assert versions == {SUPPORTED_FREECAD}
    assert "freecad=${{ matrix.freecad }}" in specs


def test_should_pin_the_supported_freecad_when_the_render_leg_is_read():
    # Arrange
    job = _jobs()["render"]

    # Act
    specs = _create_args(job)

    # Assert
    assert f"freecad={SUPPORTED_FREECAD}" in specs.split()


def test_should_require_the_supported_freecad_when_the_addon_metadata_is_read():
    # Arrange
    root = ElementTree.parse(PACKAGE_XML).getroot()

    # Act
    minimum = root.findtext("{*}freecadmin") or root.findtext("freecadmin")

    # Assert
    assert minimum == SUPPORTED_FREECAD
