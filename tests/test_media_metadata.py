import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from media_metadata import DuplicateMetadataError, finalize_metadata, history_entry


class MediaMetadataTests(unittest.TestCase):
    def test_project_profile_adds_channel_cta_and_hashtags(self):
        title, description = finalize_metadata(
            "jigger",
            "Why 15ml matters",
            "A practical breakdown of pour drift during a Friday rush.",
            "15ml free-pour drift during a Friday rush",
            [],
        )

        self.assertTrue(title.endswith("#Shorts"))
        self.assertIn("barmx.pages.dev", description)
        self.assertIn("#barmx", description)
        self.assertIn("15ml free-pour drift", description)

    def test_gaming_title_is_limited_and_keeps_shorts_suffix(self):
        title, _ = finalize_metadata(
            "viral_gaming",
            "A" * 100,
            "A new and unusual gaming discovery changes how players think about stealth.",
            "a unique stealth discovery",
            [],
        )

        self.assertLessEqual(len(title), 65)
        self.assertTrue(title.endswith("#Shorts"))

    def test_recent_title_and_description_are_rejected(self):
        history = [{
            "title": "The hidden physics secret in Minecraft #Shorts",
            "description": "A rare Minecraft physics glitch changes how builders understand redstone.",
        }]

        with self.assertRaises(DuplicateMetadataError):
            finalize_metadata(
                "viral_gaming",
                "The hidden physics secret in Minecraft #Shorts",
                "A fresh description about another topic.",
                "a new topic",
                history,
            )

        with self.assertRaises(DuplicateMetadataError):
            finalize_metadata(
                "viral_gaming",
                "A different title about a strange game mechanic #Shorts",
                "A rare Minecraft physics glitch changes how builders understand redstone.",
                "a new topic",
                history,
            )

    def test_published_metrics_are_serialized_for_future_deduplication(self):
        entry = history_entry({
            "task_title": "Legacy task title",
            "research_notes": "topic notes",
            "metrics": {"title": "New title", "description": "New description"},
        })

        self.assertIn("TITLE: New title", entry)
        self.assertIn("DESCRIPTION: New description", entry)
        self.assertIn("TOPIC: topic notes", entry)

    def test_legacy_task_titles_are_checked_for_duplicates(self):
        history = [history_entry({
            "task_title": "نشر شورتس Refaiy gaming: The hidden map trick #Shorts",
            "research_notes": "older topic",
        })]

        with self.assertRaises(DuplicateMetadataError):
            finalize_metadata(
                "viral_gaming",
                "The hidden map trick #Shorts",
                "A fresh description with a new angle.",
                "a new topic",
                history,
            )


if __name__ == "__main__":
    unittest.main()
