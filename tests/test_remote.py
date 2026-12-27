"""AniMatch through MediaFlo's Remote control: MediaFlo on another computer sees its sources, changes its matching
settings and clears its cache, and AniMatch answers each request at once.

Needs MediaFlo 1.17.0 or later, found beside this checkout or at $MEDIAFLO; skipped otherwise."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get("MEDIAFLO", str(HERE.parent / "MediaFlo")))

try:
    from PySide6.QtCore import QSettings, QtMsgType, qInstallMessageHandler
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from mediaflo.plugins import load_plugin
    from mediaflo.transcode import TranscoderDialog
except ImportError as error:
    raise unittest.SkipTest(f"MediaFlo is not available: {error}")

APP = QApplication.instance() or QApplication([])


class RemoteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)
        state_root = patch("mediaflo.appsettings.state_root", return_value=self.state)
        state_root.start()
        self.addCleanup(state_root.stop)
        self.warnings = []
        # Only AniMatch's own: a dialog from an earlier test can still be torn down in MediaFlo's controls.
        previous = qInstallMessageHandler(lambda kind, _context, text: self.warnings.append(text)
                                          if kind != QtMsgType.QtDebugMsg and "AniMatch.qml" in text else None)
        self.addCleanup(qInstallMessageHandler, previous)
        self.settings = QSettings(str(self.state / "settings.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("plugins/enabled", True)
        self.settings.setValue("plugins/folder", str(HERE))
        self.dialog = TranscoderDialog(load_plugin(HERE), self.settings)
        self.addCleanup(self.dialog.deleteLater)
        if "remoteControl" not in self.dialog.state:
            self.skipTest("this MediaFlo has no Remote control")
        QTest.qWait(50)

    def cache(self, count):
        anime = self.state / "plugin-data" / "animematch" / "anidb" / "anime"
        anime.mkdir(parents=True, exist_ok=True)
        for number in range(count):
            (anime / f"{number}.xml").write_text("<anime/>", encoding="utf-8")

    def test_shares_sources_settings_and_clear_cache(self):
        panel = self.dialog.remote_panel
        self.assertIsNotNone(panel)
        self.assertEqual([(item["id"], item["title"], item["detail"]) for item in panel["items"]],
                         [("anidb", "AniDB", "No anime cached yet.")])
        self.assertEqual([(setting["key"], setting["type"], setting["value"]) for setting in panel["settings"]],
                         [("preferred.anidb", "switch", False), ("titleLanguage", "choice", "english"),
                          ("mapSeasons", "switch", True)])
        self.assertEqual([option["value"] for option in panel["settings"][1]["options"]], ["english", "romaji", "japanese"])
        self.assertEqual([(action["key"], action["enabled"]) for action in panel["actions"]], [("clearCache", False)])
        self.assertNotIn("client", json.dumps(panel).lower().replace("clear", ""))
        self.assertEqual(self.warnings, [])

    def test_settings_change_and_save_at_once(self):
        self.assertEqual(self.dialog.remote_request({"setting": "titleLanguage", "value": "romaji"}), (True, "Changed Title language."))
        self.assertEqual(self.dialog.state["pluginSettings"]["titleLanguage"], "romaji")
        self.assertEqual(self.dialog.remote_request({"setting": "mapSeasons", "value": False})[0], True)
        self.assertEqual(self.dialog.state["pluginSettings"],
                         {"titleLanguage": "romaji", "mapSeasons": False, "client": "", "clientVersion": ""})
        self.assertEqual([setting["value"] for setting in self.dialog.remote_panel["settings"][1:]], ["romaji", False])
        self.assertFalse(self.dialog.remote_request({"setting": "titleLanguage", "value": "klingon"})[0])

        ok, _message = self.dialog.remote_request({"setting": "preferred.anidb", "value": True})
        self.assertTrue(ok)
        self.assertEqual(self.dialog.state["preferredSourceKey"], "anidb")
        panel = self.dialog.remote_panel
        self.assertEqual(panel["summary"], "AniDB is MediaFlo's preferred source")
        self.assertEqual((panel["items"][0]["status"], panel["items"][0]["level"]), ("Preferred source", "good"))
        self.assertTrue(self.dialog.remote_request({"setting": "preferred.anidb", "value": False})[0])
        self.assertEqual(self.dialog.state["preferredSourceKey"], "")
        self.assertEqual(self.warnings, [])

    def test_clear_cache(self):
        self.cache(2)
        root = self.dialog.view.rootObject()
        root.refreshAniDB()
        panel = self.dialog.remote_panel
        self.assertEqual(panel["items"][0]["detail"], "2 anime, 1 KiB")
        self.assertTrue(panel["actions"][0]["enabled"])
        ok, message = self.dialog.remote_request({"action": "clearCache"})
        self.assertTrue(ok)
        self.assertTrue(message.startswith("Cleared 1 KiB of cached anime."), message)
        self.assertEqual(list((self.state / "plugin-data" / "animematch" / "anidb" / "anime").glob("*.xml")), [])
        self.assertFalse(self.dialog.remote_panel["actions"][0]["enabled"])
        self.assertEqual(self.dialog.remote_request({"action": "clearCache"})[0], False)
        self.assertEqual(self.warnings, [])


if __name__ == "__main__":
    unittest.main()
