"""Tests for the nmix light group factories, using a mocked Nuke API."""

import unittest
from unittest import mock

from nmix.nuke.group_builder import build_nmix_group
from nmix.nuke.group_builder.controls import CONTROL_FACTORIES
from nmix.nuke.group_builder.nodes import create_step

PACKAGE: str = "nmix.nuke.group_builder"


class GroupBuilderTest(unittest.TestCase):
    """Check the nodes and knobs requested from Nuke."""

    def setUp(self) -> None:
        """Replace the Nuke API in every module that uses it."""
        self.nuke: mock.MagicMock = mock.MagicMock()
        for module in ("nodes", "controls", "light_group"):
            patcher = mock.patch(f"{PACKAGE}.{module}.nuke", self.nuke)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_creates_one_branch_per_layer(self) -> None:
        """Create a named grade and merge for each layer."""
        build_nmix_group(("key", "fill"))

        for node_class in ("Grade", "Merge2"):
            calls = getattr(self.nuke.nodes, node_class).call_args_list
            names = [call.kwargs["name"] for call in calls]
            self.assertEqual(names, [f"{node_class}_key", f"{node_class}_fill"])

    def test_controls_are_unique_and_linked(self) -> None:
        """Give every control its own name and link it to its layer's node."""
        build_nmix_group(("key", "fill"))

        links = self.nuke.Link_Knob.call_args_list
        solos = self.nuke.Boolean_Knob.call_args_list
        names = [call.args[0] for call in links + solos]
        expected = [f"{la}_{co}" for la in ("key", "fill") for co in CONTROL_FACTORIES]
        self.assertCountEqual(names, expected)
        self.nuke.Link_Knob.return_value.setLink.assert_any_call("Grade_fill.white")

    def test_keeps_existing_groups(self) -> None:
        """Leave the artist's existing nodes alone."""
        build_nmix_group()

        self.nuke.delete.assert_not_called()

    def test_rejects_invalid_layers(self) -> None:
        """Reject empty and duplicate layers before creating a group."""
        for layers in ((), ("key", "key")):
            with self.subTest(layers=layers), self.assertRaises(ValueError):
                build_nmix_group(layers)
        self.nuke.createNode.assert_not_called()

    def test_rejects_unknown_step(self) -> None:
        """Reject a step that has no registered factory."""
        with self.assertRaises(ValueError):
            create_step("blur", "key", None, xpos=0, ypos=0)


if __name__ == "__main__":
    unittest.main()
