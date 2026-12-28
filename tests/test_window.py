"""AniMatch's window in MediaFlo's plugin host: settings save as they change, an old MediaFlo gets an empty state, and
the header shows the BETA pill the plugin's stage asks for.

Needs MediaFlo 1.14.5 or later, found beside this checkout or at $MEDIAFLO; skipped otherwise."""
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
    from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QSettings, QtMsgType, qInstallMessageHandler
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from mediaflo.plugins import load_plugin
    from mediaflo.transcode import TranscoderDialog
except ImportError as error:
    raise unittest.SkipTest(f"MediaFlo is not available: {error}")

APP = QApplication.instance() or QApplication([])


class WindowTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)
        state_root = patch("mediaflo.appsettings.state_root", return_value=self.state)
        state_root.start()
        self.addCleanup(state_root.stop)
        self.warnings = []
        previous = qInstallMessageHandler(lambda kind, _context, text: self.warnings.append(text)
                                          if kind != QtMsgType.QtDebugMsg and "AniMatch.qml" in text else None)
        self.addCleanup(qInstallMessageHandler, previous)
        self.settings = QSettings(str(self.state / "settings.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("plugins/enabled", True)
        self.settings.setValue("plugins/folder", str(HERE))
        self.dialog = TranscoderDialog(load_plugin(HERE), self.settings)
        self.addCleanup(self.dialog.deleteLater)
        self.dialog.resize(1040, 720)
        self.dialog.show()
        QTest.qWait(100)
        self.root = self.dialog.view.rootObject()

    def item(self, name):
        found = self.root.findChild(QObject, name)
        self.assertIsNotNone(found, name)
        return found

    def test_the_language_and_season_mapping_save_as_soon_as_they_change(self):
        language = self.item("titleLanguage")
        language.setProperty("currentIndex", 1)
        QMetaObject.invokeMethod(language, "activated", Q_ARG(int, 1))
        self.assertEqual(self.dialog.state["pluginSettings"]["titleLanguage"], "romaji")
        mapping = self.item("mapSeasons")
        mapping.setProperty("checked", False)
        QMetaObject.invokeMethod(mapping, "toggled")
        self.assertEqual(self.dialog.state["pluginSettings"],
                         {"titleLanguage": "romaji", "mapSeasons": False, "client": "", "clientVersion": ""})
        self.assertEqual(self.warnings, [])

    def test_the_client_saves_when_editing_finishes_and_an_invalid_one_is_not_saved(self):
        client = self.item("clientName")
        client.setProperty("text", "MyClient")
        QMetaObject.invokeMethod(client, "editingFinished")
        self.assertEqual(self.dialog.state["pluginSettings"]["client"], "myclient")
        version = self.item("clientVersion")
        version.setProperty("text", "2")
        QMetaObject.invokeMethod(version, "editingFinished")
        self.assertEqual(self.dialog.state["pluginSettings"]["clientVersion"], "2")
        client.setProperty("text", "bad name!")
        QMetaObject.invokeMethod(client, "editingFinished")
        self.assertEqual(self.dialog.state["pluginSettings"]["client"], "myclient")
        # The registered client is stored as empty.
        client.setProperty("text", "animematch")
        version.setProperty("text", "1")
        QMetaObject.invokeMethod(client, "editingFinished")
        self.assertEqual((self.dialog.state["pluginSettings"]["client"], self.dialog.state["pluginSettings"]["clientVersion"]), ("", ""))

    def test_there_is_no_save_button(self):
        self.assertIsNone(self.root.findChild(QObject, "saveButton"))
        self.assertIsNone(self.root.property("dirty"))

    def test_an_old_mediaflo_shows_an_empty_state_instead_of_the_cards(self):
        self.assertTrue(self.item("cacheCard").property("visible"))
        self.assertFalse(self.item("animeMatchUnsupported").property("visible"))
        self.dialog.set_state(canSupplyMetadata=False)
        QTest.qWait(50)
        self.assertTrue(self.item("animeMatchUnsupported").property("visible"))
        self.assertEqual(self.item("animeMatchUnsupported").property("title"), "Update MediaFlo to use AniMatch")
        self.assertFalse(self.item("animeMatchFooter").property("visible"))
        self.assertEqual(self.warnings, [])

    def test_the_header_marks_the_plugin_as_beta(self):
        self.assertEqual(json.loads((HERE / "plugin.json").read_text(encoding="utf-8"))["stage"], "beta")
        self.assertTrue(self.item("animeMatchBeta").property("visible"))
        self.assertEqual(self.warnings, [])

    def test_the_footer_and_cache_tiles_show_anidbs_state(self):
        self.assertEqual(self.item("anidbStatus").property("label"), "AniDB ready")
        self.assertEqual(self.item("animeMatchStatus").property("text"), "Searched alongside  ·  No anime cached yet.")
        facts = {tile.objectName(): tile for tile in self.item("cacheFacts").childItems() if tile.objectName().startswith("fact_")}
        self.assertEqual(facts["fact_anime"].property("value"), "0")
        self.assertEqual(facts["fact_anidb"].property("badge"), "Ready")
        self.assertLessEqual(self.item("animeMatchCards").property("width"), 820)


if __name__ == "__main__":
    unittest.main()
