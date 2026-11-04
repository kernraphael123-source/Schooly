# ✻ Schooly

Schooly ist ein schwebendes **Dark-Mode-Chat-Overlay** im Claude-Look, das mit der **Google Gemini API** läuft.
Mehrere API-Keys werden unterstützt: Ist ein Key aufgebraucht (Quota/Rate-Limit), wechselt Schooly **automatisch zum nächsten**.

## Features

- Design "OLED Schwarz" im Claude-Code-Stil: echtes Schwarz, Monospace, `>`-Prompt, ●-Antworten, ⎿-Statuszeile, ✻-Spinner
- Rundes Overlay (abgerundete Fensterecken unter Windows)
- Rahmenloses, immer-im-Vordergrund-Fenster, leicht transparent
- Globaler Hotkey (Standard: `Strg+Alt+Leertaste`) zum Ein-/Ausblenden
- Streaming-Antworten mit einfachem Markdown (Codeblöcke, **fett**, `Code`)
- Automatische Key-Rotation bei 429 / Quota / ungültigem Key, plus manueller Wechsel (⟳)
- Erschöpfte Keys werden nach einstellbarer Zeit wieder versucht
- Modell, System-Prompt und Hotkey in den Einstellungen (⚙) änderbar

## Download

Die neueste `Schooly.exe` gibt es unter **Releases → "Schooly – neuester Build"**.
Sie wird bei jedem Push automatisch gebaut. Beim ersten Start öffnen sich die Einstellungen,
dort die Gemini-API-Keys eintragen (einer pro Zeile). Keys gibt es kostenlos in
[Google AI Studio](https://aistudio.google.com/apikey).

> Die `config.json` (mit deinen Keys) liegt **neben der EXE**. Nicht weitergeben!

## Automatischer Build (GitHub Actions)

| Auslöser | Ergebnis |
|---|---|
| Push auf `main`/`master` | EXE wird gebaut, als Artifact gespeichert und im Release **latest** aktualisiert |
| Tag `v*` (z. B. `v1.0.0`) | EXE wird gebaut und an ein eigenes Release gehängt |
| Pull Request / manuell | EXE wird gebaut und als Artifact bereitgestellt |

Versions-Release erstellen:
```
git tag v1.0.0
git push --tags
```

## Lokal bauen (Windows)

```
build.bat
```
Ergebnis: `dist\Schooly.exe`

## Aus dem Quellcode starten

```
pip install -r requirements.txt
python schooly.py
```

## Hinweise

- Standardmodell ist `gemini-3.8-flash`. Wird ein Modell von Google abgeschaltet (Fehler 404), in ⚙ auf **Modelle laden** klicken und ein aktuelles auswählen.
- Bei Überlastung (Fehler 503) versucht Schooly es automatisch erneut und weicht danach auf das **Ausweich-Modell** aus (einstellbar in ⚙, Standard `gemini-3.7-flash`).
- Der globale Hotkey nutzt die Bibliothek `keyboard` (Windows).
- Unsignierte PyInstaller-EXEs lösen bei Windows SmartScreen oder Virenscannern manchmal Fehlalarme aus.
- `config.json` steht in der `.gitignore`. Als Vorlage dient `config.example.json`.
