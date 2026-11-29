import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from gratis_spiegel import DOWNLOADS, MARKT, PLUGIN, SAFE_ZONES, SKILL, uebernehme


class GratisSpiegelTest(unittest.TestCase):
    def setUp(self):
        ort = tempfile.TemporaryDirectory()
        self.addCleanup(ort.cleanup)
        self.root = Path(ort.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.profil = {"kennung": "creator-profil", "art": "ki", "frei": True, "fassung": "1.2",
                       "downloads": DOWNLOADS.copy()}
        self.zonen = {"kennung": "safe-zones", "art": "werkzeug", "frei": True, "downloads": {}}
        self.markt = {"name": "ugc-werkstatt", "plugins": [{"name": "ugc-werkstatt", "source": "./ugc-werkstatt", "version": "1.2"}]}
        self.dateien = {SAFE_ZONES: b"Werkzeug", SKILL + "/SKILL.md": b"Profilskill",
                        SKILL + "/vorlagen/profil.md": b"Beispielprofil",
                        PLUGIN: json.dumps({"name": "ugc-werkstatt", "version": "1.2"})}
        for anbieter in ("claude", "chatgpt"):
            self.dateien[DOWNLOADS[anbieter + "_datei"]] = json.dumps({
                "kennung": "creator-profil", "fassung": "1.2", "anbieter": anbieter,
                "dateien": {"vorlagen/profil.md": "Beispielprofil"}, "medien": {},
            }).encode()
        self.archiv = self.root / "werkstatt-frei.zip"
        self.summe = self.root / "werkstatt-frei.zip.sha256"

    def baue(self):
        with ZipFile(self.archiv, "w") as z:
            for name, inhalt in self.dateien.items():
                z.writestr(name, inhalt)
            z.writestr("fassungen.json", json.dumps([self.profil, self.zonen]))
            z.writestr(MARKT, json.dumps(self.markt))
        self.summe.write_text(hashlib.sha256(self.archiv.read_bytes()).hexdigest() + "  werkstatt-frei.zip\n")

    def uebernehmen(self):
        uebernehme(self.archiv, self.summe, self.repo)

    def test_ersetzen_und_wiederholen(self):
        alt = ["paket/creator-profil-1.1.zip", "gpt/creator-profil/anweisung.md", "skills/creator-profil.zip",
               SKILL + "/vorlagen/alt.md"]
        for name in alt:
            datei = self.repo / name
            datei.parent.mkdir(parents=True)
            datei.write_bytes(b"alte Lieferung")
        behalten = self.repo / "paket/eigene-notiz.txt"
        behalten.write_text("behalten")
        self.baue()
        self.uebernehmen()
        self.uebernehmen()
        self.assertTrue(all(not (self.repo / name).exists() for name in alt))
        for name in DOWNLOADS.values():
            self.assertEqual((self.repo / name).read_bytes(), self.dateien[name])
        self.assertEqual(behalten.read_text(), "behalten")

    def test_summenfehler_lasst_alten_stand_stehen(self):
        self.baue()
        self.uebernehmen()
        self.archiv.write_bytes(b"unvollstaendig")
        with self.assertRaisesRegex(ValueError, "Prüfsumme"):
            self.uebernehmen()
        for name in DOWNLOADS.values():
            self.assertEqual((self.repo / name).read_bytes(), self.dateien[name])

    def test_fremdes_produkt_und_falscher_download(self):
        self.profil["frei"] = False
        self.baue()
        with self.assertRaisesRegex(ValueError, "Freigabeliste"):
            self.uebernehmen()
        self.profil["frei"] = True
        self.profil["downloads"]["claude_datei"] = "chat/andere.txt"
        self.baue()
        with self.assertRaisesRegex(ValueError, "Downloadziele"):
            self.uebernehmen()

    def test_nur_produktpfade(self):
        for name in ("paket/buero-autopilot-1.0.zip", ".github/workflows/extra.yml",
                     "paket/creator-profil-1.2.zip", "chat/anderes.txt", "gpt/creator-profil/anweisung.md",
                     SKILL + "/.claude/settings.json"):
            with self.subTest(name=name):
                self.dateien[name] = b"x"
                self.baue()
                with self.assertRaisesRegex(ValueError, "Eintrag"):
                    self.uebernehmen()
                del self.dateien[name]
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_keine_weiteren_claude_quellen(self):
        self.markt["plugins"][0]["source"] = "https://example.invalid/plugin"
        self.baue()
        with self.assertRaisesRegex(ValueError, "Claude-Manifeste"):
            self.uebernehmen()

    def test_fehlender_download(self):
        del self.dateien[DOWNLOADS["chatgpt_datei"]]
        self.baue()
        with self.assertRaisesRegex(ValueError, "Pflichtdateien"):
            self.uebernehmen()

    def test_chatdateien_vertauscht(self):
        self.dateien[DOWNLOADS["claude_datei"]] = self.dateien[DOWNLOADS["chatgpt_datei"]]
        self.baue()
        with self.assertRaisesRegex(ValueError, "Anbieter"):
            self.uebernehmen()
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_profilskill_muss_die_aufgefuehrten_dateien_enthalten(self):
        del self.dateien[SKILL + "/vorlagen/profil.md"]
        self.baue()
        with self.assertRaisesRegex(ValueError, "Profilskills"):
            self.uebernehmen()

    def test_links_im_ziel(self):
        (self.repo / "chat").symlink_to(self.root, target_is_directory=True)
        self.baue()
        with self.assertRaisesRegex(ValueError, "symbolischer Link"):
            self.uebernehmen()
        self.assertFalse((self.root / "creator-profil-fuer-claude.txt").exists())


if __name__ == "__main__":
    unittest.main()
