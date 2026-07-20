import json
import tempfile
import unittest
from pathlib import Path

from control_science_literature_mcp.constants import CONTROL_JOURNALS
from control_science_literature_mcp.profiles import (
    JournalConfigurationError,
    default_config_path,
    effective_source_ids,
)


class JournalProfilesTests(unittest.TestCase):
    def test_default_source_ids_match_control_journal_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            source_ids = effective_source_ids(Path(directory) / "missing.json")

        self.assertEqual(source_ids, tuple(CONTROL_JOURNALS.values()))

    def test_include_and_exclude_sources_are_applied(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journals.json"
            path.write_text(
                json.dumps(
                    {
                        "include_sources": ["S123456789"],
                        "exclude_sources": ["S51360982", "S123456789"],
                    }
                ),
                encoding="utf-8",
            )

            source_ids = effective_source_ids(path)

        self.assertNotIn("S51360982", source_ids)
        self.assertNotIn("S123456789", source_ids)
        self.assertIn("S184954342", source_ids)

    def test_include_sources_adds_a_new_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journals.json"
            path.write_text(
                json.dumps({"include_sources": ["S123456789"]}),
                encoding="utf-8",
            )

            source_ids = effective_source_ids(path)

        self.assertEqual(source_ids[-1], "S123456789")

    def test_invalid_configuration_is_rejected(self):
        configs = [
            [],
            {"unknown": []},
            {"include_sources": "S123456789"},
            {"exclude_sources": ["not-a-source"]},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journals.json"
            for config in configs:
                with self.subTest(config=config):
                    path.write_text(json.dumps(config), encoding="utf-8")
                    with self.assertRaises(JournalConfigurationError):
                        effective_source_ids(path)

    def test_configuration_cannot_remove_every_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journals.json"
            path.write_text(
                json.dumps({"exclude_sources": list(CONTROL_JOURNALS.values())}),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                JournalConfigurationError, "cannot remove every"
            ):
                effective_source_ids(path)

    def test_environment_can_set_the_configuration_path(self):
        path = default_config_path(
            {
                "CONTROL_SCIENCE_LITERATURE_MCP_CONFIG": (
                    "C:/research/journals.json"
                )
            }
        )

        self.assertTrue(
            str(path).endswith("research\\journals.json")
            or str(path).endswith("research/journals.json")
        )


if __name__ == "__main__":
    unittest.main()
