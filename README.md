# ✻ Gemini Overlay

Ein schwebendes Chat-Overlay im Claude-Look, das mit der **Google Gemini API** läuft.
Mehrere API-Keys werden unterstützt: Ist ein Key aufgebraucht (Quota/Rate-Limit), wechselt das Programm **automatisch zum nächsten**.

## Features

- Rahmenloses, immer-im-Vordergrund-Fenster, leicht transparent
- Globaler Hotkey (Standard: `Strg+Alt+Leertaste`) zum Ein-/Ausblenden
- Streaming-Antworten mit einfachem Markdown (Codeblöcke, **fett**, `Code`)
- Automatische Key-Rotation bei 429 / Quota / ungültigem Key, plus manueller Wechsel (⟳)
- Erschöpfte Keys werden nach einstellbarer Zeit wieder versucht
- Modell, System-Prompt und Hotkey in den Einstellungen (⚙) änderbar

## Download (fertige EXE)

Unter **Releases** die neueste `GeminiOverlay.exe` herunterladen und starten.
Beim ersten Start öffnen sich die Einstellungen – dort die Gemini-API-Keys eintragen
(einer pro Zeile). Keys gibt es kostenlos in [Google AI Studio](https://aistudio.google.com/apikey).

> Die `config.json` (mit deinen Keys) wird **neben der EXE** gespeichert. Nicht weitergeben!

## Selbst bauen

### Lokal (Windows)

```
build.bat
```
Ergebnis: `dist\GeminiOverlay.exe`

### Über GitHub Actions

1. Repo auf GitHub hochladen
2. Entweder im Tab **Actions → Build EXE → Run workflow** starten und die EXE als Artifact laden,
3. oder einen Release-Tag pushen – dann wird die EXE automatisch an ein Release angehängt:
   ```
   git tag v1.0.0
   git push --tags
   ```

## Aus dem Quellcode starten

```
pip install -r requirements.txt
python gemini_overlay.py
```

## Hinweise

- Der globale Hotkey nutzt die Bibliothek `keyboard` (Windows).
- Windows SmartScreen oder Virenscanner warnen bei unsignierten PyInstaller-EXEs manchmal. Das ist ein bekanntes False-Positive-Verhalten.
- `config.json` steht in der `.gitignore`. Als Vorlage dient `config.example.json`.
