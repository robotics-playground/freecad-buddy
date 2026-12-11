"""``queries._status_string``: a frozen object is not an error; a frozen object in error is."""

from freecad_buddy.usecases import queries


class _Object:
    def __init__(self, status):
        self._status = status

    def getStatusString(self):  # noqa: N802 - FreeCAD API name
        return self._status


def test_Should_report_no_error_When_the_object_is_frozen_and_healthy():
    # Arrange
    target = _Object("Freezed")

    # Act
    status = queries._status_string(target)

    # Assert
    assert status is None


def test_Should_report_the_error_text_When_a_frozen_object_is_in_error():
    # Arrange
    target = _Object("Length of box too small")

    # Act
    status = queries._status_string(target)

    # Assert
    assert status == "Length of box too small"
