#!/usr/bin/env python3
"""PartialsLab - Analizator, edytor i resyntezator składowych sinusoidalnych.
Wsparcie dla projektów .spearproj oraz formatu IRCAM SDIF dla programu OpenMusic.
Autor: Antigravity"""

import sys
from i18n import tr_text, set_language, get_language

import os
import time
from typing import Optional, List, Set, Tuple
import numpy as np
import scipy.signal
import soundfile as sf
import sounddevice as sd

from PySide6.QtCore import Qt, QTimer, QRectF, Signal, QThread
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QFileDialog, QLabel, QComboBox, QSlider, QGroupBox,
    QStatusBar, QMessageBox, QSplitter, QProgressBar, QFrame, QButtonGroup,
    QDialog, QDoubleSpinBox, QRadioButton, QDialogButtonBox
)
from PySide6.QtGui import QFont, QColor, QKeySequence, QShortcut

import pyqtgraph as pg

from sinusoidal_engine import SinusoidalEngine, SinusoidalParams, Partial

# Ustawienia pyqtgraph
pg.setConfigOption('background', '#141619')
pg.setConfigOption('foreground', '#d0d4dc')
pg.setConfigOption('antialias', True)
pg.setConfigOption('imageAxisOrder', 'col-major')


# =========================================================================
# Dialogi: Rozciąganie czasu oraz Inwersja widma
# =========================================================================

class TimeStretchDialog(QDialog):
    """Okno dialogowe do wpisania współczynnika rozciągania czasu."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Rozciąganie czasu (Time Stretch)")
        self.resize(360, 180)
        self.setStyleSheet("""
            QDialog { background-color: #21252b; color: #ffffff; }
            QLabel { color: #d7dae0; font-size: 11px; }
            QDoubleSpinBox {
                background-color: #2c313c; color: #ffffff;
                border: 1px solid #434956; border-radius: 4px; padding: 4px;
            }
            QPushButton {
                background-color: #323742; color: #ffffff;
                border: 1px solid #484f5e; border-radius: 4px; padding: 4px 10px;
            }
            QPushButton:hover { background-color: #404654; border-color: #61afef; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Współczynnik rozciągnięcia czasu zaznaczonych składowych:"))

        spin_row = QHBoxLayout()
        self.spin_factor = QDoubleSpinBox()
        self.spin_factor.setRange(0.05, 20.0)
        self.spin_factor.setSingleStep(0.1)
        self.spin_factor.setDecimals(2)
        self.spin_factor.setValue(1.50)
        self.spin_factor.setSuffix(" x")
        spin_row.addWidget(self.spin_factor)
        layout.addLayout(spin_row)

        layout.addWidget(QLabel("<span style='color:#abb2bf;'>np. 0.50x = 2x szybciej | 2.00x = 2x wolniej</span>"))

        # Presety
        preset_row = QHBoxLayout()
        for val in [0.5, 0.75, 1.25, 1.5, 2.0]:
            btn = QPushButton(f"{val}x")
            btn.clicked.connect(lambda _, v=val: self.spin_factor.setValue(v))
            preset_row.addWidget(btn)
        layout.addLayout(preset_row)

        self.btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.btn_box.accepted.connect(self.accept)
        self.btn_box.rejected.connect(self.reject)
        layout.addWidget(self.btn_box)

    def get_factor(self) -> float:
        return float(self.spin_factor.value())


class SpectralInversionDialog(QDialog):
    """Okno dialogowe do konfiguracji inwersji widma wokół osi symetrii."""
    def __init__(self, default_f: float = 440.0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Inwersja widma (Odbicie lustrzane alikwotów)")
        self.resize(420, 260)
        self.setStyleSheet("""
            QDialog { background-color: #21252b; color: #ffffff; }
            QLabel { color: #d7dae0; font-size: 11px; }
            QDoubleSpinBox {
                background-color: #2c313c; color: #ffffff;
                border: 1px solid #434956; border-radius: 4px; padding: 4px;
            }
            QRadioButton { color: #d7dae0; font-size: 11px; }
            QPushButton {
                background-color: #323742; color: #ffffff;
                border: 1px solid #484f5e; border-radius: 4px; padding: 4px 10px;
            }
            QPushButton:hover { background-color: #404654; border-color: #61afef; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        layout.addWidget(QLabel("<b>Częstotliwość osi symetrii (f_axis):</b>"))

        f_row = QHBoxLayout()
        self.spin_f = QDoubleSpinBox()
        self.spin_f.setRange(20.0, 22050.0)
        self.spin_f.setSingleStep(10.0)
        self.spin_f.setDecimals(1)
        self.spin_f.setValue(default_f)
        self.spin_f.setSuffix(" Hz")
        f_row.addWidget(self.spin_f)
        layout.addLayout(f_row)

        btn_row = QHBoxLayout()
        btn_mean = QPushButton(f"Średnia zaznaczonych ({default_f:.1f} Hz)")
        btn_mean.clicked.connect(lambda: self.spin_f.setValue(default_f))
        btn_row.addWidget(btn_mean)

        btn_a4 = QPushButton("A4 (440 Hz)")
        btn_a4.clicked.connect(lambda: self.spin_f.setValue(440.0))
        btn_row.addWidget(btn_a4)

        btn_c4 = QPushButton("C4 (261.6 Hz)")
        btn_c4.clicked.connect(lambda: self.spin_f.setValue(261.6))
        btn_row.addWidget(btn_c4)
        layout.addLayout(btn_row)

        layout.addWidget(QLabel("<b>Tryb inwersji:</b>"))
        self.radio_log = QRadioButton("Logarytmiczny / Muzyczny (w oktawach):  f_new = f_axis² / f_old")
        self.radio_log.setToolTip("Zachowuje relacje interwałowe (np. kwinta w górę staje się kwintą w dół)")
        self.radio_log.setChecked(True)
        layout.addWidget(self.radio_log)

        self.radio_lin = QRadioButton("Liniowy (w Hz):  f_new = 2 * f_axis - f_old")
        self.radio_lin.setToolTip("Odbicie liniowe w hercach")
        layout.addWidget(self.radio_lin)

        layout.addWidget(QLabel("<span style='color:#abb2bf;'>Częstotliwości ujemne i &lt;20 Hz zostaną automatycznie obcięte.</span>"))

        self.btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.btn_box.accepted.connect(self.accept)
        self.btn_box.rejected.connect(self.reject)
        layout.addWidget(self.btn_box)

    def get_settings(self) -> Tuple[float, str]:
        mode = 'log' if self.radio_log.isChecked() else 'linear'
        return float(self.spin_f.value()), mode


# =========================================================================
# ViewBox i Struktury Historii
# =========================================================================

class SpearViewBox(pg.ViewBox):
    """
    Niestandardowy ViewBox z obsługą trybów 'pan' oraz 'select'.
    """
    sigBoxSelected = Signal(QRectF, object)
    sigPointClicked = Signal(float, float, object)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tool_mode = 'pan'

        # Półprzezroczysty prostokąt zaznaczenia
        self.selection_rect_item = pg.QtWidgets.QGraphicsRectItem()
        self.selection_rect_item.setPen(pg.mkPen(color='#ffe000', width=1.5, style=Qt.DashLine))
        self.selection_rect_item.setBrush(pg.mkBrush(QColor(255, 224, 0, 45)))
        self.selection_rect_item.setVisible(False)
        self.addItem(self.selection_rect_item, ignoreBounds=True)

    def mouseDragEvent(self, ev, axis=None):
        if self.tool_mode == 'select' and ev.button() == Qt.LeftButton:
            ev.accept()
            p1 = self.mapToView(ev.buttonDownPos())
            p2 = self.mapToView(ev.pos())
            x0 = min(p1.x(), p2.x())
            y0 = min(p1.y(), p2.y())
            w = abs(p1.x() - p2.x())
            h = abs(p1.y() - p2.y())
            rect = QRectF(x0, y0, w, h)

            if ev.isFinish():
                self.selection_rect_item.setVisible(False)
                if w > 0.005 or h > 5.0:
                    self.sigBoxSelected.emit(rect, ev.modifiers())
            else:
                self.selection_rect_item.setRect(rect)
                self.selection_rect_item.setVisible(True)
        else:
            super().mouseDragEvent(ev, axis=axis)

    def mouseClickEvent(self, ev):
        if self.tool_mode == 'select' and ev.button() == Qt.LeftButton:
            ev.accept()
            pos = self.mapToView(ev.pos())
            self.sigPointClicked.emit(pos.x(), pos.y(), ev.modifiers())
        else:
            super().mouseClickEvent(ev)


class HistoryState:
    """Stan historii do operacji Undo/Redo."""
    def __init__(self, partials: List[Partial], selected_ids: Set[int], description: str):
        self.partials = [p.clone() for p in partials]
        self.selected_ids = set(selected_ids)
        self.description = description


class AnalysisWorker(QThread):
    progress = Signal(int, str)
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, audio: np.ndarray, fs: float, params: SinusoidalParams):
        super().__init__()
        self.audio = audio
        self.fs = fs
        self.params = params
        self.is_cancelled = False

    def run(self):
        try:
            partials = SinusoidalEngine.analyze(
                audio=self.audio,
                fs=self.fs,
                params=self.params,
                progress_callback=lambda pct, msg: self.progress.emit(pct, msg),
                cancel_check=lambda: self.is_cancelled
            )
            if not self.is_cancelled:
                self.finished.emit(partials)
        except Exception as e:
            self.error.emit(str(e))

    def cancel(self):
        self.is_cancelled = True


class ResynthesisWorker(QThread):
    progress = Signal(int, str)
    finished = Signal(np.ndarray)
    error = Signal(str)

    def __init__(self, partials: List[Partial], fs: float, total_samples: int):
        super().__init__()
        self.partials = partials
        self.fs = fs
        self.total_samples = total_samples
        self.is_cancelled = False

    def run(self):
        try:
            synth = SinusoidalEngine.resynthesize(
                partials=self.partials,
                fs=self.fs,
                total_samples=self.total_samples,
                progress_callback=lambda pct, msg: self.progress.emit(pct, msg),
                cancel_check=lambda: self.is_cancelled
            )
            if not self.is_cancelled:
                self.finished.emit(synth)
        except Exception as e:
            self.error.emit(str(e))

    def cancel(self):
        self.is_cancelled = True


# =========================================================================
# Główna Klasa Aplikacji PartialsLab
# =========================================================================

class PartialsLabApp(QMainWindow):
    LOG_MAX_ZOOM = np.log10(50.0)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PartialsLab - Analiza Sinusoidalna, Edycja i Resynteza")
        self.resize(1400, 920)

        # Dane audio
        self.audio_data = None             # Mono znormalizowane
        self.raw_audio_data = None         # Oryginalne audio
        self.sample_rate = 44100
        self.duration = 0.0
        self.file_path = None

        # Wyniki STFT
        self.spectrogram_db = None
        self.frequencies = None
        self.times = None

        # Ścieżki sinusoidalne i zaznaczenie
        self.partials: List[Partial] = []
        self.selected_partial_ids: Set[int] = set()
        self.resynthesized_audio: Optional[np.ndarray] = None

        # Stos historii (Undo / Redo)
        self.undo_stack: List[HistoryState] = []
        self.redo_stack: List[HistoryState] = []

        # Wątki w tle
        self.analysis_worker: Optional[AnalysisWorker] = None
        self.resynth_worker: Optional[ResynthesisWorker] = None
        self.pending_play_resynth = False

        # Odtwarzanie dźwięku
        self.is_playing = False
        self.current_playback_type = None
        self.last_played_type = 'original'
        self.play_start_audio_time = 0.0
        self.play_start_wall_time = 0.0
        self.play_timer = QTimer(self)
        self.play_timer.setInterval(25)
        self.play_timer.timeout.connect(self._update_playback_cursor)

        # Flagi powiększenia
        self._is_programmatic_zoom = False
        self._is_syncing_from_view = False

        self._setup_ui()
        self._setup_plots()
        self._setup_shortcuts()
        self._setup_connections()

    def _setup_ui(self):
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        self.setStyleSheet("""
            QMainWindow { background-color: #1a1c20; }
            QFrame#panel {
                background-color: #24272e; border: 1px solid #363b45;
                border-radius: 6px; padding: 3px;
            }
            QFrame#zoom_frame {
                background-color: #21242b; border: 1px solid #363b45; border-radius: 5px;
            }
            QPushButton {
                background-color: #323742; color: #ffffff;
                border: 1px solid #484f5e; border-radius: 4px;
                padding: 5px 10px; font-weight: bold; font-size: 11px;
            }
            QPushButton:hover { background-color: #404654; border-color: #61afef; }
            QPushButton:pressed { background-color: #21252b; }
            QPushButton:disabled {
                background-color: #282c34; color: #5c6370; border-color: #353b45;
            }
            QPushButton#action_btn { background-color: #2d4f7c; border: 1px solid #4371ae; }
            QPushButton#action_btn:hover { background-color: #3a659e; }
            QPushButton#resynth_btn { background-color: #1f614d; border: 1px solid #2ea07d; }
            QPushButton#resynth_btn:hover { background-color: #287a61; }
            QPushButton#rewind_btn { background-color: #383c48; border: 1px solid #4f5666; }
            QPushButton#rewind_btn:hover { background-color: #484e5c; border-color: #98c379; }
            QPushButton#mode_btn {
                background-color: #2c313c; color: #abb2bf;
                border: 1px solid #3e4451; border-radius: 4px; padding: 5px 10px; font-weight: bold;
            }
            QPushButton#mode_btn:checked {
                background-color: #284b77; color: #ffffff; border: 1px solid #61afef;
            }
            QPushButton#delete_btn {
                background-color: #4c2828; color: #ff8585; border: 1px solid #6e3a3a;
            }
            QPushButton#delete_btn:hover { background-color: #633333; border-color: #ff6b6b; }
            QPushButton#delete_btn:disabled {
                background-color: #282c34; color: #5c6370; border-color: #353b45;
            }
            QPushButton#zoom_mini_btn {
                background-color: #2c313c; color: #d7dae0;
                border: 1px solid #3e4451; border-radius: 3px; font-weight: bold; font-size: 12px; padding: 0px;
            }
            QPushButton#zoom_mini_btn:hover {
                background-color: #3e4451; border-color: #61afef; color: #ffffff;
            }
            QPushButton#reset_btn {
                background-color: #2a3442; color: #98c379;
                border: 1px solid #3f5068; font-weight: bold; padding: 4px 10px;
            }
            QPushButton#reset_btn:hover { background-color: #354254; border-color: #98c379; }
            QComboBox {
                background-color: #2d313b; color: #ffffff;
                border: 1px solid #434956; border-radius: 4px; padding: 3px 8px; font-size: 11px;
            }
            QLabel { color: #abb2bf; font-size: 11px; }
            QProgressBar {
                border: 1px solid #434956; border-radius: 3px;
                text-align: center; color: #ffffff; font-size: 10px; background-color: #21252b;
            }
            QProgressBar::chunk { background-color: #61afef; border-radius: 2px; }
            QSlider::groove:horizontal { height: 5px; background: #282c34; border-radius: 2px; }
            QSlider::sub-page:horizontal { background: #61afef; border-radius: 2px; }
            QSlider::handle:horizontal {
                background: #abb2bf; border: 1px solid #5c6370; width: 14px;
                margin-top: -5px; margin-bottom: -5px; border-radius: 7px;
            }
            QSlider::handle:horizontal:hover { background: #ffffff; border-color: #61afef; }
            QSlider::groove:vertical { width: 5px; background: #282c34; border-radius: 2px; }
            QSlider::add-page:vertical { background: #61afef; border-radius: 2px; }
            QSlider::handle:vertical {
                background: #abb2bf; border: 1px solid #5c6370; height: 14px;
                margin-left: -5px; margin-right: -5px; border-radius: 7px;
            }
            QSlider::handle:vertical:hover { background: #ffffff; border-color: #61afef; }
        """)

        # ==========================================
        # 1. Pasek górny: Plik, Projekty (.spearproj), SDIF, Odtwarzanie, Undo/Redo
        # ==========================================
        top_bar = QFrame()
        top_bar.setObjectName("panel")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(6, 4, 6, 4)
        top_layout.setSpacing(5)

        self.btn_open = QPushButton("📂 Wczytaj WAV")
        self.btn_open.setToolTip("Wczytaj plik audio z dysku (Ctrl+O)")
        top_layout.addWidget(self.btn_open)

        self.btn_sample = QPushButton("🎵 Próbka")
        self.btn_sample.setToolTip("Wygeneruj i wczytaj testowy plik ze świergotami i harmonicznymi")
        top_layout.addWidget(self.btn_sample)

        self.btn_analyze = QPushButton("⚡ Analizuj (MQ)")
        self.btn_analyze.setObjectName("action_btn")
        self.btn_analyze.setToolTip("Uruchom analizę śledzenia składowych metodą McAulay-Quatieri")
        self.btn_analyze.setEnabled(False)
        top_layout.addWidget(self.btn_analyze)

        # Projekty .spearproj
        self.btn_load_proj = QPushButton("📂 Wczytaj projekt")
        self.btn_load_proj.setToolTip("Wczytaj zapisany projekt (.spearproj) bez ponownej analizy WAV")
        top_layout.addWidget(self.btn_load_proj)

        self.btn_save_proj = QPushButton("💾 Zapisz projekt")
        self.btn_save_proj.setToolTip("Zapisz bieżący model składowych i zaznaczenie do pliku .spearproj")
        self.btn_save_proj.setEnabled(False)
        top_layout.addWidget(self.btn_save_proj)

        # Eksport SDIF
        self.btn_export_sdif = QPushButton("📤 Eksportuj SDIF")
        self.btn_export_sdif.setToolTip("Eksportuj składowe (zaznaczone lub wszystkie) do formatu SDIF 1TRC dla OpenMusic")
        self.btn_export_sdif.setEnabled(False)
        top_layout.addWidget(self.btn_export_sdif)
        self.btn_export_om_json = QPushButton("📤 Eksportuj OM JSON")
        self.btn_export_om_json.setToolTip("Eksportuj składowe do pliku JSON łatwego do wczytania w OpenMusic")
        self.btn_export_om_json.setEnabled(False)
        top_layout.addWidget(self.btn_export_om_json)
        self.btn_export_txt = QPushButton("📤 Eksportuj TXT")
        self.btn_export_txt.setToolTip("Eksportuj składowe do pliku tekstowego (.txt) do wczytania w OpenMusic (TEXTFILE)")
        self.btn_export_txt.setEnabled(False)
        top_layout.addWidget(self.btn_export_txt)

        top_layout.addSpacing(8)

        # Odtwarzanie
        self.btn_play_orig = QPushButton("▶ Oryginał")
        self.btn_play_orig.setToolTip("Odtwórz / Wstrzymaj oryginalne nagranie audio [Spacja]")
        self.btn_play_orig.setEnabled(False)
        top_layout.addWidget(self.btn_play_orig)

        self.btn_play_resynth = QPushButton("🔊 Resynteza")
        self.btn_play_resynth.setObjectName("resynth_btn")
        self.btn_play_resynth.setToolTip("Odtwórz / Wstrzymaj dźwięk zsyntetyzowany ze składowych sinusoidalnych")
        self.btn_play_resynth.setEnabled(False)
        top_layout.addWidget(self.btn_play_resynth)

        self.btn_stop = QPushButton("⏹ Zatrzymaj")
        self.btn_stop.setToolTip("Zatrzymaj odtwarzanie [Esc]")
        self.btn_stop.setEnabled(False)
        top_layout.addWidget(self.btn_stop)

        self.btn_rewind = QPushButton("⏮ Do początku")
        self.btn_rewind.setObjectName("rewind_btn")
        self.btn_rewind.setToolTip("Przewiń pozycję odtwarzania i kursor do początku (0.00 s) [Home / Enter]")
        self.btn_rewind.setEnabled(False)
        top_layout.addWidget(self.btn_rewind)

        self.btn_save_resynth = QPushButton("💾 Eksportuj WAV...")
        self.btn_save_resynth.setToolTip("Eksportuj zsyntetyzowany dźwięk do pliku WAV (Ctrl+S)")
        self.btn_save_resynth.setEnabled(False)
        top_layout.addWidget(self.btn_save_resynth)

        top_layout.addSpacing(8)

        # Historia zmian: Undo / Redo
        self.btn_undo = QPushButton("↩ Cofnij")
        self.btn_undo.setToolTip("Cofnij ostatnią zmianę (Ctrl+Z)")
        self.btn_undo.setEnabled(False)
        top_layout.addWidget(self.btn_undo)

        self.btn_redo = QPushButton("↪ Ponów")
        self.btn_redo.setToolTip("Przywróć cofniętą zmianę (Ctrl+Y)")
        self.btn_redo.setEnabled(False)
        top_layout.addWidget(self.btn_redo)

        top_layout.addStretch()
        main_layout.addWidget(top_bar)

        # ==========================================
        # 2. Pasek edycji składowych i zaawansowanych przekształceń
        # ==========================================
        edit_bar = QFrame()
        edit_bar.setObjectName("panel")
        _edit_vbox = QVBoxLayout(edit_bar)
        _edit_vbox.setContentsMargins(6, 4, 6, 4)
        _edit_vbox.setSpacing(4)
        edit_row1 = QHBoxLayout()
        edit_row1.setContentsMargins(0, 0, 0, 0)
        edit_row1.setSpacing(5)
        edit_row2 = QHBoxLayout()
        edit_row2.setContentsMargins(0, 0, 0, 0)
        edit_row2.setSpacing(5)
        edit_row1.setContentsMargins(6, 4, 6, 4)
        edit_row1.setSpacing(5)

        # Przełącznik trybu kursora
        edit_row1.addWidget(QLabel("<b>Tryb:</b>"))
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)

        self.btn_mode_pan = QPushButton("🖐 Nawigacja")
        self.btn_mode_pan.setObjectName("mode_btn")
        self.btn_mode_pan.setCheckable(True)
        self.btn_mode_pan.setChecked(True)
        self.btn_mode_pan.setToolTip("Tryb przesuwania widma lewym przyciskiem myszy [V]")
        self.mode_group.addButton(self.btn_mode_pan)
        edit_row1.addWidget(self.btn_mode_pan)

        self.btn_mode_select = QPushButton("⬚ Zaznaczanie")
        self.btn_mode_select.setObjectName("mode_btn")
        self.btn_mode_select.setCheckable(True)
        self.btn_mode_select.setToolTip("Tryb zaznaczania prostokątem / kliknięciem [S]")
        self.mode_group.addButton(self.btn_mode_select)
        edit_row1.addWidget(self.btn_mode_select)

        sep_e1 = QFrame()
        sep_e1.setFrameShape(QFrame.VLine)
        sep_e1.setStyleSheet("color: #3e4451;")
        edit_row1.addWidget(sep_e1)

        # Operacje na zaznaczeniu
        self.btn_delete_sel = QPushButton("🗑 Usuń")
        self.btn_delete_sel.setObjectName("delete_btn")
        self.btn_delete_sel.setToolTip("Usuń zaznaczone składowe z modelu [Del / Backspace]")
        self.btn_delete_sel.setEnabled(False)
        edit_row1.addWidget(self.btn_delete_sel)

        self.btn_invert_sel = QPushButton("⇄ Odwróć wybór")
        self.btn_invert_sel.setToolTip("Odwróć zaznaczenie (zaznacz wszystkie pozostałe składowe) [Ctrl+I]")
        self.btn_invert_sel.setEnabled(False)
        edit_row1.addWidget(self.btn_invert_sel)
        self.btn_shortest_dlg = QPushButton("⏱ ≤s")
        self.btn_shortest_dlg.setFixedWidth(56)
        self.btn_shortest_dlg.setToolTip(tr_text("Zaznacz składowe krótsze lub równe podanemu czasowi"))
        self.btn_shortest_dlg.clicked.connect(self._select_shortest_dialog)
        edit_row1.addWidget(self.btn_shortest_dlg)
        self.btn_quietest_dlg = QPushButton("🔇 ≤dB")
        self.btn_quietest_dlg.setFixedWidth(64)
        self.btn_quietest_dlg.setToolTip(tr_text("Zaznacz składowe cichsze lub równe podanemu progowi w dB"))
        self.btn_quietest_dlg.clicked.connect(self._select_quietest_dialog)
        edit_row1.addWidget(self.btn_quietest_dlg)

        self.btn_select_all = QPushButton("Wszystko")
        self.btn_select_all.setToolTip("Zaznacz wszystkie składowe [Ctrl+A]")
        self.btn_select_all.setEnabled(False)
        edit_row1.addWidget(self.btn_select_all)

        self.btn_deselect_all = QPushButton("Odznacz")
        self.btn_deselect_all.setToolTip("Odznacz wszystkie składowe [Ctrl+D / Esc]")
        self.btn_deselect_all.setEnabled(False)
        edit_row1.addWidget(self.btn_deselect_all)
        self.btn_toggle_lang = QPushButton("EN" if get_language() == "pl" else "PL")
        self.btn_toggle_lang.setFixedWidth(44)
        self.btn_toggle_lang.setToolTip("Przełącz język PL / EN")
        self.btn_toggle_lang.clicked.connect(self._toggle_language)
        edit_row1.addWidget(self.btn_toggle_lang)
        edit_row1.addStretch()

        sep_e2 = QFrame()
        sep_e2.setFrameShape(QFrame.VLine)
        sep_e2.setStyleSheet("color: #3e4451;")
        edit_row2.addWidget(sep_e2)

        # Przekształcenia: Wysokość i Inwersja widma
        edit_row2.addWidget(QLabel("Wysokość:"))
        self.btn_pitch_down = QPushButton("▼ -1 pt")
        self.btn_pitch_down.setToolTip("Obniż zaznaczone o 1 półton [Strzałka w dół]")
        self.btn_pitch_down.setEnabled(False)
        edit_row2.addWidget(self.btn_pitch_down)

        self.btn_pitch_up = QPushButton("▲ +1 pt")
        self.btn_pitch_up.setToolTip("Podwyższ zaznaczone o 1 półton [Strzałka w górę]")
        self.btn_pitch_up.setEnabled(False)
        edit_row2.addWidget(self.btn_pitch_up)

        self.btn_octave_down = QPushButton("▼ -12")
        self.btn_octave_down.setToolTip("Obniż zaznaczone o oktawę (-12 półtonów)")
        self.btn_octave_down.setEnabled(False)
        edit_row2.addWidget(self.btn_octave_down)

        self.btn_octave_up = QPushButton("▲ +12")
        self.btn_octave_up.setToolTip("Podwyższ zaznaczone o oktawę (+12 półtonów)")
        self.btn_octave_up.setEnabled(False)
        edit_row2.addWidget(self.btn_octave_up)

        self.btn_inversion = QPushButton("⇅ Inwersja widma")
        self.btn_inversion.setToolTip("Odbicie lustrzane alikwotów wokół osi symetrii (f_axis)")
        self.btn_inversion.setEnabled(False)
        edit_row2.addWidget(self.btn_inversion)

        sep_e3 = QFrame()
        sep_e3.setFrameShape(QFrame.VLine)
        sep_e3.setStyleSheet("color: #3e4451;")
        edit_row2.addWidget(sep_e3)

        # Czas: Przesuwanie, Rozciąganie i Odwracanie
        edit_row2.addWidget(QLabel("Czas:"))
        self.btn_time_left = QPushButton("◀ -50ms")
        self.btn_time_left.setToolTip("Przesuń zaznaczone w lewo o 50 ms [Strzałka w lewo]")
        self.btn_time_left.setEnabled(False)
        edit_row2.addWidget(self.btn_time_left)

        self.btn_time_right = QPushButton("▶ +50ms")
        self.btn_time_right.setToolTip("Przesuń zaznaczone w prawo o 50 ms [Strzałka w prawo]")
        self.btn_time_right.setEnabled(False)
        edit_row2.addWidget(self.btn_time_right)

        self.btn_time_stretch = QPushButton("⏳ Rozciągnij...")
        self.btn_time_stretch.setToolTip("Rozciągnij lub zwęź oś czasu zaznaczonych składowych ze współczynnikiem (np. 1.5x)")
        self.btn_time_stretch.setEnabled(False)
        edit_row2.addWidget(self.btn_time_stretch)

        self.btn_time_reverse = QPushButton("⇄ Odwróć czas")
        self.btn_time_reverse.setToolTip("Odwróć zaznaczone składowe lustrzanie w czasie")
        self.btn_time_reverse.setEnabled(False)
        edit_row2.addWidget(self.btn_time_reverse)

        sep_e4 = QFrame()
        sep_e4.setFrameShape(QFrame.VLine)
        sep_e4.setStyleSheet("color: #3e4451;")
        edit_row2.addWidget(sep_e4)

        # Głośność (Gain)
        edit_row2.addWidget(QLabel("Gain:"))
        self.btn_gain_down = QPushButton("-3 dB")
        self.btn_gain_down.setToolTip("Ścisz zaznaczone składowe o 3 dB")
        self.btn_gain_down.setEnabled(False)
        edit_row2.addWidget(self.btn_gain_down)

        self.btn_gain_up = QPushButton("+3 dB")
        self.btn_gain_up.setToolTip("Wzmocnij zaznaczone składowe o 3 dB")
        self.btn_gain_up.setEnabled(False)
        edit_row2.addWidget(self.btn_gain_up)

        self.btn_gain_mute = QPushButton("🔇 Mute")
        self.btn_gain_mute.setToolTip("Wycisz zaznaczone składowe (amplituda = 0)")
        self.btn_gain_mute.setEnabled(False)
        edit_row2.addWidget(self.btn_gain_mute)

        edit_row2.addStretch()
        _edit_vbox.addLayout(edit_row1)
        _edit_vbox.addLayout(edit_row2)
        main_layout.addWidget(edit_bar)

        # ==========================================
        # 3. Pasek parametrów widoku i analizy
        # ==========================================
        options_bar = QFrame()
        options_bar.setObjectName("panel")
        opt_layout = QHBoxLayout(options_bar)
        opt_layout.setContentsMargins(6, 4, 6, 4)
        opt_layout.setSpacing(8)

        opt_layout.addWidget(QLabel("Widok:"))
        self.combo_view_mode = QComboBox()
        self.combo_view_mode.addItems([
            "Ścieżki + Spektrogram",
            "Tylko ścieżki",
            "Tylko spektrogram"
        ])
        opt_layout.addWidget(self.combo_view_mode)

        opt_layout.addWidget(QLabel("Kolor:"))
        self.combo_track_color = QComboBox()
        self.combo_track_color.addItems([
            "Neon Cyjan (#00ffff)",
            "Złocisty Bursztyn (#ffc800)",
            "Neon Limonka (#39ff14)",
            "Karminowy (#ff3366)",
            "Biały (#ffffff)"
        ])
        opt_layout.addWidget(self.combo_track_color)

        opt_layout.addWidget(QLabel("Grubość:"))
        self.combo_track_width = QComboBox()
        self.combo_track_width.addItems(["1.0 px", "1.5 px", "2.0 px", "2.5 px"])
        self.combo_track_width.setCurrentText("1.5 px")
        opt_layout.addWidget(self.combo_track_width)

        opt_layout.addSpacing(10)

        opt_layout.addWidget(QLabel("Próg:"))
        self.combo_threshold = QComboBox()
        self.combo_threshold.addItems(["-40 dB", "-46 dB", "-52 dB", "-60 dB", "-70 dB"])
        self.combo_threshold.setCurrentText("-52 dB")
        opt_layout.addWidget(self.combo_threshold)

        opt_layout.addWidget(QLabel("Min. dł.:"))
        self.combo_min_len = QComboBox()
        self.combo_min_len.addItems(["2 ramki", "4 ramki", "6 ramek", "8 ramek", "12 ramek"])
        self.combo_min_len.setCurrentText("4 ramki")
        opt_layout.addWidget(self.combo_min_len)

        opt_layout.addWidget(QLabel("FFT:"))
        self.combo_fft = QComboBox()
        self.combo_fft.addItems(["1024", "2048", "4096"])
        self.combo_fft.setCurrentText("2048")
        opt_layout.addWidget(self.combo_fft)

        opt_layout.addWidget(QLabel("Paleta:"))
        self.combo_cmap = QComboBox()
        self.combo_cmap.addItems(["inferno", "viridis", "magma", "plasma", "turbo"])
        self.combo_cmap.setCurrentText("inferno")
        opt_layout.addWidget(self.combo_cmap)

        opt_layout.addStretch()
        main_layout.addWidget(options_bar)

        # ==========================================
        # 4. Główny obszar wykresów (Splitter)
        # ==========================================
        self.splitter = QSplitter(Qt.Vertical)

        # Wykres fali dźwiękowej
        self.waveform_widget = pg.PlotWidget(title="Przebieg fali dźwiękowej (Waveform) – Kliknij, aby przesunąć kursor")
        self.waveform_widget.showGrid(x=True, y=True, alpha=0.25)
        self.waveform_widget.setLabel('bottom', "Czas", units="s")
        self.waveform_widget.setLabel('left', "Amplituda")
        self.waveform_curve = self.waveform_widget.plot(pen=pg.mkPen(color='#4fc1ff', width=1))
        self.waveform_cursor = pg.InfiniteLine(pos=0, angle=90, pen=pg.mkPen(color='#ff4444', width=1.5))
        self.waveform_widget.addItem(self.waveform_cursor)

        # Kontener dolnego wykresu
        spec_container = QWidget()
        spec_container_layout = QVBoxLayout(spec_container)
        spec_container_layout.setContentsMargins(0, 0, 0, 0)
        spec_container_layout.setSpacing(4)

        # Środkowy wiersz: Pionowy panel Zoom Y po lewej stronie + Wykres spektrogramu
        spec_mid_row = QHBoxLayout()
        spec_mid_row.setContentsMargins(0, 0, 0, 0)
        spec_mid_row.setSpacing(4)

        # Pionowy panel: Zoom Y
        zoom_y_frame = QFrame()
        zoom_y_frame.setObjectName("zoom_frame")
        zoom_y_frame.setFixedWidth(46)
        zoom_y_layout = QVBoxLayout(zoom_y_frame)
        zoom_y_layout.setContentsMargins(3, 6, 3, 6)
        zoom_y_layout.setSpacing(4)

        lbl_zoom_y_title = QLabel("↕ Freq")
        lbl_zoom_y_title.setStyleSheet("font-weight: bold; font-size: 10px; color: #61afef;")
        lbl_zoom_y_title.setAlignment(Qt.AlignCenter)
        zoom_y_layout.addWidget(lbl_zoom_y_title)

        self.btn_zoom_y_in = QPushButton("+")
        self.btn_zoom_y_in.setObjectName("zoom_mini_btn")
        self.btn_zoom_y_in.setFixedSize(26, 24)
        self.btn_zoom_y_in.setToolTip("Przybliż skalę częstotliwości (Zoom Y In)")
        zoom_y_layout.addWidget(self.btn_zoom_y_in, 0, Qt.AlignCenter)

        self.slider_zoom_y = QSlider(Qt.Vertical)
        self.slider_zoom_y.setRange(0, 1000)
        self.slider_zoom_y.setValue(0)
        self.slider_zoom_y.setToolTip("Suwak powiększenia częstotliwości (Zoom Y)")
        zoom_y_layout.addWidget(self.slider_zoom_y, 1, Qt.AlignCenter)

        self.btn_zoom_y_out = QPushButton("-")
        self.btn_zoom_y_out.setObjectName("zoom_mini_btn")
        self.btn_zoom_y_out.setFixedSize(26, 24)
        self.btn_zoom_y_out.setToolTip("Oddal skalę częstotliwości (Zoom Y Out)")
        zoom_y_layout.addWidget(self.btn_zoom_y_out, 0, Qt.AlignCenter)

        self.lbl_zoom_y_val = QLabel("1.0x")
        self.lbl_zoom_y_val.setStyleSheet("font-size: 10px; color: #abb2bf;")
        self.lbl_zoom_y_val.setAlignment(Qt.AlignCenter)
        zoom_y_layout.addWidget(self.lbl_zoom_y_val)

        spec_mid_row.addWidget(zoom_y_frame)

        # Wykres spektrogramu i ścieżek
        self.spec_layout_widget = pg.GraphicsLayoutWidget()
        self.spear_vb = SpearViewBox()
        self.spec_plot = self.spec_layout_widget.addPlot(
            viewBox=self.spear_vb,
            title="Widok Spektralny i Ścieżki Składowych"
        )
        self.spec_plot.showGrid(x=True, y=True, alpha=0.25)
        self.spec_plot.setLabel('bottom', "Czas", units="s")
        self.spec_plot.setLabel('left', "Częstotliwość", units="Hz")

        self.img_item = pg.ImageItem()
        self.spec_plot.addItem(self.img_item)

        self.partials_curve = pg.PlotCurveItem(
            connect='finite',
            pen=pg.mkPen(color='#00ffff', width=1.5)
        )
        self.spec_plot.addItem(self.partials_curve)

        self.selected_partials_curve = pg.PlotCurveItem(
            connect='finite',
            pen=pg.mkPen(color='#ffe000', width=2.4)
        )
        self.spec_plot.addItem(self.selected_partials_curve)

        self.spec_cursor = pg.InfiniteLine(pos=0, angle=90, pen=pg.mkPen(color='#ff4444', width=1.5))
        self.spec_plot.addItem(self.spec_cursor)

        self.hist_lut = pg.HistogramLUTItem()
        self.hist_lut.setImageItem(self.img_item)
        self.spec_layout_widget.addItem(self.hist_lut)

        spec_mid_row.addWidget(self.spec_layout_widget, stretch=1)
        spec_container_layout.addLayout(spec_mid_row, stretch=1)

        # Poziomy pasek: Zoom X
        zoom_x_bar = QFrame()
        zoom_x_bar.setObjectName("zoom_frame")
        zoom_x_layout = QHBoxLayout(zoom_x_bar)
        zoom_x_layout.setContentsMargins(8, 4, 8, 4)
        zoom_x_layout.setSpacing(8)

        lbl_zoom_x_title = QLabel("<b>↔ Zoom Czasu (X):</b>")
        lbl_zoom_x_title.setStyleSheet("color: #61afef;")
        zoom_x_layout.addWidget(lbl_zoom_x_title)

        self.btn_zoom_x_out = QPushButton("-")
        self.btn_zoom_x_out.setObjectName("zoom_mini_btn")
        self.btn_zoom_x_out.setFixedSize(26, 22)
        self.btn_zoom_x_out.setToolTip("Oddal oś czasu (Zoom X Out)")
        zoom_x_layout.addWidget(self.btn_zoom_x_out)

        self.slider_zoom_x = QSlider(Qt.Horizontal)
        self.slider_zoom_x.setRange(0, 1000)
        self.slider_zoom_x.setValue(0)
        self.slider_zoom_x.setToolTip("Suwak powiększenia osi czasu (Zoom X)")
        zoom_x_layout.addWidget(self.slider_zoom_x, 1)

        self.btn_zoom_x_in = QPushButton("+")
        self.btn_zoom_x_in.setObjectName("zoom_mini_btn")
        self.btn_zoom_x_in.setFixedSize(26, 22)
        self.btn_zoom_x_in.setToolTip("Przybliż oś czasu (Zoom X In)")
        zoom_x_layout.addWidget(self.btn_zoom_x_in)

        self.lbl_zoom_x_val = QLabel("1.0x")
        self.lbl_zoom_x_val.setFixedWidth(38)
        self.lbl_zoom_x_val.setStyleSheet("font-weight: bold; color: #abb2bf;")
        zoom_x_layout.addWidget(self.lbl_zoom_x_val)

        sep1 = QFrame()
        sep1.setFrameShape(QFrame.VLine)
        sep1.setStyleSheet("color: #3e4451;")
        zoom_x_layout.addWidget(sep1)

        self.btn_reset_view = QPushButton("⟲ Resetuj widok (100%)")
        self.btn_reset_view.setObjectName("reset_btn")
        self.btn_reset_view.setToolTip("Przywróć pełny widok osi czasu oraz pełne pasmo częstotliwości")
        zoom_x_layout.addWidget(self.btn_reset_view)

        self.btn_preset_bass = QPushButton("Basy (<2 kHz)")
        self.btn_preset_bass.setToolTip("Szybki podgląd niskich częstotliwości i podstawowych harmonicznych (0 - 2000 Hz)")
        zoom_x_layout.addWidget(self.btn_preset_bass)

        self.btn_preset_mid = QPushButton("Średnie (<6 kHz)")
        self.btn_preset_mid.setToolTip("Szybki podgląd alikwotów i środkowego pasma (0 - 6000 Hz)")
        zoom_x_layout.addWidget(self.btn_preset_mid)

        self.lbl_view_ranges = QLabel("Widok: 0.00s – 0.00s | 0 – 0 Hz")
        self.lbl_view_ranges.setStyleSheet("color: #98c379; font-size: 11px;")
        zoom_x_layout.addWidget(self.lbl_view_ranges)

        spec_container_layout.addWidget(zoom_x_bar)

        self.waveform_widget.setXLink(self.spec_plot)

        self.splitter.addWidget(self.waveform_widget)
        self.splitter.addWidget(spec_container)
        self.splitter.setSizes([160, 560])

        main_layout.addWidget(self.splitter, stretch=1)

        # ==========================================
        # 5. Dolny pasek postępu i informacji
        # ==========================================
        bottom_panel = QFrame()
        bottom_panel.setObjectName("panel")
        bottom_layout = QHBoxLayout(bottom_panel)
        bottom_layout.setContentsMargins(6, 2, 6, 2)
        bottom_layout.setSpacing(12)

        self.lbl_info = QLabel("Brak wczytanego pliku audio.")
        self.lbl_partials_count = QLabel("")
        self.lbl_coords = QLabel("Czas: - | Częstotliwość: -")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setVisible(False)

        bottom_layout.addWidget(self.lbl_info)
        bottom_layout.addWidget(self.lbl_partials_count)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.progress_bar)
        bottom_layout.addWidget(self.lbl_coords)

        main_layout.addWidget(bottom_panel)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Gotowy. Wczytaj plik WAV (Ctrl+O) lub projekt .spearproj.")

        # Wyłączenie fokusu klawiatury dla przycisków
        for btn in [
            self.btn_open, self.btn_sample, self.btn_analyze,
            self.btn_load_proj, self.btn_save_proj, self.btn_export_sdif, self.btn_export_om_json, self.btn_export_txt,
            self.btn_play_orig, self.btn_play_resynth, self.btn_stop,
            self.btn_rewind, self.btn_save_resynth, self.btn_undo, self.btn_redo,
            self.btn_mode_pan, self.btn_mode_select,
            self.btn_delete_sel, self.btn_invert_sel, self.btn_select_all, self.btn_deselect_all,
            self.btn_pitch_down, self.btn_pitch_up, self.btn_octave_down, self.btn_octave_up,
            self.btn_inversion, self.btn_time_left, self.btn_time_right,
            self.btn_time_stretch, self.btn_time_reverse,
            self.btn_gain_down, self.btn_gain_up, self.btn_gain_mute,
            self.btn_zoom_x_in, self.btn_zoom_x_out,
            self.btn_zoom_y_in, self.btn_zoom_y_out,
            self.btn_reset_view, self.btn_preset_bass, self.btn_preset_mid
        ]:
            btn.setFocusPolicy(Qt.NoFocus)

        for cb in [
            self.combo_view_mode, self.combo_track_color, self.combo_track_width,
            self.combo_threshold, self.combo_min_len, self.combo_fft, self.combo_cmap
        ]:
            cb.setFocusPolicy(Qt.ClickFocus)

        self.slider_zoom_x.setFocusPolicy(Qt.ClickFocus)
        self.slider_zoom_y.setFocusPolicy(Qt.ClickFocus)

        self._apply_colormap("inferno")
        self._refresh_language_ui()

    def _setup_plots(self):
        self.spec_plot.scene().sigMouseMoved.connect(self._on_mouse_moved)
        self.waveform_widget.scene().sigMouseClicked.connect(self._on_waveform_clicked)
        self.spear_vb.sigBoxSelected.connect(self._on_spec_box_selected)
        self.spear_vb.sigPointClicked.connect(self._on_spec_point_clicked)
        self.spec_plot.scene().sigMouseClicked.connect(self._on_spec_clicked)
        self.spec_plot.vb.sigRangeChanged.connect(self._on_view_range_changed)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key_Space), self, self._toggle_play_pause)
        QShortcut(QKeySequence.Open, self, self._open_file_dialog)          # Ctrl+O
        QShortcut(QKeySequence.Save, self, self._save_resynthesis_to_wav)  # Ctrl+S
        QShortcut(QKeySequence.Undo, self, self._undo)                     # Ctrl+Z
        QShortcut(QKeySequence.Redo, self, self._redo)                     # Ctrl+Y
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, self._redo)
        QShortcut(QKeySequence("Ctrl+I"), self, self._invert_selection)
        QShortcut(QKeySequence.SelectAll, self, self._select_all)          # Ctrl+A
        QShortcut(QKeySequence.Deselect, self, self._deselect_all)         # Ctrl+D
        QShortcut(QKeySequence(Qt.Key_Home), self, self._rewind_to_start)
        QShortcut(QKeySequence(Qt.Key_Return), self, self._rewind_to_start)
        QShortcut(QKeySequence(Qt.Key_Enter), self, self._rewind_to_start)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self._handle_escape)

    def _setup_connections(self):
        self.btn_open.clicked.connect(self._open_file_dialog)
        self.btn_sample.clicked.connect(self._load_sample)
        self.btn_analyze.clicked.connect(self._run_sinusoidal_analysis)
        self.btn_load_proj.clicked.connect(self._load_project)
        self.btn_save_proj.clicked.connect(self._save_project)
        self.btn_export_sdif.clicked.connect(self._export_sdif)
        self.btn_export_om_json.clicked.connect(self._export_openmusic_json)
        self.btn_export_txt.clicked.connect(self._export_txt)

        self.btn_play_orig.clicked.connect(self._play_original)
        self.btn_play_resynth.clicked.connect(self._play_resynthesis)
        self.btn_stop.clicked.connect(self._stop_playback)
        self.btn_rewind.clicked.connect(self._rewind_to_start)
        self.btn_save_resynth.clicked.connect(self._save_resynthesis_to_wav)
        self.btn_undo.clicked.connect(self._undo)
        self.btn_redo.clicked.connect(self._redo)

        # Tryb kursora
        self.btn_mode_pan.clicked.connect(lambda: self._set_tool_mode('pan'))
        self.btn_mode_select.clicked.connect(lambda: self._set_tool_mode('select'))

        # Operacje na zaznaczeniu
        self.btn_delete_sel.clicked.connect(self._delete_selected)
        self.btn_invert_sel.clicked.connect(self._invert_selection)
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_deselect_all.clicked.connect(self._deselect_all)

        # Przekształcenia wysokości
        self.btn_pitch_down.clicked.connect(lambda: self._shift_pitch(-1.0))
        self.btn_pitch_up.clicked.connect(lambda: self._shift_pitch(1.0))
        self.btn_octave_down.clicked.connect(lambda: self._shift_pitch(-12.0))
        self.btn_octave_up.clicked.connect(lambda: self._shift_pitch(12.0))
        self.btn_inversion.clicked.connect(self._prompt_spectral_inversion)

        # Przekształcenia czasu
        self.btn_time_left.clicked.connect(lambda: self._shift_time(-0.05))
        self.btn_time_right.clicked.connect(lambda: self._shift_time(0.05))
        self.btn_time_stretch.clicked.connect(self._prompt_time_stretch)
        self.btn_time_reverse.clicked.connect(self._time_reverse_selected)

        # Głośność
        self.btn_gain_down.clicked.connect(lambda: self._apply_gain(-3.0))
        self.btn_gain_up.clicked.connect(lambda: self._apply_gain(3.0))
        self.btn_gain_mute.clicked.connect(lambda: self._apply_gain(-999.0))

        # Widok i parametry
        self.combo_view_mode.currentIndexChanged.connect(self._update_view_mode)
        self.combo_track_color.currentIndexChanged.connect(self._update_track_pen)
        self.combo_track_width.currentIndexChanged.connect(self._update_track_pen)
        self.combo_cmap.currentTextChanged.connect(self._apply_colormap)
        self.combo_fft.currentIndexChanged.connect(self._recalculate_spectrogram)

        # Kontrolki Zoom X i Zoom Y
        self.slider_zoom_x.valueChanged.connect(self._on_slider_zoom_x_changed)
        self.slider_zoom_y.valueChanged.connect(self._on_slider_zoom_y_changed)
        self.btn_zoom_x_in.clicked.connect(self._zoom_x_in)
        self.btn_zoom_x_out.clicked.connect(self._zoom_x_out)
        self.btn_zoom_y_in.clicked.connect(self._zoom_y_in)
        self.btn_zoom_y_out.clicked.connect(self._zoom_y_out)

        self.btn_reset_view.clicked.connect(self._reset_view)
        self.btn_preset_bass.clicked.connect(self._preset_bass)
        self.btn_preset_mid.clicked.connect(self._preset_mid)

    # --- Obsługa klawiatury ---
    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()

        if key == Qt.Key_Space:
            self._toggle_play_pause()
            event.accept()
            return

        if key in (Qt.Key_Delete, Qt.Key_Backspace):
            if self.selected_partial_ids:
                self._delete_selected()
                event.accept()
                return

        if key == Qt.Key_V and not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
            self._set_tool_mode('pan')
            event.accept()
            return

        if key == Qt.Key_S and not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
            self._set_tool_mode('select')
            event.accept()
            return

        if self.selected_partial_ids and not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
            if key == Qt.Key_Up:
                self._shift_pitch(1.0)
                event.accept()
                return
            elif key == Qt.Key_Down:
                self._shift_pitch(-1.0)
                event.accept()
                return
            elif key == Qt.Key_Left:
                self._shift_time(-0.05)
                event.accept()
                return
            elif key == Qt.Key_Right:
                self._shift_time(0.05)
                event.accept()
                return

        super().keyPressEvent(event)

    def _handle_escape(self):
        if self.selected_partial_ids:
            self._deselect_all()
        else:
            self._stop_playback()

    def _set_tool_mode(self, mode: str):
        self.spear_vb.tool_mode = mode
        if mode == 'pan':
            self.btn_mode_pan.setChecked(True)
            self.status_bar.showMessage("Tryb: Nawigacja (przeciąganie przesuwa widok widma)", 2500)
        else:
            self.btn_mode_select.setChecked(True)
            self.status_bar.showMessage("Tryb: Zaznaczanie (przeciągnij, aby zaznaczyć prostokątem; kliknij pojedynczą linię)", 3000)

    # --- Historia operacji (Undo / Redo) ---
    def _save_undo_state(self, description: str):
        state = HistoryState(self.partials, self.selected_partial_ids, description)
        self.undo_stack.append(state)
        if len(self.undo_stack) > 50:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        self._update_undo_redo_buttons()

    def _undo(self):
        if not self.undo_stack:
            return

        current_state = HistoryState(self.partials, self.selected_partial_ids, "Przed cofnięciem")
        self.redo_stack.append(current_state)

        state = self.undo_stack.pop()
        self.partials = [p.clone() for p in state.partials]
        self.selected_partial_ids = set(state.selected_ids)
        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)

        self._update_selection_display()
        self._update_undo_redo_buttons()
        self.status_bar.showMessage(f"↩ Cofnięto: {state.description}", 3000)

    def _redo(self):
        if not self.redo_stack:
            return

        current_state = HistoryState(self.partials, self.selected_partial_ids, "Przed ponowieniem")
        self.undo_stack.append(current_state)

        state = self.redo_stack.pop()
        self.partials = [p.clone() for p in state.partials]
        self.selected_partial_ids = set(state.selected_ids)
        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)

        self._update_selection_display()
        self._update_undo_redo_buttons()
        self.status_bar.showMessage(f"↪ Ponowiono: {state.description}", 3000)

    def _update_undo_redo_buttons(self):
        can_undo = len(self.undo_stack) > 0
        can_redo = len(self.redo_stack) > 0
        self.btn_undo.setEnabled(can_undo)
        self.btn_redo.setEnabled(can_redo)

        if can_undo:
            self.btn_undo.setToolTip(f"Cofnij: {self.undo_stack[-1].description} (Ctrl+Z)")
        else:
            self.btn_undo.setToolTip("Cofnij (Ctrl+Z)")

        if can_redo:
            self.btn_redo.setToolTip(f"Ponów: {self.redo_stack[-1].description} (Ctrl+Y)")
        else:
            self.btn_redo.setToolTip("Ponów (Ctrl+Y)")

    # --- Zaznaczanie i odznaczanie składowych ---
    def _on_spec_box_selected(self, rect: QRectF, modifiers):
        if not self.partials:
            return

        t_min = min(rect.left(), rect.right())
        t_max = max(rect.left(), rect.right())
        f_min = min(rect.top(), rect.bottom())
        f_max = max(rect.top(), rect.bottom())

        is_add = bool(modifiers & (Qt.ShiftModifier | Qt.ControlModifier))
        new_selection = set()

        for p in self.partials:
            if p.intersects_box(t_min, t_max, f_min, f_max):
                new_selection.add(p.id)

        if is_add:
            self.selected_partial_ids.update(new_selection)
        else:
            self.selected_partial_ids = new_selection

        self._update_selection_display()

    def _on_spec_point_clicked(self, t: float, f: float, modifiers):
        if not self.partials:
            return

        nearest_p = None
        min_dist = 150.0  # Hz
        for p in self.partials:
            if p.times[0] <= t <= p.times[-1]:
                f_interp = np.interp(t, p.times, p.freqs)
                dist = abs(f - f_interp)
                if dist < min_dist:
                    min_dist = dist
                    nearest_p = p

        is_toggle = bool(modifiers & (Qt.ShiftModifier | Qt.ControlModifier))

        if nearest_p is not None:
            if is_toggle:
                if nearest_p.id in self.selected_partial_ids:
                    self.selected_partial_ids.remove(nearest_p.id)
                else:
                    self.selected_partial_ids.add(nearest_p.id)
            else:
                self.selected_partial_ids = {nearest_p.id}
        else:
            if not is_toggle:
                self.selected_partial_ids.clear()

        self._update_selection_display()

    def _select_all(self):
        if not self.partials:
            return
        self.selected_partial_ids = {p.id for p in self.partials}
        self._update_selection_display()
        self.status_bar.showMessage(f"Zaznaczono wszystkie składowe ({len(self.partials)})", 2500)

    def _deselect_all(self):
        self.selected_partial_ids.clear()
        self._update_selection_display()
        self.status_bar.showMessage("Odznaczono wszystkie składowe", 2000)

    def _invert_selection(self):
        if not self.partials:
            return
        all_ids = {p.id for p in self.partials}
        self.selected_partial_ids = all_ids - self.selected_partial_ids
        self._update_selection_display()
        self.status_bar.showMessage(f"Odwrócono wybór: zaznaczono {len(self.selected_partial_ids)} składowych", 2500)

    def _update_selection_display(self):
        unselected = []
        selected = []
        for p in self.partials:
            if p.id in self.selected_partial_ids:
                selected.append(p)
            else:
                unselected.append(p)

        xs_unsel, ys_unsel, _ = SinusoidalEngine.prepare_plot_data(unselected)
        self.partials_curve.setData(xs_unsel, ys_unsel)

        xs_sel, ys_sel, _ = SinusoidalEngine.prepare_plot_data(selected)
        self.selected_partials_curve.setData(xs_sel, ys_sel)

        total = len(self.partials)
        count = len(self.selected_partial_ids)

        if count > 0:
            self.lbl_partials_count.setText(
                f"| Składowe: <b>{total}</b> | <span style='color: #ffe000; font-weight: bold;'>Zaznaczono: {count}</span>"
            )
        else:
            self.lbl_partials_count.setText(f"| Składowe: <b>{total}</b>")

        has_sel = count > 0
        self.btn_delete_sel.setEnabled(has_sel)
        self.btn_invert_sel.setEnabled(total > 0)
        self.btn_select_all.setEnabled(total > 0)
        self.btn_deselect_all.setEnabled(has_sel)

        self.btn_pitch_down.setEnabled(has_sel)
        self.btn_pitch_up.setEnabled(has_sel)
        self.btn_octave_down.setEnabled(has_sel)
        self.btn_octave_up.setEnabled(has_sel)
        self.btn_inversion.setEnabled(has_sel)

        self.btn_time_left.setEnabled(has_sel)
        self.btn_time_right.setEnabled(has_sel)
        self.btn_time_stretch.setEnabled(has_sel)
        self.btn_time_reverse.setEnabled(has_sel)

        self.btn_gain_down.setEnabled(has_sel)
        self.btn_gain_up.setEnabled(has_sel)
        self.btn_gain_mute.setEnabled(has_sel)

        self.btn_save_proj.setEnabled(total > 0)
        self.btn_export_sdif.setEnabled(total > 0)
        self.btn_export_om_json.setEnabled(total > 0)
        self.btn_export_txt.setEnabled(total > 0)

    # --- Operacje przekształcania składowych ---
    def _delete_selected(self):
        if not self.selected_partial_ids:
            return
        count = len(self.selected_partial_ids)
        self._save_undo_state(f"Usunięcie {count} składowych")

        self.partials = [p for p in self.partials if p.id not in self.selected_partial_ids]
        self.selected_partial_ids.clear()
        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)

        self._update_selection_display()
        self.status_bar.showMessage(f"🗑 Usunięto {count} składowych. Pozostało: {len(self.partials)}", 3000)

    def _shift_pitch(self, semitones: float):
        if not self.selected_partial_ids:
            return
        sign = "+" if semitones > 0 else ""
        desc = f"Transpozycja {sign}{semitones:.0f} pt"
        self._save_undo_state(desc)

        for p in self.partials:
            if p.id in self.selected_partial_ids:
                p.shift_pitch_semitones(semitones)

        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)
        self._update_selection_display()
        self.status_bar.showMessage(f"Zastosowano: {desc} na {len(self.selected_partial_ids)} składowych", 3000)

    def _shift_time(self, dt: float):
        if not self.selected_partial_ids:
            return
        sign = "+" if dt > 0 else ""
        desc = f"Przesunięcie w czasie {sign}{dt*1000:.0f} ms"
        self._save_undo_state(desc)

        for p in self.partials:
            if p.id in self.selected_partial_ids:
                p.shift_time(dt)

        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)
        self._update_selection_display()
        self.status_bar.showMessage(f"Zastosowano: {desc} na {len(self.selected_partial_ids)} składowych", 3000)

    def _prompt_time_stretch(self):
        if not self.selected_partial_ids:
            QMessageBox.information(self, "Brak zaznaczenia", "Najpierw zaznacz składowe do rozciągnięcia czasu.")
            return

        dlg = TimeStretchDialog(self)
        if dlg.exec():
            factor = dlg.get_factor()
            self._time_stretch_selected(factor)

    def _time_stretch_selected(self, factor: float):
        if not self.selected_partial_ids:
            return

        desc = f"Rozciągnięcie czasu {factor:.2f}x"
        self._save_undo_state(desc)

        selected = [p for p in self.partials if p.id in self.selected_partial_ids]
        t0 = min(p.times[0] for p in selected)

        for p in selected:
            p.time_stretch(factor, t0)

        # Aktualizacja czasu trwania jeśli rozciągnięto poza obecny zakres
        max_t = max((p.times[-1] for p in self.partials), default=self.duration)
        if max_t > self.duration:
            self.duration = max_t

        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)
        self._update_selection_display()
        self.status_bar.showMessage(f"Zastosowano: {desc} na {len(selected)} składowych", 3000)

    def _time_reverse_selected(self):
        if not self.selected_partial_ids:
            QMessageBox.information(self, "Brak zaznaczenia", "Najpierw zaznacz składowe do odwrócenia w czasie.")
            return

        desc = "Odwrócenie w czasie"
        self._save_undo_state(desc)

        selected = [p for p in self.partials if p.id in self.selected_partial_ids]
        for p in selected:
            p.time_reverse()

        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)
        self._update_selection_display()
        self.status_bar.showMessage(f"Odwrócono w czasie {len(selected)} składowych", 3000)

    def _prompt_spectral_inversion(self):
        if not self.selected_partial_ids:
            QMessageBox.information(self, "Brak zaznaczenia", "Najpierw zaznacz składowe do inwersji widma.")
            return

        selected = [p for p in self.partials if p.id in self.selected_partial_ids]
        all_freqs = [f for p in selected for f in p.freqs]
        default_f = float(np.mean(all_freqs)) if all_freqs else 440.0

        dlg = SpectralInversionDialog(default_f=default_f, parent=self)
        if dlg.exec():
            f_axis, mode = dlg.get_settings()
            self._spectral_invert_selected(f_axis, mode)

    def _spectral_invert_selected(self, f_axis: float, mode: str):
        if not self.selected_partial_ids:
            return

        mode_desc = "logarytmiczna" if mode == 'log' else "liniowa"
        desc = f"Inwersja widma ({mode_desc}, oś={f_axis:.1f} Hz)"
        self._save_undo_state(desc)

        selected = [p for p in self.partials if p.id in self.selected_partial_ids]
        for p in selected:
            p.spectral_invert(f_axis, mode)

        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)
        self._update_selection_display()
        self.status_bar.showMessage(f"Zastosowano: {desc} na {len(selected)} składowych", 3000)

    def _apply_gain(self, db: float):
        if not self.selected_partial_ids:
            return

        if db <= -900.0:
            desc = "Wyciszenie (Mute)"
            self._save_undo_state(desc)
            for p in self.partials:
                if p.id in self.selected_partial_ids:
                    p.amps = [0.0 for _ in p.amps]
        else:
            sign = "+" if db > 0 else ""
            desc = f"Wzmocnienie {sign}{db:.0f} dB"
            self._save_undo_state(desc)
            for p in self.partials:
                if p.id in self.selected_partial_ids:
                    p.apply_gain_db(db)

        self.resynthesized_audio = None
        self.btn_save_resynth.setEnabled(False)
        self._update_selection_display()
        self.status_bar.showMessage(f"Zastosowano: {desc} na {len(self.selected_partial_ids)} składowych", 3000)

    # --- Zapis i odczyt projektów (.spearproj) ---
    def _save_project(self):
        if not self.partials:
            QMessageBox.information(self, "Brak danych", "Brak składowych do zapisania w projekcie.")
            return

        default_name = "projekt.spearproj"
        if self.file_path:
            base = os.path.splitext(os.path.basename(self.file_path))[0]
            default_name = f"{base}.spearproj"

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz projekt PartialsLab",
            os.path.join(os.getcwd(), default_name),
            "Projekty PartialsLab (*.spearproj);;Wszystkie pliki (*.*)"
        )
        if out_path:
            try:
                SinusoidalEngine.save_project(
                    filepath=out_path,
                    partials=self.partials,
                    audio_file_path=self.file_path,
                    sample_rate=self.sample_rate,
                    duration=self.duration,
                    params=None,
                    selected_ids=self.selected_partial_ids
                )
                QMessageBox.information(self, "Zapisano projekt", f"Projekt został pomyślnie zapisany:\n{out_path}")
                self.status_bar.showMessage(f"Zapisano projekt: {os.path.basename(out_path)}", 4000)
            except Exception as e:
                QMessageBox.critical(self, "Błąd zapisu projektu", f"Nie udało się zapisać projektu:\n{e}")

    def _load_project(self):
        in_path, _ = QFileDialog.getOpenFileName(
            self,
            "Wczytaj projekt PartialsLab",
            os.getcwd(),
            "Projekty PartialsLab (*.spearproj);;Wszystkie pliki (*.*)"
        )
        if in_path:
            try:
                self._stop_playback()
                data = SinusoidalEngine.load_project(in_path)

                self.partials = data['loaded_partials']
                self.selected_partial_ids = set(data.get('selected_ids', []))
                self.sample_rate = int(data.get('sample_rate', 44100))
                self.duration = float(data.get('duration', 0.0))
                self.resynthesized_audio = None
                self.undo_stack.clear()
                self.redo_stack.clear()
                self._update_undo_redo_buttons()

                audio_file = data.get('audio_file')
                if audio_file and os.path.exists(audio_file):
                    self.file_path = audio_file
                    audio_data, sr = sf.read(audio_file, dtype='float32')
                    self.raw_audio_data = audio_data
                    if audio_data.ndim > 1:
                        self.audio_data = np.mean(audio_data, axis=1)
                    else:
                        self.audio_data = audio_data
                    self._plot_waveform()
                    self._recalculate_spectrogram()
                else:
                    self.file_path = in_path
                    self.raw_audio_data = None
                    self.audio_data = None

                proj_name = os.path.basename(in_path)
                self.lbl_info.setText(
                    f"Projekt: <b>{proj_name}</b> | Długość: <b>{self.duration:.2f} s</b> | "
                    f"Składowe: <b>{len(self.partials)}</b>"
                )

                self.btn_play_orig.setEnabled(self.raw_audio_data is not None)
                self.btn_play_resynth.setEnabled(len(self.partials) > 0)
                self.btn_save_resynth.setEnabled(False)
                self.btn_rewind.setEnabled(True)

                self._update_track_pen()
                self._update_selection_display()
                self._reset_view()

                self.status_bar.showMessage(f"Wczytano projekt {proj_name} ({len(self.partials)} składowych)", 4000)

            except Exception as e:
                QMessageBox.critical(self, "Błąd wczytywania projektu", f"Nie udało się wczytać projektu:\n{e}")

    # --- Eksport do formatu SDIF dla OpenMusic ---
    def _export_sdif(self):
        if not self.partials:
            QMessageBox.information(self, "Brak składowych", "Brak składowych do wyeksportowania do SDIF.")
            return

        to_export = self.partials
        count_sel = len(self.selected_partial_ids)

        if count_sel > 0:
            reply = QMessageBox.question(
                self,
                "Eksport SDIF dla OpenMusic",
                f"Zaznaczono {count_sel} składowych (z łącznej liczby {len(self.partials)}).\n\n"
                f"Czy wyeksportować TYLKO zaznaczone składowe?\n\n"
                f"[Tak] = Tylko zaznaczone ({count_sel})\n"
                f"[Nie] = Wszystkie ({len(self.partials)})",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes
            )
            if reply == QMessageBox.Cancel:
                return
            elif reply == QMessageBox.Yes:
                to_export = [p for p in self.partials if p.id in self.selected_partial_ids]
            else:
                to_export = self.partials

        default_name = "składowe.sdif"
        if self.file_path:
            base = os.path.splitext(os.path.basename(self.file_path))[0]
            default_name = f"{base}.sdif"

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Eksportuj do formatu IRCAM SDIF (OpenMusic)",
            os.path.join(os.getcwd(), default_name),
            "Pliki SDIF (*.sdif);;Wszystkie pliki (*.*)"
        )
        if out_path:
            try:
                frames = SinusoidalEngine.export_sdif(to_export, out_path, self.sample_rate)
                QMessageBox.information(
                    self,
                    "Eksport SDIF zakończony",
                    f"Pomyślnie wyeksportowano plik SDIF do OpenMusic:\n{out_path}\n\n"
                    f"Zapisano {frames} ramek 1TRC dla {len(to_export)} składowych."
                )
                self.status_bar.showMessage(f"Wyeksportowano SDIF: {os.path.basename(out_path)} ({frames} ramek)", 5000)
            except Exception as e:
                QMessageBox.critical(self, "Błąd eksportu SDIF", f"Nie udało się wyeksportować SDIF:\n{e}")

    def _export_openmusic_json(self):
        if not self.partials:
            QMessageBox.information(self, "Brak składowych", "Brak składowych do wyeksportowania.")
            return

        to_export = self.partials
        if self.selected_partial_ids:
            reply = QMessageBox.question(
                self,
                "Eksport JSON dla OpenMusic",
                f"Zaznaczono {len(self.selected_partial_ids)} składowych. Wyeksportować TYLKO zaznaczone?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Cancel:
                return
            if reply == QMessageBox.Yes:
                to_export = [p for p in self.partials if p.id in self.selected_partial_ids]

        default_name = "skladowe_om.json"
        if self.file_path:
            base = os.path.splitext(os.path.basename(self.file_path))[0]
            default_name = f"{base}_om.json"

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Eksportuj składowe do JSON (OpenMusic)",
            os.path.join(os.getcwd(), default_name),
            "Pliki JSON (*.json);;Wszystkie pliki (*.*)",
        )
        if out_path:
            try:
                cnt = SinusoidalEngine.export_openmusic_json(to_export, out_path, self.sample_rate)
                QMessageBox.information(
                    self,
                    "Eksport zakończony",
                    f"Zapisano {cnt} składowych do pliku:\n{out_path}",
                )
                self.status_bar.showMessage(f"Wyeksportowano JSON: {os.path.basename(out_path)}", 4000)
            except Exception as e:
                QMessageBox.critical(self, "Błąd eksportu JSON", f"Nie udało się wyeksportować pliku:\n{e}")

    def _export_txt(self):
        if not self.partials:
            QMessageBox.information(self, "Brak składowych", "Brak składowych do wyeksportowania.")
            return

        to_export = self.partials
        if self.selected_partial_ids:
            reply = QMessageBox.question(
                self,
                "Eksport TXT dla OpenMusic",
                f"Zaznaczono {len(self.selected_partial_ids)} składowych. Wyeksportować TYLKO zaznaczone?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Cancel:
                return
            if reply == QMessageBox.Yes:
                to_export = [p for p in self.partials if p.id in self.selected_partial_ids]

        default_name = "skladowe.txt"
        if self.file_path:
            base = os.path.splitext(os.path.basename(self.file_path))[0]
            default_name = f"{base}.txt"

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Eksportuj składowe do pliku tekstowego (.txt)",
            os.path.join(os.getcwd(), default_name),
            "Pliki tekstowe (*.txt);;Wszystkie pliki (*.*)",
        )
        if out_path:
            try:
                pts = SinusoidalEngine.export_txt(to_export, out_path, self.sample_rate)
                QMessageBox.information(
                    self,
                    "Eksport TXT zakończony",
                    f"Zapisano {len(to_export)} składowych ({pts} punktów) do pliku:\n{out_path}",
                )
                self.status_bar.showMessage(f"Wyeksportowano TXT: {os.path.basename(out_path)}", 4000)
            except Exception as e:
                QMessageBox.critical(self, "Błąd eksportu TXT", f"Nie udało się wyeksportować pliku:\n{e}")

    # --- Zarządzanie widokiem ---
    def _apply_colormap(self, cmap_name: str):
        try:
            cmap = pg.colormap.get(cmap_name)
            self.hist_lut.gradient.setColorMap(cmap)
        except Exception as e:
            print(f"Błąd colormapy: {e}")

    def _get_selected_track_pen(self) -> pg.QtGui.QPen:
        color_idx = self.combo_track_color.currentIndex()
        colors = ['#00ffff', '#ffc800', '#39ff14', '#ff3366', '#ffffff']
        color = colors[color_idx] if color_idx < len(colors) else '#00ffff'

        width_text = self.combo_track_width.currentText().replace(' px', '')
        try:
            width = float(width_text)
        except ValueError:
            width = 1.5

        return pg.mkPen(color=color, width=width)

    def _update_track_pen(self):
        pen = self._get_selected_track_pen()
        self.partials_curve.setPen(pen)

    def _update_view_mode(self):
        mode = self.combo_view_mode.currentText()
        if mode == "Ścieżki + Spektrogram":
            self.img_item.setVisible(True)
            self.partials_curve.setVisible(True)
            self.selected_partials_curve.setVisible(True)
            self.hist_lut.setVisible(True)
        elif mode == "Tylko ścieżki":
            self.img_item.setVisible(False)
            self.partials_curve.setVisible(True)
            self.selected_partials_curve.setVisible(True)
            self.hist_lut.setVisible(False)
        elif mode == "Tylko spektrogram":
            self.img_item.setVisible(True)
            self.partials_curve.setVisible(False)
            self.selected_partials_curve.setVisible(False)
            self.hist_lut.setVisible(True)

    # --- Wczytywanie plików WAV ---
    def _open_file_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz plik WAV",
            os.getcwd(),
            "Pliki audio (*.wav *.flac *.ogg *.aiff);;Wszystkie pliki (*.*)"
        )
        if file_path:
            self.load_audio_file(file_path)

    def _load_sample(self):
        sample_path = os.path.join(os.getcwd(), "sample.wav")
        if not os.path.exists(sample_path):
            from generate_sample import create_sample_wav
            create_sample_wav(sample_path)
        self.load_audio_file(sample_path)

    def load_audio_file(self, path: str):
        self._stop_playback()
        self.status_bar.showMessage(f"Wczytywanie pliku: {os.path.basename(path)}...")
        QApplication.processEvents()

        try:
            data, sr = sf.read(path, dtype='float32')
            self.raw_audio_data = data
            self.sample_rate = sr
            self.file_path = path
            self.resynthesized_audio = None
            self.last_played_type = 'original'

            if data.ndim > 1:
                self.audio_data = np.mean(data, axis=1)
                channels_str = f"{data.shape[1]} kanały"
            else:
                self.audio_data = data
                channels_str = "Mono"

            self.duration = len(self.audio_data) / self.sample_rate

            file_name = os.path.basename(path)
            self.lbl_info.setText(
                f"Plik: <b>{file_name}</b> | Długość: <b>{self.duration:.2f} s</b> | "
                f"Próbkowanie: <b>{self.sample_rate} Hz</b> | <b>{channels_str}</b>"
            )

            self.selected_partial_ids.clear()
            self.undo_stack.clear()
            self.redo_stack.clear()
            self._update_undo_redo_buttons()

            self._plot_waveform()
            self._recalculate_spectrogram()

            self._reset_view()
            self._set_cursor_position(0.0)

            self.btn_analyze.setEnabled(True)
            self.btn_play_orig.setEnabled(True)
            self.btn_rewind.setEnabled(True)
            self.btn_play_resynth.setEnabled(False)
            self.btn_save_resynth.setEnabled(False)

            self._run_sinusoidal_analysis()

        except Exception as e:
            QMessageBox.critical(self, "Błąd wczytywania", f"Nie udało się wczytać pliku:\n{str(e)}")
            self.status_bar.showMessage("Błąd wczytywania pliku.")

    def _plot_waveform(self):
        if self.audio_data is None:
            return

        max_points = 100000
        n_samples = len(self.audio_data)
        if n_samples > max_points:
            step = n_samples // max_points
            data_subsampled = self.audio_data[::step]
            time_axis = np.linspace(0, self.duration, len(data_subsampled))
        else:
            data_subsampled = self.audio_data
            time_axis = np.linspace(0, self.duration, n_samples)

        self.waveform_curve.setData(time_axis, data_subsampled)
        self.waveform_widget.setXRange(0, self.duration, padding=0.01)
        self.waveform_widget.setYRange(-1.05, 1.05, padding=0.01)

    def _recalculate_spectrogram(self):
        if self.audio_data is None:
            return

        nperseg = int(self.combo_fft.currentText())
        noverlap = int(nperseg * 0.75)

        frequencies, times, sxx = scipy.signal.spectrogram(
            self.audio_data,
            fs=self.sample_rate,
            window='hann',
            nperseg=nperseg,
            noverlap=noverlap,
            scaling='spectrum',
            mode='magnitude'
        )

        eps = 1e-10
        spectrogram_db = 20.0 * np.log10(np.maximum(sxx, eps))

        self.spectrogram_db = spectrogram_db
        self.frequencies = frequencies
        self.times = times

        img_data = spectrogram_db.T
        self.img_item.setImage(img_data, autoLevels=False)

        t_min = float(times[0])
        t_max = float(times[-1])
        f_min = float(frequencies[0])
        f_max = float(frequencies[-1])
        self.img_item.setRect(QRectF(t_min, f_min, t_max - t_min, f_max - f_min))

        p_low = np.percentile(spectrogram_db, 5)
        p_high = np.percentile(spectrogram_db, 99.8)
        self.hist_lut.setLevels(min=p_low, max=p_high)# --- Analiza sinusoidalna (MQ) ---
    def _run_sinusoidal_analysis(self):
        if self.audio_data is None:
            return

        thresh_str = self.combo_threshold.currentText().replace(' dB', '')
        threshold_db = float(thresh_str)

        min_len_str = self.combo_min_len.currentText().replace(' ramki', '').replace(' ramek', '')
        min_length = int(min_len_str)

        fft_size = int(self.combo_fft.currentText())

        params = SinusoidalParams(
            frame_size=fft_size,
            hop_size=fft_size // 4,
            threshold_db=threshold_db,
            min_length_frames=min_length,
            max_freq=self.sample_rate / 2.0
        )

        self.resynthesized_audio = None
        self.selected_partial_ids.clear()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._update_undo_redo_buttons()

        self.btn_play_resynth.setEnabled(False)
        self.btn_save_resynth.setEnabled(False)

        self.btn_analyze.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.status_bar.showMessage("Analiza sinusoidalna (McAulay-Quatieri)...")

        self.analysis_worker = AnalysisWorker(self.audio_data, self.sample_rate, params)
        self.analysis_worker.progress.connect(self._on_worker_progress)
        self.analysis_worker.finished.connect(self._on_analysis_finished)
        self.analysis_worker.error.connect(self._on_worker_error)
        self.analysis_worker.start()

    def _on_worker_progress(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        self.status_bar.showMessage(msg)

    def _on_analysis_finished(self, partials: List[Partial]):
        self.progress_bar.setVisible(False)
        self.btn_analyze.setEnabled(True)
        self.partials = partials

        n_partials = len(partials)
        self.status_bar.showMessage(f"Zakończono analizę sinusoidalną. Wykryto {n_partials} składowych.", 5000)

        self._update_track_pen()
        self._update_selection_display()
        self._update_view_mode()

        if n_partials > 0:
            self.btn_play_resynth.setEnabled(True)

    def _on_worker_error(self, err_msg: str):
        self.progress_bar.setVisible(False)
        self.btn_analyze.setEnabled(True)
        QMessageBox.critical(self, "Błąd", f"Wystąpił błąd:\n{err_msg}")
        self.status_bar.showMessage("Błąd operacji.")

    # --- Sterowanie Zoom X i Zoom Y ---
    def _slider_to_zoom(self, val: int) -> float:
        ratio = val / 1000.0
        return float(10.0 ** (ratio * self.LOG_MAX_ZOOM))

    def _zoom_to_slider(self, zoom: float) -> int:
        zoom = max(1.0, min(50.0, float(zoom)))
        ratio = np.log10(zoom) / self.LOG_MAX_ZOOM
        return int(round(ratio * 1000.0))

    def _on_slider_zoom_x_changed(self, val: int):
        if self._is_syncing_from_view or self.duration <= 0:
            return
        self._is_programmatic_zoom = True
        try:
            zoom_x = self._slider_to_zoom(val)
            self.lbl_zoom_x_val.setText(f"{zoom_x:.1f}x")
            self._apply_zoom_x(zoom_x)
        finally:
            self._is_programmatic_zoom = False

    def _on_slider_zoom_y_changed(self, val: int):
        if self._is_syncing_from_view or self.sample_rate <= 0:
            return
        self._is_programmatic_zoom = True
        try:
            zoom_y = self._slider_to_zoom(val)
            self.lbl_zoom_y_val.setText(f"{zoom_y:.1f}x")
            self._apply_zoom_y(zoom_y)
        finally:
            self._is_programmatic_zoom = False

    def _apply_zoom_x(self, zoom_x: float):
        if self.duration <= 0:
            return
        zoom_x = max(1.0, min(50.0, float(zoom_x)))
        target_span = self.duration / zoom_x

        (curr_x0, curr_x1), _ = self.spec_plot.vb.viewRange()
        center_x = (curr_x0 + curr_x1) / 2.0

        x0 = center_x - target_span / 2.0
        x1 = center_x + target_span / 2.0

        if x0 < 0:
            x1 = min(self.duration, x1 - x0)
            x0 = 0.0
        elif x1 > self.duration:
            x0 = max(0.0, x0 - (x1 - self.duration))
            x1 = self.duration

        self.spec_plot.vb.setXRange(x0, x1, padding=0)

    def _apply_zoom_y(self, zoom_y: float):
        if self.sample_rate <= 0:
            return
        zoom_y = max(1.0, min(50.0, float(zoom_y)))
        max_freq = self.sample_rate / 2.0
        target_span = max_freq / zoom_y

        _, (curr_y0, curr_y1) = self.spec_plot.vb.viewRange()
        center_y = (curr_y0 + curr_y1) / 2.0

        if curr_y0 <= 30.0:
            y0 = 0.0
            y1 = min(max_freq, target_span)
        else:
            y0 = center_y - target_span / 2.0
            y1 = center_y + target_span / 2.0
            if y0 < 0:
                y1 = min(max_freq, y1 - y0)
                y0 = 0.0
            elif y1 > max_freq:
                y0 = max(0.0, y0 - (y1 - max_freq))
                y1 = max_freq

        self.spec_plot.vb.setYRange(y0, y1, padding=0)

    def _zoom_x_in(self):
        curr_val = self.slider_zoom_x.value()
        self.slider_zoom_x.setValue(min(1000, curr_val + 70))

    def _zoom_x_out(self):
        curr_val = self.slider_zoom_x.value()
        self.slider_zoom_x.setValue(max(0, curr_val - 70))

    def _zoom_y_in(self):
        curr_val = self.slider_zoom_y.value()
        self.slider_zoom_y.setValue(min(1000, curr_val + 70))

    def _zoom_y_out(self):
        curr_val = self.slider_zoom_y.value()
        self.slider_zoom_y.setValue(max(0, curr_val - 70))

    def _reset_view(self):
        if self.duration <= 0:
            return
        self._is_programmatic_zoom = True
        try:
            self.spec_plot.vb.setXRange(0, self.duration, padding=0.01)
            self.spec_plot.vb.setYRange(0, self.sample_rate / 2.0, padding=0.01)
            self.waveform_widget.setYRange(-1.05, 1.05, padding=0.01)
            self.slider_zoom_x.setValue(0)
            self.slider_zoom_y.setValue(0)
            self.lbl_zoom_x_val.setText("1.0x")
            self.lbl_zoom_y_val.setText("1.0x")
            self.lbl_view_ranges.setText(f"Widok: 0.00s – {self.duration:.2f}s | 0 – {int(self.sample_rate/2)} Hz")
            self.status_bar.showMessage("Widok zresetowany do 100% (pełny czas i pasmo)", 2500)
        finally:
            self._is_programmatic_zoom = False

    def _preset_bass(self):
        if self.sample_rate <= 0:
            return
        self._is_programmatic_zoom = True
        try:
            max_freq = self.sample_rate / 2.0
            target_f = min(2000.0, max_freq)
            self.spec_plot.vb.setYRange(0, target_f, padding=0.01)
            zoom_y = max_freq / target_f
            self.slider_zoom_y.setValue(self._zoom_to_slider(zoom_y))
            self.lbl_zoom_y_val.setText(f"{zoom_y:.1f}x")
            self.status_bar.showMessage("Preset: Skupienie na pasmie basowym (0 - 2000 Hz)", 2500)
        finally:
            self._is_programmatic_zoom = False

    def _preset_mid(self):
        if self.sample_rate <= 0:
            return
        self._is_programmatic_zoom = True
        try:
            max_freq = self.sample_rate / 2.0
            target_f = min(6000.0, max_freq)
            self.spec_plot.vb.setYRange(0, target_f, padding=0.01)
            zoom_y = max_freq / target_f
            self.slider_zoom_y.setValue(self._zoom_to_slider(zoom_y))
            self.lbl_zoom_y_val.setText(f"{zoom_y:.1f}x")
            self.status_bar.showMessage("Preset: Skupienie na środkowym paśmie i alikwotach (0 - 6000 Hz)", 2500)
        finally:
            self._is_programmatic_zoom = False

    def _on_view_range_changed(self, vb, range_box):
        if self._is_programmatic_zoom or self.duration <= 0:
            return

        self._is_syncing_from_view = True
        try:
            (x_min, x_max), (y_min, y_max) = range_box
            span_x = max(1e-4, x_max - x_min)
            span_y = max(1e-2, y_max - y_min)

            zoom_x = max(1.0, min(50.0, self.duration / span_x))
            max_freq = self.sample_rate / 2.0
            zoom_y = max(1.0, min(50.0, max_freq / span_y))

            slider_x_val = self._zoom_to_slider(zoom_x)
            slider_y_val = self._zoom_to_slider(zoom_y)

            self.slider_zoom_x.setValue(slider_x_val)
            self.slider_zoom_y.setValue(slider_y_val)

            self.lbl_zoom_x_val.setText(f"{zoom_x:.1f}x")
            self.lbl_zoom_y_val.setText(f"{zoom_y:.1f}x")

            self.lbl_view_ranges.setText(
                f"Widok: <b>{max(0.0, x_min):.2f}s – {min(self.duration, x_max):.2f}s</b> | "
                f"<b>{max(0, int(y_min))} – {min(int(max_freq), int(y_max))} Hz</b>"
            )
        finally:
            self._is_syncing_from_view = False

    # --- Kliknięcie na wykresie – przesuwanie kursora (Seek) ---
    def _on_waveform_clicked(self, event):
        if self.duration <= 0:
            return
        if event.button() == Qt.LeftButton:
            pos = event.scenePos()
            vb = self.waveform_widget.plotItem.vb
            if vb.sceneBoundingRect().contains(pos):
                view_point = vb.mapSceneToView(pos)
                t = float(view_point.x())
                self._seek_to_time(t)

    def _on_spec_clicked(self, event):
        if self.spear_vb.tool_mode != 'pan' or self.duration <= 0:
            return
        if event.button() == Qt.LeftButton:
            pos = event.scenePos()
            vb = self.spec_plot.vb
            if vb.sceneBoundingRect().contains(pos):
                view_point = vb.mapSceneToView(pos)
                t = float(view_point.x())
                self._seek_to_time(t)

    def _seek_to_time(self, t: float):
        t = max(0.0, min(self.duration, float(t)))
        self._set_cursor_position(t)

        if self.is_playing:
            audio_to_play = self.resynthesized_audio if self.current_playback_type == 'resynthesis' else self.raw_audio_data
            if audio_to_play is not None:
                start_sample = int(t * self.sample_rate)
                audio_slice = audio_to_play[start_sample:]
                try:
                    sd.stop()
                    sd.play(audio_slice, self.sample_rate)
                    self.play_start_audio_time = t
                    self.play_start_wall_time = time.time()
                except Exception as e:
                    print(f"Błąd zmiany pozycji odtwarzania: {e}")

    def _rewind_to_start(self):
        if self.duration <= 0:
            return
        self._seek_to_time(0.0)
        self.status_bar.showMessage("Przewinięto do początku (0.00 s)", 2000)

    def _toggle_play_pause(self):
        if self.audio_data is None and not self.partials:
            return

        if self.is_playing:
            self._pause_playback()
        else:
            if self.last_played_type == 'resynthesis' and (self.resynthesized_audio is not None or self.partials):
                self._play_resynthesis()
            elif self.raw_audio_data is not None:
                self._play_original()
            elif self.partials:
                self._play_resynthesis()

    def _play_original(self):
        if self.raw_audio_data is None:
            return

        self.last_played_type = 'original'
        if self.is_playing and self.current_playback_type == 'original':
            self._pause_playback()
            return

        self._start_playback(self.raw_audio_data, 'original')

    def _play_resynthesis(self):
        if not self.partials:
            QMessageBox.information(self, "Brak składowych", "Brak wykrytych składowych do resyntezy.")
            return

        self.last_played_type = 'resynthesis'
        if self.is_playing and self.current_playback_type == 'resynthesis':
            self._pause_playback()
            return

        if self.resynthesized_audio is not None:
            self._start_playback(self.resynthesized_audio, 'resynthesis')
            return

        self.pending_play_resynth = True
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.status_bar.showMessage(f"Generowanie resyntezy dla {len(self.partials)} składowych...")
        self.btn_play_resynth.setEnabled(False)

        total_samples = int(self.duration * self.sample_rate) if self.duration > 0 else (len(self.audio_data) if self.audio_data is not None else 44100)

        self.resynth_worker = ResynthesisWorker(
            partials=self.partials,
            fs=self.sample_rate,
            total_samples=total_samples
        )
        self.resynth_worker.progress.connect(self._on_worker_progress)
        self.resynth_worker.finished.connect(self._on_resynthesis_finished)
        self.resynth_worker.error.connect(self._on_worker_error)
        self.resynth_worker.start()

    def _on_resynthesis_finished(self, synth: np.ndarray):
        self.progress_bar.setVisible(False)
        self.resynthesized_audio = synth
        self.btn_play_resynth.setEnabled(True)
        self.btn_save_resynth.setEnabled(True)
        self.status_bar.showMessage("Resynteza gotowa do odsłuchu.", 4000)

        if self.pending_play_resynth:
            self.pending_play_resynth = False
            self._start_playback(self.resynthesized_audio, 'resynthesis')

    def _start_playback(self, audio_to_play: np.ndarray, play_type: str):
        self._stop_playback(reset_cursor=False)

        current_cursor_pos = self.waveform_cursor.value()
        if current_cursor_pos >= self.duration - 0.05:
            current_cursor_pos = 0.0

        start_sample = int(current_cursor_pos * self.sample_rate)
        audio_slice = audio_to_play[start_sample:]

        try:
            sd.stop()
            sd.play(audio_slice, self.sample_rate)
            self.is_playing = True
            self.current_playback_type = play_type
            self.play_start_audio_time = current_cursor_pos
            self.play_start_wall_time = time.time()
            self.play_timer.start()

            self.btn_stop.setEnabled(True)
            self.btn_rewind.setEnabled(True)
            if play_type == 'original':
                self.btn_play_orig.setText("⏸ Pauza [Spacja]")
                self.btn_play_resynth.setText("🔊 Resynteza")
                self.status_bar.showMessage("Odtwarzanie oryginału... [Spacja = Pauza, Home/Enter = Do początku]")
            else:
                self.btn_play_resynth.setText("⏸ Pauza [Spacja]")
                self.btn_play_orig.setText("▶ Oryginał")
                self.status_bar.showMessage(f"Odtwarzanie resyntezy ({len(self.partials)} składowych)... [Spacja = Pauza]")

        except Exception as e:
            QMessageBox.warning(self, "Błąd audio", f"Nie udało się uruchomić odtwarzacza:\n{e}")

    def _pause_playback(self):
        sd.stop()
        self.is_playing = False
        self.play_timer.stop()
        if self.last_played_type == 'original':
            self.btn_play_orig.setText("▶ Wznów [Spacja]")
            self.btn_play_resynth.setText("🔊 Resynteza")
        else:
            self.btn_play_resynth.setText("🔊 Wznów [Spacja]")
            self.btn_play_orig.setText("▶ Oryginał")
        self.status_bar.showMessage("Odtwarzanie wstrzymane. Naciśnij Spację, aby wznowić.")

    def _stop_playback(self, reset_cursor: bool = True):
        sd.stop()
        self.is_playing = False
        self.current_playback_type = None
        self.play_timer.stop()
        self.btn_play_orig.setText("▶ Oryginał")
        self.btn_play_resynth.setText("🔊 Resynteza")
        if reset_cursor:
            self._set_cursor_position(0.0)
            self.status_bar.showMessage("Odtwarzanie zatrzymane.")

    def _update_playback_cursor(self):
        if not self.is_playing:
            return

        elapsed = time.time() - self.play_start_wall_time
        curr_time = self.play_start_audio_time + elapsed

        if curr_time >= self.duration:
            self._stop_playback(reset_cursor=True)
        else:
            self._set_cursor_position(curr_time)

    def _set_cursor_position(self, t: float):
        self.waveform_cursor.setValue(t)
        self.spec_cursor.setValue(t)

    def _save_resynthesis_to_wav(self):
        if self.resynthesized_audio is None:
            QMessageBox.information(self, "Brak resyntezy", "Najpierw wygeneruj resyntezę.")
            return

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz zsyntetyzowany plik WAV",
            os.path.join(os.getcwd(), "resynthesis_output.wav"),
            "Pliki WAV (*.wav)"
        )
        if out_path:
            try:
                sf.write(out_path, self.resynthesized_audio, self.sample_rate)
                QMessageBox.information(self, "Zapisano", f"Pomyślnie zapisano plik:\n{out_path}")
            except Exception as e:
                QMessageBox.critical(self, "Błąd zapisu", f"Nie udało się zapisać pliku:\n{e}")

    # --- Inspekcja kursora myszy ---
    def _on_mouse_moved(self, pos):
        if self.duration <= 0:
            return

        mouse_point = self.spec_plot.vb.mapSceneToView(pos)
        t = mouse_point.x()
        f = mouse_point.y()

        if 0 <= t <= self.duration and 0 <= f <= (self.sample_rate / 2.0):
            nearest_p = None
            min_dist = 120.0  # Hz
            f_at_t = 0.0

            if self.partials:
                for p in self.partials:
                    if p.times[0] <= t <= p.times[-1]:
                        freq_interp = np.interp(t, p.times, p.freqs)
                        dist = abs(f - freq_interp)
                        if dist < min_dist:
                            min_dist = dist
                            nearest_p = p
                            f_at_t = freq_interp

            if nearest_p is not None:
                amp_db = 20.0 * np.log10(max(nearest_p.max_amplitude, 1e-6))
                sel_status = " [ZAZNACZONA]" if nearest_p.id in self.selected_partial_ids else ""
                self.lbl_coords.setText(
                    f"🎯 <b>Składowa #{nearest_p.id}{sel_status}</b>: f = {f_at_t:.1f} Hz | "
                    f"A_max = {amp_db:.1f} dB | Czas: {nearest_p.times[0]:.2f}s - {nearest_p.times[-1]:.2f}s "
                    f"(trwanie: {nearest_p.duration:.2f}s)"
                )
            else:
                self.lbl_coords.setText(f"Czas: {t:.3f} s | Częstotliwość: {f:.1f} Hz")
        else:
            self.lbl_coords.setText("Czas: - | Częstotliwość: -")

    def closeEvent(self, event):
        self._stop_playback()
        if self.analysis_worker and self.analysis_worker.isRunning():
            self.analysis_worker.cancel()
            self.analysis_worker.wait(500)
        if self.resynth_worker and self.resynth_worker.isRunning():
            self.resynth_worker.cancel()
            self.resynth_worker.wait(500)
        event.accept()


    def _partial_duration_sec(self, partial) -> float:
        times = getattr(partial, "times", None)
        if times is None or len(times) < 2:
            return 0.0
        return max(0.0, float(times[-1]) - float(times[0]))

    def _partial_db(self, partial, mode: str = "peak") -> float:
        amps = getattr(partial, "amps", None)
        if amps is None or len(amps) == 0:
            return -200.0
        arr = np.asarray(amps, dtype=np.float64)
        arr = arr[np.isfinite(arr) & (arr > 0.0)]
        if arr.size == 0:
            return -200.0
        if mode == "rms":
            val = float(np.sqrt(np.mean(arr ** 2)))
        else:
            val = float(np.max(arr))
        if val <= 1e-12:
            return -240.0
        return 20.0 * float(np.log10(val))

    def _apply_partial_selection(self, indices) -> None:
        partials = getattr(self, "partials", None) or []
        idx_set = set(indices)
        selected_ids = {
            partials[i].id
            for i in idx_set
            if 0 <= i < len(partials) and getattr(partials[i], "id", None) is not None
        }
        self.selected_partial_ids = selected_ids

        if hasattr(self, "_save_history"):
            try:
                self._save_history(tr_text("Zaznaczenie składowych"))
            except TypeError:
                pass
        elif hasattr(self, "_push_undo"):
            try:
                self._push_undo()
            except TypeError:
                pass

        if hasattr(self, "_update_selection_display"):
            self._update_selection_display()

        if hasattr(self, "status_bar") and self.status_bar is not None:
            self.status_bar.showMessage(
                f"{tr_text('Zaznaczono składowe')}: {len(self.selected_partial_ids)}",
                2500,
            )
    def _refresh_language_ui(self) -> None:
        from PySide6.QtWidgets import QComboBox
        lang = get_language()
        if not hasattr(self, "_i18n_originals"):
            self._i18n_originals = {}
        wtitle = self.windowTitle()
        if wtitle:
            tkey = ("win_title", id(self))
            if tkey not in self._i18n_originals:
                self._i18n_originals[tkey] = wtitle
            orig_t = self._i18n_originals[tkey]
            tr_wt = tr_text(orig_t, lang)
            if tr_wt == orig_t and wtitle != orig_t:
                tr_wt = tr_text(wtitle, lang)
            if tr_wt != wtitle:
                self.setWindowTitle(tr_wt)
        for lbl in self.findChildren(QLabel):
            cur = lbl.text()
            if not cur:
                continue
            key = ("lbl_txt", id(lbl))
            if key not in self._i18n_originals:
                self._i18n_originals[key] = cur
            orig = self._i18n_originals[key]
            translated = tr_text(orig, lang)
            if translated == orig and cur != orig:
                translated = tr_text(cur, lang)
            if translated != cur:
                lbl.setText(translated)
        for btn in self.findChildren(QPushButton):
            if btn is getattr(self, "btn_toggle_lang", None):
                continue
            cur = btn.text()
            if cur:
                key = ("btn_txt", id(btn))
                if key not in self._i18n_originals:
                    self._i18n_originals[key] = cur
                orig = self._i18n_originals[key]
                translated = tr_text(orig, lang)
                if translated == orig and cur != orig:
                    translated = tr_text(cur, lang)
                if translated != cur:
                    btn.setText(translated)
        for cb in self.findChildren(QComboBox):
            for i in range(cb.count()):
                it = cb.itemText(i)
                if not it:
                    continue
                ckey = ("cb_item", id(cb), i)
                if ckey not in self._i18n_originals:
                    self._i18n_originals[ckey] = it
                orig_i = self._i18n_originals[ckey]
                tr_i = tr_text(orig_i, lang)
                if tr_i == orig_i and it != orig_i:
                    tr_i = tr_text(it, lang)
                if tr_i != it:
                    cb.setItemText(i, tr_i)
        for w in self.findChildren(QWidget):
            if w is getattr(self, "btn_toggle_lang", None):
                continue
            tip = w.toolTip()
            if tip:
                tkey = ("tip", id(w))
                if tkey not in self._i18n_originals:
                    self._i18n_originals[tkey] = tip
                ot = self._i18n_originals[tkey]
                tr_tip = tr_text(ot, lang)
                if tr_tip == ot and tip != ot:
                    tr_tip = tr_text(tip, lang)
                if tr_tip != tip:
                    w.setToolTip(tr_tip)
        if hasattr(self, "lbl_coords") and self.lbl_coords is not None:
            self.lbl_coords.setText(tr_text("Czas: - | Częstotliwość: -", lang))
        if hasattr(self, "waveform_widget") and self.waveform_widget is not None:
            try:
                self.waveform_widget.setTitle(tr_text("Przebieg fali dźwiękowej (Waveform) – Kliknij, aby przesunąć kursor", lang))
                self.waveform_widget.setLabel("bottom", tr_text("Czas (ms)", lang))
                self.waveform_widget.setLabel("left", tr_text("Amplituda", lang))
            except Exception:
                pass
        if hasattr(self, "spec_plot") and self.spec_plot is not None:
            try:
                self.spec_plot.setTitle(tr_text("Widok Spektralny i Ścieżki Składowych", lang))
                self.spec_plot.setLabel("left", tr_text("Częstotliwość", lang), units="Hz")
                self.spec_plot.setLabel("bottom", tr_text("Czas", lang))
            except Exception:
                pass
        if hasattr(self, "btn_shortest_dlg"):
            self.btn_shortest_dlg.setText("⏱ ≤s")
            self.btn_shortest_dlg.setToolTip(tr_text("Zaznacz składowe krótsze lub równe podanemu czasowi", lang))
        if hasattr(self, "btn_quietest_dlg"):
            self.btn_quietest_dlg.setText("🔇 ≤dB")
            self.btn_quietest_dlg.setToolTip(tr_text("Zaznacz składowe cichsze lub równe podanemu progowi w dB", lang))
        if hasattr(self, "btn_toggle_lang"):
            self.btn_toggle_lang.setText("EN" if lang == "pl" else "PL")
            self.btn_toggle_lang.setToolTip(
                "Przełącz język interfejsu na angielski" if lang == "pl" else "Switch interface language to Polish"
            )

    def _toggle_language(self) -> None:
        current = get_language()
        next_lang = "en" if current == "pl" else "pl"
        set_language(next_lang)
        print(f"[i18n] Przełączono język: {current} -> {get_language()}")
        self._refresh_language_ui()
        if hasattr(self, "status_bar") and self.status_bar is not None:
            msg = "Język zmieniony na polski" if next_lang == "pl" else "Language switched to English"
            self.status_bar.showMessage(msg, 2000)

    def _select_shortest_dialog(self) -> None:
        partials = getattr(self, "partials", None) or []
        if not partials:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(tr_text("Zaznacz najkrótsze składowe"))
        layout = QVBoxLayout(dlg)

        row = QHBoxLayout()
        lbl = QLabel(tr_text("Maksymalny czas trwania (s):"))
        spin = QDoubleSpinBox(dlg)
        spin.setDecimals(3)
        spin.setRange(0.000, 3600.000)
        spin.setSingleStep(0.010)
        spin.setValue(0.050)
        row.addWidget(lbl)
        row.addWidget(spin)
        layout.addLayout(row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, dlg)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            max_dur = float(spin.value())
            matched = [i for i, pt in enumerate(partials) if self._partial_duration_sec(pt) <= max_dur]
            self._apply_partial_selection(matched)

    def _select_quietest_dialog(self) -> None:
        partials = getattr(self, "partials", None) or []
        if not partials:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(tr_text("Zaznacz najcichsze składowe"))
        layout = QVBoxLayout(dlg)

        row_db = QHBoxLayout()
        lbl_db = QLabel(tr_text("Próg głośności (dB):"))
        spin_db = QDoubleSpinBox(dlg)
        spin_db.setDecimals(1)
        spin_db.setRange(-200.0, 24.0)
        spin_db.setSingleStep(1.0)
        spin_db.setValue(-60.0)
        row_db.addWidget(lbl_db)
        row_db.addWidget(spin_db)
        layout.addLayout(row_db)

        row_mode = QHBoxLayout()
        lbl_mode = QLabel(tr_text("Tryb oceny amplitudy:"))
        combo_mode = QComboBox(dlg)
        combo_mode.addItem(tr_text("Maksymalna (peak)"), "peak")
        combo_mode.addItem(tr_text("Średnia RMS"), "rms")
        row_mode.addWidget(lbl_mode)
        row_mode.addWidget(combo_mode)
        layout.addLayout(row_mode)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, dlg)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            threshold_db = float(spin_db.value())
            mode = combo_mode.currentData() or "peak"
            matched = [i for i, pt in enumerate(partials) if self._partial_db(pt, mode=mode) <= threshold_db]
            self._apply_partial_selection(matched)

def main():
    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    app = QApplication(sys.argv)
    app.setApplicationName("PartialsLab")
    app.setStyle("Fusion")

    window = PartialsLabApp()
    window.show()

    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        path = sys.argv[1]
        if path.endswith('.spearproj'):
            # Load project directly
            try:
                data = SinusoidalEngine.load_project(path)
                window.partials = data['loaded_partials']
                window.selected_partial_ids = set(data.get('selected_ids', []))
                window.sample_rate = int(data.get('sample_rate', 44100))
                window.duration = float(data.get('duration', 0.0))
                window._update_selection_display()
                window._reset_view()
            except Exception as e:
                print(f"Błąd ładowania projektu: {e}")
        else:
            window.load_audio_file(path)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
