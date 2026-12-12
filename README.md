# PartialsLab

[![DOI](https://zenodo.org/badge/github/1493867576.svg)](https://doi.org/10.5281/zenodo.25130992)

> **AI-Assisted Software / Program stworzony przy udziale SI:** This application was developed with the assistance of Artificial Intelligence (AI).

**PartialsLab** is a desktop tool for **spectral analysis, editing, and resynthesis of sound** inspired by SPEAR and sinusoidal partial modeling. It loads audio files, tracks and edits sinusoidal partials, resynthesizes audio, and exports results to audio and structured data formats.

<img width="1920" height="1168" alt="PartialsLab-screenshot" src="https://github.com/user-attachments/assets/18704477-a0d2-4745-b205-23ca80a9865d" />

---

## Key Features

- **Spectral Analysis & Resynthesis:** Analyze sound into sinusoidal partials (McAulay–Quatieri tracking), edit partials interactively (selection, pitch/frequency shifts, time stretch/reverse, gain/mute, spectral inversion, undo/redo), and resynthesize audio in real time or to file.
- **Audio Input & Output:** Load audio files (such as `.wav` and sample signals) and export resynthesized audio to `.wav` files.
- **Data & OpenMusic Export:** Export partial models to **SDIF** (`.sdif`, 1TRC), **JSON** (`.json`, OpenMusic-friendly), and **TXT** (`.txt`, OpenMusic text format), as well as `.spearproj` project files.
- **Interface Languages:** Defaults to **English (`EN`)** with an in-app switcher to **Polish (`PL`)**.
- **Cross-Platform Packaging:** Built with Python and `PySide6`, packaged via GitHub Actions into **AppImage** (Linux), **MSI** (Windows), and **DMG** (macOS).

---

## Opis po polsku

**PartialsLab** to program do **spektralnej analizy, edycji i resyntezy dźwięku** oparty na modelu składowych sinusoidalnych (inspirowany podejściem SPEAR). **Program został stworzony przy udziale sztucznej inteligencji (SI).**

- **Analiza, edycja i resynteza:** Śledzenie składowych sinusoidalnych, edycja w czasie i częstotliwości, transpozycja, zmiana głośności/wyciszanie, inwersja widma, cofanie/ponawianie zmian oraz resynteza dźwięku.
- **Wczytywanie i eksport:** Wczytywanie plików audio oraz eksport do plików audio (`.wav`), **SDIF** (`.sdif`), **JSON** (`.json`) i **TXT** (`.txt`), a także zapis/odczyt projektów `.spearproj`.
- **Język interfejsu:** Domyślnie angielski (`EN`) z możliwością przełączenia na polski (`PL`).

---

## Running the Application / Uruchamianie aplikacji

- **Linux (`AppImage`):** Download `PartialsLab-x86_64.AppImage`, make it executable (`chmod +x PartialsLab-x86_64.AppImage`), and run `./PartialsLab-x86_64.AppImage` (or double-click it in your file manager).
- **Windows (`MSI`):** Download `PartialsLab-Setup.msi`, run the installer, and launch **PartialsLab** from the Start Menu.
- **macOS (`DMG`):** Open `PartialsLab.dmg`, drag **PartialsLab.app** into **Applications**, and open it from Applications or Spotlight (if blocked on first launch, allow it in *System Settings -> Privacy & Security*).

---

## Basic Keyboard Shortcuts / Podstawowe skróty klawiszowe

| Shortcut | Action (EN) | Akcja (PL) |
| :--- | :--- | :--- |
| `Ctrl+O` | Load audio file | Wczytaj plik audio |
| `Ctrl+S` | Export resynthesized WAV | Eksportuj zsyntetyzowany WAV |
| `Space` | Play / Pause audio | Odtwórz / Wstrzymaj dźwięk |
| `Esc` | Stop playback / Deselect | Zatrzymaj odtwarzanie / Odznacz |
| `Home` / `Enter` | Rewind to start (0.00 s) | Przewiń do początku (0.00 s) |
| `Ctrl+Z` | Undo | Cofnij |
| `Ctrl+Y` | Redo | Ponów |
| `V` | Pan / Navigate mode | Tryb przesuwania / nawigacji |
| `S` | Select mode | Tryb zaznaczania |
| `Ctrl+A` | Select all partials | Zaznacz wszystkie składowe |
| `Ctrl+D` | Deselect all partials | Odznacz wszystkie składowe |
| `Ctrl+I` | Invert selection | Odwróć zaznaczenie |
| `Del` / `Backspace` | Delete selected partials | Usuń zaznaczone składowe |
| `Up` / `Down` | Shift pitch by +1 / -1 semitone | Transpozycja o +1 / -1 półton |
| `Left` / `Right` | Shift time by -50 ms / +50 ms | Przesuń w czasie o -50 ms / +50 ms |
