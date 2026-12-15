"""Transkribiert Sprachnachrichten 100 % lokal und baut eine durchsuchbare HTML-Datei.

Aufruf:  python transkribieren.py [ORDNER] [--sprache ar|de] [--nur-html]
Ohne ORDNER öffnet sich ein Auswahldialog.
"""
import os
import socket
import sys

# --- Datenschutz: alles offline -------------------------------------------
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"


def _netz_gesperrt(*args, **kwargs):
    raise RuntimeError("Netzwerkzugriff ist in diesem Tool gesperrt.")


# Jeder Verbindungsversuch aus diesem Prozess schlägt sofort fehl.
socket.socket.connect = socket.socket.connect_ex = _netz_gesperrt
socket.create_connection = socket.getaddrinfo = _netz_gesperrt
# ---------------------------------------------------------------------------

import argparse
import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent
MODELL = PROJEKT / "modell" / "large-v3-turbo"
KLEIN = PROJEKT / "modell" / "tiny"
AUSGABE = PROJEKT / "ausgabe"
TRANSKRIPTE = AUSGABE / "transkripte"
HTML_DATEI = AUSGABE / "sprachnachrichten.html"
ABSPIELKOPIEN = AUSGABE / "abspielkopien"
ENDUNGEN = {".opus", ".ogg", ".mp3", ".m4a", ".wav", ".aac", ".amr", ".3gp"}
NICHT_ABSPIELBAR = {".amr", ".3gp"}  # davon wird eine abspielbare Kopie angelegt
SPRACHEN = ("ar", "de")  # pro Abschnitt wird automatisch zwischen diesen Sprachen gewählt
SR = 16000  # Abtastrate, die Whisper erwartet

DATUM_RE = re.compile(r"(?<!\d)(20\d{2})[-_.]?(\d{2})[-_.]?(\d{2})(?!\d)")
WA_RE = re.compile(r"(PTT|AUD)-\d{8}-WA\d+|WhatsApp (Audio|Ptt)|\d{4}-\d{2}-\d{2}|\bat\b|[\d.]+", re.I)
ORDNER_PRAEFIX = re.compile(r"^WhatsApp[ -]Chat( mit| with| -)?\s*", re.I)


def datum(pfad):
    for m in DATUM_RE.finditer(pfad.stem):
        try:
            return datetime(*map(int, m.groups())).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return datetime.fromtimestamp(pfad.stat().st_mtime).strftime("%Y-%m-%d")


def person(pfad, wurzel):
    teile = pfad.relative_to(wurzel).parts
    if len(teile) > 1:  # erster Unterordner = Person
        return ORDNER_PRAEFIX.sub("", teile[0]).strip() or teile[0]
    rest = WA_RE.sub(" ", pfad.stem)
    rest = re.sub(r"[\s_\-()]+", " ", rest).strip()
    return rest if re.search(r"\w", rest) else "Unbekannt"


def eintrag_pfad(pfad):
    return TRANSKRIPTE / (hashlib.sha1(str(pfad).encode("utf-8")).hexdigest()[:16] + ".json")


def schon_fertig(pfad):
    ziel = eintrag_pfad(pfad)
    if not ziel.exists():
        return False
    alt = json.loads(ziel.read_text(encoding="utf-8"))
    st = pfad.stat()
    return alt.get("groesse") == st.st_size and alt.get("mtime") == int(st.st_mtime)


def audiodateien(wurzel):
    return sorted(p for p in Path(wurzel).rglob("*") if p.is_file() and p.suffix.lower() in ENDUNGEN)


def ordner_waehlen():
    try:
        import tkinter
        from tkinter import filedialog, messagebox
    except Exception:
        return input("Pfad zum Audio-Ordner: ").strip().strip('"')
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    while True:
        ordner = filedialog.askdirectory(parent=root, title=(
            "Ordner mit den Sprachnachrichten markieren und auf OK klicken "
            "(Dateien werden hier nicht angezeigt – das ist normal)"))
        if not ordner:  # Abbrechen
            break
        anzahl = len(audiodateien(ordner))
        if anzahl == 0:
            messagebox.showwarning("Keine Audiodateien", (
                f"In diesem Ordner (inkl. Unterordnern) wurden keine Audiodateien gefunden:\n{ordner}\n\n"
                "Unterstützt: .opus .ogg .mp3 .m4a .wav .aac .amr .3gp\nBitte einen anderen Ordner wählen."), parent=root)
        elif messagebox.askyesno("Audiodateien gefunden", (
                f"{anzahl} Audiodateien gefunden in:\n{ordner}\n\nJetzt transkribieren?"), parent=root):
            break
    root.destroy()
    return ordner


def stuecke(audio):
    """Zerlegt die Aufnahme an Sprechpausen in Stücke von ca. 1,5–20 Sekunden."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    roh = get_speech_timestamps(audio, VadOptions(
        min_silence_duration_ms=500, max_speech_duration_s=20, speech_pad_ms=200))
    teile = []
    for c in roh:
        s, e = c["start"], c["end"]
        zu_kurz = e - s < 1.5 * SR or (teile and teile[-1][1] - teile[-1][0] < 1.5 * SR)
        if teile and zu_kurz and e - teile[-1][0] <= 20 * SR:
            teile[-1][1] = e  # sehr kurze Stücke an das vorherige anhängen
        else:
            teile.append([s, e])
    return teile


def eine_datei(modell, erkenner, pfad, sprache, kopf):
    """Bestimmt die Sprache für jedes Stück einzeln (Arabisch oder Deutsch) und transkribiert es."""
    from faster_whisper.audio import decode_audio
    audio = decode_audio(str(pfad), sampling_rate=SR)
    dauer = len(audio) / SR
    # 1) Sprache pro Stück bestimmen, 2) aufeinanderfolgende Stücke gleicher Sprache zusammenfassen
    gruppen = []
    for s, e in stuecke(audio):
        print(f"\r{kopf}  Sprache erkennen {e / len(audio):.0%}   ", end="", flush=True)
        lang = sprache
        if not lang:
            _, _, wahrsch = erkenner.detect_language(audio[s:e])
            p = dict(wahrsch)
            lang = max(SPRACHEN, key=lambda l: p.get(l, 0))
        if gruppen and gruppen[-1][2] == lang and e - gruppen[-1][0] <= 28 * SR:
            gruppen[-1][1] = e
        else:
            gruppen.append([s, e, lang])

    # 3) jede Gruppe in ihrer Sprache transkribieren (so wird nichts übersetzt)
    liste = []
    for s, e, lang in gruppen:
        segmente, _ = modell.transcribe(audio[s:e], language=lang, beam_size=5,
                                        vad_filter=False, condition_on_previous_text=False)
        for seg in segmente:  # Text wird NICHT ausgegeben, nur der Fortschritt
            if seg.text.strip():
                liste.append({"start": round(s / SR + seg.start, 1), "ende": round(s / SR + seg.end, 1),
                              "text": seg.text.strip()})
        print(f"\r{kopf}  Text erkennen {e / len(audio):.0%}      ", end="", flush=True)
    return liste, dauer, {g[2] for g in gruppen}


def abspielkopie(pfad, ziel):
    """Browser können z. B. .amr nicht abspielen -> lokale Opus-Kopie für die HTML-Seite anlegen."""
    import av
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(pfad)) as ein, av.open(str(ziel), "w", format="ogg") as aus:
        strom = aus.add_stream("libopus", rate=48000, layout="mono")
        strom.bit_rate = 32000
        resampler = av.AudioResampler(format="s16", layout="mono", rate=48000, frame_size=960)
        for frame in ein.decode(audio=0):
            for f in resampler.resample(frame):
                aus.mux(strom.encode(f))
        for f in resampler.resample(None):
            aus.mux(strom.encode(f))
        aus.mux(strom.encode(None))


def laenge(pfad):
    """Länge einer Aufnahme in Sekunden (nur aus den Dateiinfos, für die Zeitschätzung)."""
    try:
        import av
        with av.open(str(pfad)) as c:
            return (c.duration or 0) / 1e6
    except Exception:
        return 0


def zeit_text(sek):
    std, minuten = divmod(int(sek) // 60, 60)
    return f"{std} Std {minuten} Min" if std else f"{max(minuten, 1)} Min"


def transkribieren(wurzel, sprache):
    dateien = audiodateien(wurzel)
    offen = [p for p in dateien if not schon_fertig(p)]
    print(f"{len(dateien)} Audiodateien gefunden, {len(dateien) - len(offen)} schon erledigt, {len(offen)} offen.")
    if not offen:
        return

    print("Lade Modell (lokal) ...")
    from faster_whisper import WhisperModel
    modell = WhisperModel(str(MODELL), device="cpu", compute_type="int8",
                          cpu_threads=os.cpu_count() or 4, local_files_only=True)
    # kleines Modell nur für die schnelle Entscheidung "Arabisch oder Deutsch?" pro Abschnitt
    erkenner = modell
    if (KLEIN / "FERTIG").exists() and (KLEIN / "model.bin").exists():
        erkenner = WhisperModel(str(KLEIN), device="cpu", compute_type="int8",
                                cpu_threads=os.cpu_count() or 4, local_files_only=True)
    TRANSKRIPTE.mkdir(parents=True, exist_ok=True)
    laengen = {p: laenge(p) for p in offen}
    rest, geschafft, start = sum(laengen.values()), 0, time.time()
    print(f"Gesamtlänge der offenen Aufnahmen: {zeit_text(rest)}")

    for nr, pfad in enumerate(offen, 1):
        kopf = f"[{nr}/{len(offen)}] {pfad.name}"
        print(kopf, end="", flush=True)
        t0 = time.time()
        rest -= laengen[pfad]
        geschafft += laengen[pfad]
        try:
            liste, dauer, sprachen = eine_datei(modell, erkenner, pfad, sprache, kopf)
            if pfad.suffix.lower() in NICHT_ABSPIELBAR:
                abspielkopie(pfad, ABSPIELKOPIEN / (eintrag_pfad(pfad).stem + ".ogg"))
        except Exception as fehler:
            print(f"\r{kopf}  FEHLER: {type(fehler).__name__}: {str(fehler)[:150]} – Datei wird übersprungen")
            continue

        st = pfad.stat()
        eintrag = {
            "datei": str(pfad), "name": pfad.name, "person": person(pfad, wurzel),
            "datum": datum(pfad), "dauer": round(dauer, 1), "sprache": "+".join(sorted(sprachen)),
            "groesse": st.st_size, "mtime": int(st.st_mtime), "segmente": liste,
        }
        ziel = eintrag_pfad(pfad)
        tmp = ziel.with_suffix(".tmp")
        tmp.write_text(json.dumps(eintrag, ensure_ascii=False), encoding="utf-8")
        tmp.replace(ziel)  # erst komplett schreiben, dann umbenennen -> Abbruch-sicher
        html_bauen(leise=True)  # Seite nach jeder Datei aktualisieren -> jederzeit ansehbar
        restzeit = (time.time() - start) / max(geschafft, 1) * rest
        print(f"\r{kopf}  fertig ({dauer:.0f} s Audio in {time.time() - t0:.0f} s) – noch ca. {zeit_text(restzeit)}")


def html_bauen(leise=False):
    eintraege = []
    for f in TRANSKRIPTE.glob("*.json"):
        e = json.loads(f.read_text(encoding="utf-8"))
        kopie = ABSPIELKOPIEN / (f.stem + ".ogg")
        e["src"] = f"{ABSPIELKOPIEN.name}/{kopie.name}" if kopie.exists() else Path(e["datei"]).as_uri()
        e["id"] = f.stem
        for k in ("datei", "groesse", "mtime"):
            e.pop(k, None)
        eintraege.append(e)
    eintraege.sort(key=lambda e: (e["datum"], e["name"]), reverse=True)
    daten = json.dumps(eintraege, ensure_ascii=False).replace("</", "<\\/")
    vorlage = (PROJEKT / "vorlage.html").read_text(encoding="utf-8")
    AUSGABE.mkdir(parents=True, exist_ok=True)
    HTML_DATEI.write_text(vorlage.replace("/*DATEN*/[]", daten), encoding="utf-8")
    if not leise:
        print(f"HTML-Datei erstellt: {HTML_DATEI}  ({len(eintraege)} Aufnahmen)")


def main():
    for strom in (sys.stdout, sys.stderr):
        strom.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Sprachnachrichten lokal transkribieren")
    ap.add_argument("ordner", nargs="?", help="Ordner mit Audiodateien (inkl. Unterordner)")
    ap.add_argument("--sprache", choices=["ar", "de"], help="Sprache festlegen (sonst automatisch)")
    ap.add_argument("--nur-html", action="store_true", help="nur die HTML-Datei neu bauen")
    ap.add_argument("--nicht-oeffnen", action="store_true", help="HTML am Ende nicht öffnen")
    args = ap.parse_args()

    if not args.nur_html:
        if not ((MODELL / "FERTIG").exists() and (MODELL / "model.bin").exists()):
            sys.exit("Modell fehlt. Bitte zuerst Einrichten.bat ausführen.")
        ordner = args.ordner or ordner_waehlen()
        if not ordner or not Path(ordner).is_dir():
            sys.exit("Kein gültiger Ordner gewählt.")
        try:
            transkribieren(Path(ordner).resolve(), args.sprache)
        except KeyboardInterrupt:
            print("\nAbgebrochen. Bisherige Ergebnisse sind gespeichert – beim nächsten Start geht es weiter.")

    html_bauen()
    if not args.nicht_oeffnen and HTML_DATEI.exists() and hasattr(os, "startfile"):
        os.startfile(HTML_DATEI)  # öffnet die lokale Datei im Standard-Browser


if __name__ == "__main__":
    main()
