"""`snapshot_save_settings`: binary BRep, a low zip level inside; operator values after."""

import pytest

from freecad_buddy.usecases import shim


class FakeParameterGroup:
    """The slice of FreeCAD's ``ParameterGrp`` the helper uses, backed by two dicts."""

    def __init__(self, booleans=None, integers=None):
        self.booleans = dict(booleans or {})
        self.integers = dict(integers or {})

    def GetBools(self):  # noqa: N802 - FreeCAD's name
        return list(self.booleans)

    def GetInts(self):  # noqa: N802
        return list(self.integers)

    def GetBool(self, key, default=False):  # noqa: N802
        return self.booleans.get(key, default)

    def GetInt(self, key, default=0):  # noqa: N802
        return self.integers.get(key, default)

    def SetBool(self, key, value):  # noqa: N802
        self.booleans[key] = value

    def SetInt(self, key, value):  # noqa: N802
        self.integers[key] = value

    def RemBool(self, key):  # noqa: N802
        self.booleans.pop(key, None)

    def RemInt(self, key):  # noqa: N802
        self.integers.pop(key, None)


def test_Should_set_binary_brep_and_the_low_level_When_inside_the_block():
    # Arrange
    parameters = FakeParameterGroup({"SaveBinaryBrep": False}, {"CompressionLevel": 7})

    # Act
    with shim.snapshot_save_settings(parameters):
        inside = (
            parameters.booleans["SaveBinaryBrep"],
            parameters.integers["CompressionLevel"],
            parameters.booleans["SaveThumbnail"],
        )

    # Assert
    assert inside == (True, shim.SNAPSHOT_COMPRESSION_LEVEL, False)


def test_Should_restore_the_operator_values_When_the_keys_were_set():
    # Arrange
    parameters = FakeParameterGroup(
        {"SaveBinaryBrep": False, "SaveThumbnail": True}, {"CompressionLevel": 7}
    )

    # Act
    with shim.snapshot_save_settings(parameters):
        pass

    # Assert
    assert parameters.booleans == {"SaveBinaryBrep": False, "SaveThumbnail": True}
    assert parameters.integers == {"CompressionLevel": 7}


def test_Should_remove_the_keys_When_they_were_absent():
    # Arrange
    parameters = FakeParameterGroup()

    # Act
    with shim.snapshot_save_settings(parameters):
        pass

    # Assert
    assert parameters.booleans == {}
    assert parameters.integers == {}


def test_Should_restore_each_key_on_its_own_When_only_one_was_set():
    # Arrange
    parameters = FakeParameterGroup(integers={"CompressionLevel": 3})

    # Act
    with shim.snapshot_save_settings(parameters):
        pass

    # Assert
    assert parameters.booleans == {}
    assert parameters.integers == {"CompressionLevel": 3}


def test_Should_restore_and_propagate_When_the_block_raises():
    # Arrange
    parameters = FakeParameterGroup({"SaveBinaryBrep": True}, {"CompressionLevel": 9})

    def act():
        with shim.snapshot_save_settings(parameters):
            raise OSError("disk full")

    # Act / Assert
    with pytest.raises(OSError, match="disk full"):
        act()
    assert parameters.booleans == {"SaveBinaryBrep": True}
    assert parameters.integers == {"CompressionLevel": 9}


def test_Should_still_restore_the_level_When_restoring_the_binary_flag_raises():
    # Arrange
    class RaisingGroup(FakeParameterGroup):
        def SetBool(self, key, value):  # noqa: N802
            if not value:
                raise OverflowError("planted restore failure")
            super().SetBool(key, value)

    parameters = RaisingGroup({"SaveBinaryBrep": False}, {"CompressionLevel": 7})

    def act():
        with shim.snapshot_save_settings(parameters):
            pass

    # Act / Assert
    with pytest.raises(OverflowError):
        act()
    assert parameters.integers == {"CompressionLevel": 7}


def test_Should_remove_the_thumbnail_key_When_it_was_absent():
    # Arrange
    parameters = FakeParameterGroup({"SaveBinaryBrep": True})

    # Act
    with shim.snapshot_save_settings(parameters):
        inside = dict(parameters.booleans)

    # Assert
    assert inside["SaveThumbnail"] is False
    assert parameters.booleans == {"SaveBinaryBrep": True}


class CIntLimitedGroup(FakeParameterGroup):
    """``SetInt`` parses a C ``int`` (``Base/ParameterPy.cpp``); larger values are unwritable."""

    def SetInt(self, key, value):  # noqa: N802
        if not -(2**31) <= value < 2**31:
            raise OverflowError("signed integer is greater than maximum")
        super().SetInt(key, value)


def test_Should_propagate_the_block_error_When_a_restore_also_raises():
    # Arrange
    parameters = CIntLimitedGroup({"SaveBinaryBrep": False}, {"CompressionLevel": 2**31})

    def act():
        with shim.snapshot_save_settings(parameters):
            raise OSError("disk full")

    # Act / Assert
    with pytest.raises(OSError, match="disk full"):
        act()
    assert parameters.booleans == {"SaveBinaryBrep": False}


def test_Should_restore_the_other_keys_and_raise_the_restore_error_When_only_a_restore_fails():
    # Arrange
    parameters = CIntLimitedGroup(
        {"SaveBinaryBrep": False, "SaveThumbnail": True}, {"CompressionLevel": 2**31}
    )

    def act():
        with shim.snapshot_save_settings(parameters):
            pass

    # Act / Assert
    with pytest.raises(OverflowError):
        act()
    assert parameters.booleans == {"SaveBinaryBrep": False, "SaveThumbnail": True}
