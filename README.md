# PartialsLab

> **AI-Assisted Software / Program stworzony przy udziale SI:** This application was developed with the assistance of Artificial Intelligence (AI).

**PartialsLab** is a desktop tool for **spectral analysis, editing, and resynthesis of sound** inspired by SPEAR and sinusoidal partial modeling. It loads audio files, tracks and edits sinusoidal partials, resynthesizes audio, and exports results to audio and structured data formats.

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
