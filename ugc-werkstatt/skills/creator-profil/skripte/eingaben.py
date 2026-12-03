# P13 · 02.12.2026: Die KI braucht bei falschen Eingaben den Dateinamen, den Grund und den nächsten Schritt.
# Der Wortlaut bleibt deutsch und nennt keine internen Python-Fehler, damit die KI die Meldung direkt weitergeben kann.
"""Liest Eingaben für die Werkstatt und nennt die Datei und den nächsten Schritt."""
import argparse
import json
from pathlib import Path
import sys


class Eingabefehler(ValueError):
    """Eine Meldung, die direkt an den Creator weitergegeben werden kann."""


def text_lesen(pfad, *, name=None, encoding="utf-8"):
    pfad = Path(pfad)
    quelle = name or pfad.name
    try:
        return pfad.read_text(encoding=encoding)
    except FileNotFoundError:
        raise Eingabefehler(f"{quelle} fehlt. Am angegebenen Ort liegt keine Datei. Prüfe den Dateinamen und starte erneut.") from None
    except IsADirectoryError:
        raise Eingabefehler(f"{quelle} ist ein Ordner. Hier wird eine Datei gebraucht. Wähle die Datei im Ordner.") from None
    except (OSError, UnicodeError):
        raise Eingabefehler(f"{quelle} ist nicht lesbar. Die Eingabe muss als Text vorliegen. Prüfe den Zugriff und speichere sie als UTF-8.") from None


def lesen(pfad=None, *, name=None, objekt=False, encoding="utf-8", **json_optionen):
    quelle = name or (Path(pfad).name if pfad is not None else "Die Eingabe")
    if pfad is not None:
        text = text_lesen(pfad, name=quelle, encoding=encoding)
    else:
        try:
            text = sys.stdin.read()
        except (OSError, UnicodeError):
            raise Eingabefehler(f"{quelle} ist nicht lesbar. Die Angaben müssen als Text vorliegen. Füge sie als UTF-8 ein.") from None
    return aus_text(text, quelle, objekt=objekt, **json_optionen)


def aus_text(text, quelle, *, objekt=False, **json_optionen):
    if not text.strip():
        raise Eingabefehler(f"{quelle} ist leer. Es fehlen die Angaben für diesen Schritt. Füge sie ein und starte erneut.")
    try:
        wert = json.loads(text, **json_optionen)
    except json.JSONDecodeError as fehler:
        raise Eingabefehler(f"{quelle} ist kein gültiges JSON (Zeile {fehler.lineno}). Die Angaben lassen sich so nicht lesen. Korrigiere die Datei an dieser Stelle und starte erneut.") from None
    if objekt and not isinstance(wert, dict):
        art = {list: "eine Liste", str: "einen Text", int: "eine Zahl", float: "eine Zahl",
               bool: "eine Ja-Nein-Angabe", type(None): "einen leeren Wert"}[type(wert)]
        raise Eingabefehler(f"{quelle} enthält {art}. Hier werden benannte Felder in geschweiften Klammern gebraucht. Nimm das mitgelieferte Beispiel als Vorlage.")
    return wert


class Aufruf(argparse.ArgumentParser):
    def error(self, message):
        pflicht = "the following arguments are required: "
        if message.startswith(pflicht):
            grund = "Es fehlt eine Angabe für " + message[len(pflicht):] + "."
        elif message.startswith("unrecognized arguments:"):
            grund = "Der Aufruf enthält einen unbekannten Schalter oder eine Angabe zu viel."
        elif message.startswith("argument ") and ": " in message:
            feld, _ = message[len("argument "):].split(": ", 1)
            grund = f"Die Angabe für {feld} fehlt oder passt nicht."
        else:
            grund = "Eine Angabe fehlt oder passt nicht."
        self.exit(2, f"{Path(self.prog).name}: {grund} Rufe --hilfe auf und passe den Aufruf an.\n")


if __name__ == "__main__":
    parser = Aufruf(add_help=False, description="Gemeinsamer Leser für die Werkstatt-Skripte.")
    parser.add_argument("--hilfe", action="help", help="Hilfe zeigen.")
    parser.parse_args()
    parser.exit(2, "Der Leser gehört zu den Werkstatt-Skripten. Starte das Skript für deinen Arbeitsschritt.\n")
