"""Einmaliger Download der Whisper-Modelle (der EINZIGE Internetzugriff des Tools)."""
import os
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from pathlib import Path
from huggingface_hub import snapshot_download

ORDNER = Path(__file__).resolve().parent / "modell"
MODELLE = {
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",  # schreibt den Text (ca. 1,6 GB)
    "tiny": "Systran/faster-whisper-tiny",  # erkennt nur die Sprache, sehr schnell (ca. 75 MB)
}

for name, quelle in MODELLE.items():
    ziel = ORDNER / name
    if (ziel / "FERTIG").exists() and (ziel / "model.bin").exists():
        print(f"Modell {name} ist schon vorhanden.")
        continue
    print(f"Lade Modell {name} herunter ...")
    snapshot_download(quelle, local_dir=ziel, max_workers=1)
    (ziel / "FERTIG").write_text("ok")  # Markierung: Download vollständig
    print("Gespeichert in:", ziel)
