from typing import Dict

CURRENT_LANG: str = "pl"

PL_TO_EN: Dict[str, str] = {
    "PartialsLab - Analiza Sinusoidalna, Edycja i Resynteza": "PartialsLab - Sinusoidal Analysis, Editing & Resynthesis",
    "Rozciąganie czasu (Time Stretch)": "Time Stretch",
    "Inwersja widma (Odbicie lustrzane alikwotów)": "Spectral Inversion (Harmonic Mirroring)",
    "A4 (440 Hz)": "A4 (440 Hz)",
    "C4 (261.6 Hz)": "C4 (261.6 Hz)",
    "Logarytmiczny / Muzyczny (w oktawach):  f_new = f_axis² / f_old": "Logarithmic / Musical (in octaves):  f_new = f_axis² / f_old",
    "Zachowuje relacje interwałowe (np. kwinta w górę staje się kwintą w dół)": "Preserves interval relations (e.g., fifth up becomes fifth down)",
    "Liniowy (w Hz):  f_new = 2 * f_axis - f_old": "Linear (in Hz):  f_new = 2 * f_axis - f_old",
    "Odbicie liniowe w hercach": "Linear reflection in Hertz",
    "Odwrócenie w czasie": "Time reversal",
    "📂 Wczytaj WAV": "📂 Load WAV",
    "Wczytaj plik audio z dysku (Ctrl+O)": "Load audio file from disk (Ctrl+O)",
    "🎵 Próbka": "🎵 Sample",
    "Wygeneruj i wczytaj testowy plik ze świergotami i harmonicznymi": "Generate and load a test file with chirps and harmonics",
    "⚡ Analizuj (MQ)": "⚡ Analyze (MQ)",
    "Uruchom analizę śledzenia składowych metodą McAulay-Quatieri": "Run McAulay-Quatieri partial tracking analysis",
    "📂 Wczytaj projekt": "📂 Load Project",
    "Wczytaj zapisany projekt (.spearproj) bez ponownej analizy WAV": "Load a saved project (.spearproj) without re-analyzing WAV",
    "💾 Zapisz projekt": "💾 Save Project",
    "Zapisz bieżący model składowych i zaznaczenie do pliku .spearproj": "Save current partial model and selection to .spearproj",
    "📤 Eksportuj SDIF": "📤 Export SDIF",
    "Eksportuj składowe (zaznaczone lub wszystkie) do formatu SDIF 1TRC dla OpenMusic": "Export partials (selected or all) to SDIF 1TRC format for OpenMusic",
    "📤 Eksportuj OM JSON": "📤 Export OM JSON",
    "Eksportuj składowe do pliku JSON łatwego do wczytania w OpenMusic": "Export partials to a JSON file ready for OpenMusic",
    "📤 Eksportuj TXT": "📤 Export TXT",
    "Eksportuj składowe do pliku tekstowego (.txt) do wczytania w OpenMusic (TEXTFILE)": "Export partials to a text file (.txt) for OpenMusic (TEXTFILE)",
    "▶ Oryginał": "▶ Original",
    "Odtwórz / Wstrzymaj oryginalne nagranie audio [Spacja]": "Play / Pause original audio recording [Space]",
    "🔊 Resynteza": "🔊 Resynthesis",
    "Odtwórz / Wstrzymaj dźwięk zsyntetyzowany ze składowych sinusoidalnych": "Play / Pause sound resynthesized from sinusoidal partials",
    "⏹ Zatrzymaj": "⏹ Stop",
    "Zatrzymaj odtwarzanie [Esc]": "Stop playback [Esc]",
    "⏮ Do początku": "⏮ To Start",
    "Przewiń pozycję odtwarzania i kursor do początku (0.00 s) [Home / Enter]": "Rewind playback position and cursor to start (0.00 s) [Home / Enter]",
    "💾 Eksportuj WAV...": "💾 Export WAV...",
    "Eksportuj zsyntetyzowany dźwięk do pliku WAV (Ctrl+S)": "Export resynthesized audio to WAV file (Ctrl+S)",
    "↩ Cofnij": "↩ Undo",
    "Cofnij ostatnią zmianę (Ctrl+Z)": "Undo last change (Ctrl+Z)",
    "↪ Ponów": "↪ Redo",
    "Przywróć cofniętą zmianę (Ctrl+Y)": "Redo undone change (Ctrl+Y)",
    "🖐 Nawigacja": "🖐 Navigate",
    "Tryb przesuwania widma lewym przyciskiem myszy [V]": "Pan spectrogram mode with left mouse button [V]",
    "⬚ Zaznaczanie": "⬚ Select",
    "Tryb zaznaczania prostokątem / kliknięciem [S]": "Rectangle / click selection mode [S]",
    "🗑 Usuń": "🗑 Delete",
    "Usuń zaznaczone składowe z modelu [Del / Backspace]": "Delete selected partials from model [Del / Backspace]",
    "⏱ Najkrótsze (czas)": "⏱ Shortest (Duration)",
    "🔇 Najcichsze (dB)": "🔇 Quietest (dB)",
    "Zaznacz składowe krótsze lub równe podanemu czasowi": "Select partials shorter than or equal to the given duration",
    "Zaznacz składowe cichsze lub równe podanemu progowi w dB": "Select partials quieter than or equal to the given dB threshold",
    "Zaznacz najkrótsze składowe": "Select Shortest Partials",
    "Maksymalny czas trwania (s):": "Maximum duration (s):",
    "Zaznacz najcichsze składowe": "Select Quietest Partials",
    "Próg głośności (dB):": "Level threshold (dB):",
    "Tryb oceny amplitudy:": "Amplitude metric:",
    "Maksymalna (peak)": "Peak (max)",
    "Średnia RMS": "Mean RMS",
    "⇄ Odwróć wybór": "⇄ Invert Selection",
    "Odwróć zaznaczenie (zaznacz wszystkie pozostałe składowe) [Ctrl+I]": "Invert selection (select all remaining partials) [Ctrl+I]",
    "Wszystko": "All",
    "Zaznacz wszystkie składowe [Ctrl+A]": "Select all partials [Ctrl+A]",
    "Odznacz": "Deselect",
    "Odznacz wszystkie składowe [Ctrl+D / Esc]": "Deselect all partials [Ctrl+D / Esc]",
    "▼ -1 pt": "▼ -1 st",
    "Obniż zaznaczone o 1 półton [Strzałka w dół]": "Lower selected by 1 semitone [Down Arrow]",
    "▲ +1 pt": "▲ +1 st",
    "Podwyższ zaznaczone o 1 półton [Strzałka w górę]": "Raise selected by 1 semitone [Up Arrow]",
    "Obniż zaznaczone o oktawę (-12 półtonów)": "Lower selected by one octave (-12 semitones)",
    "Podwyższ zaznaczone o oktawę (+12 półtonów)": "Raise selected by one octave (+12 semitones)",
    "⇅ Inwersja widma": "⇅ Spectral Inversion",
    "Odbicie lustrzane alikwotów wokół osi symetrii (f_axis)": "Mirror harmonics around symmetry axis (f_axis)",
    "◀ -50ms": "◀ -50ms",
    "Przesuń zaznaczone w lewo o 50 ms [Strzałka w lewo]": "Shift selected left by 50 ms [Left Arrow]",
    "▶ +50ms": "▶ +50ms",
    "Przesuń zaznaczone w prawo o 50 ms [Strzałka w prawo]": "Shift selected right by 50 ms [Right Arrow]",
    "⏳ Rozciągnij...": "⏳ Stretch...",
    "Rozciągnij lub zwęź oś czasu zaznaczonych składowych ze współczynnikiem (np. 1.5x)": "Stretch or compress time axis of selected partials by a factor (e.g. 1.5x)",
    "⇄ Odwróć czas": "⇄ Reverse Time",
    "Odwróć zaznaczone składowe lustrzanie w czasie": "Reverse selected partials in time",
    "-3 dB": "-3 dB",
    "Ścisz zaznaczone składowe o 3 dB": "Attenuate selected partials by 3 dB",
    "+3 dB": "+3 dB",
    "Wzmocnij zaznaczone składowe o 3 dB": "Boost selected partials by 3 dB",
    "🔇 Mute": "🔇 Mute",
    "Wycisz zaznaczone składowe (amplituda = 0)": "Mute selected partials (amplitude = 0)",
    "Czas": "Time",
    "Amplituda": "Amplitude",
    "↕ Freq": "↕ Freq",
    "Zaznaczenie składowych": "Partial Selection",
    "Zaznaczono składowe": "Selected partials",
}

EN_TO_PL: Dict[str, str] = {v: k for k, v in PL_TO_EN.items()}


def set_language(lang: str) -> None:
    global CURRENT_LANG
    if lang in ("en", "pl"):
        CURRENT_LANG = lang


def get_language() -> str:
    return CURRENT_LANG


def tr_text(text: str, lang: str | None = None) -> str:
    active = CURRENT_LANG if lang is None else lang
    if active == "en":
        return PL_TO_EN.get(text, text)
    if active == "pl":
        return EN_TO_PL.get(text, text)
    return text
