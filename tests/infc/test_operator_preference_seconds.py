"""In-FreeCAD test: the two seconds preferences are read from the stored FreeCAD parameters."""

import unittest

import FreeCAD as App

from freecad_buddy.usecases.operator_settings import PreferenceValues
from freecad_buddy.usecases.shim import (
    BUDDY_PARAM_PATH,
    QUEUE_LIMIT_KEY,
    SCRIPT_EXEC_MAX_TIMEOUT_KEY,
    read_operator_preferences,
)


class OperatorPreferenceSecondsTest(unittest.TestCase):
    def setUp(self):
        self.group = App.ParamGet(BUDDY_PARAM_PATH)
        self.group.RemFloat(QUEUE_LIMIT_KEY)
        self.group.RemFloat(SCRIPT_EXEC_MAX_TIMEOUT_KEY)

    def tearDown(self):
        self.group.RemFloat(QUEUE_LIMIT_KEY)
        self.group.RemFloat(SCRIPT_EXEC_MAX_TIMEOUT_KEY)

    def test_Should_read_the_defaults_When_no_value_is_stored(self):
        # Arrange
        defaults = PreferenceValues()

        # Act
        values = read_operator_preferences()

        # Assert
        self.assertEqual(values.queue_limit_s, defaults.queue_limit_s)
        self.assertEqual(values.script_exec_max_timeout_s, defaults.script_exec_max_timeout_s)

    def test_Should_read_the_stored_values_When_the_preferences_are_set(self):
        # Arrange
        self.group.SetFloat(QUEUE_LIMIT_KEY, 90.0)
        self.group.SetFloat(SCRIPT_EXEC_MAX_TIMEOUT_KEY, 300.0)

        # Act
        values = read_operator_preferences()

        # Assert
        self.assertEqual(values.queue_limit_s, 90.0)
        self.assertEqual(values.script_exec_max_timeout_s, 300.0)
