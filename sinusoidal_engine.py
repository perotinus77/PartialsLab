"""
Silnik analizy sinusoidalnej i resyntezy (McAulay-Quatieri / SPEAR).
Autor: Antigravity
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Callable, Set, Dict, Any
import struct
import gzip
import json
import numpy as np
import scipy.signal


@dataclass
class SinusoidalParams:
    frame_size: int = 2048
    hop_size: int = 512
    window_name: str = "blackman"
    threshold_db: float = -52.0
    max_freq_dev_hz: float = 50.0
    max_freq_dev_rel: float = 0.08
    min_length_frames: int = 4
    min_freq: float = 30.0
    max_freq: float = 18000.0
    zero_padding_factor: int = 2


class Partial:
    """Reprezentuje pojedynczą składową sinusoidalną (ścieżkę/partial)."""
    __slots__ = ('id', 'times', 'freqs', 'amps', 'phases', 'active')

    def __init__(self, partial_id: int, start_time: float, start_freq: float, start_amp: float, start_phase: float = 0.0):
        self.id = partial_id
        self.times = [start_time]
        self.freqs = [start_freq]
        self.amps = [start_amp]
        self.phases = [start_phase]
        self.active = True

    def add_point(self, t: float, f: float, a: float, phase: float = 0.0):
        self.times.append(t)
        self.freqs.append(f)
        self.amps.append(a)
        self.phases.append(phase)

    def finish(self, t: float):
        """Wygaszenie ścieżki do amplitudy 0.0 dla zapewnienia braku klików w resyntezie."""
        self.times.append(t)
        self.freqs.append(self.freqs[-1])
        self.amps.append(0.0)
        self.phases.append(self.phases[-1])
        self.active = False

    @property
    def duration(self) -> float:
        return self.times[-1] - self.times[0]

    @property
    def mean_frequency(self) -> float:
        return float(np.mean(self.freqs))

    @property
    def max_amplitude(self) -> float:
        return float(np.max(self.amps))

    def to_numpy(self):
        return (
            np.array(self.times, dtype=np.float32),
            np.array(self.freqs, dtype=np.float32),
            np.array(self.amps, dtype=np.float32)
        )

    def clone(self) -> 'Partial':
        """Tworzy głęboką kopię składowej dla stosu operacji Undo/Redo."""
        p = Partial(self.id, 0.0, 0.0, 0.0)
        p.times = list(self.times)
        p.freqs = list(self.freqs)
        p.amps = list(self.amps)
        p.phases = list(self.phases)
        p.active = self.active
        return p

    def shift_time(self, dt: float):
        """Przesuwa składową w czasie o dt sekund."""
        self.times = [max(0.0, t + dt) for t in self.times]

    def shift_pitch_semitones(self, semitones: float):
        """Transponuje częstotliwość o zadaną liczbę półtonów."""
        factor = float(2.0 ** (semitones / 12.0))
        self.freqs = [max(10.0, min(24000.0, f * factor)) for f in self.freqs]

    def shift_freq_hz(self, df: float):
        """Przesuwa częstotliwość liniowo o df Hz."""
        self.freqs = [max(10.0, min(24000.0, f + df)) for f in self.freqs]

    def apply_gain_db(self, db: float):
        """Zmienia amplitudę składowej o db decybeli."""
        factor = float(10.0 ** (db / 20.0))
        self.amps = [max(0.0, a * factor) for a in self.amps]

    def time_stretch(self, factor: float, anchor_time: float):
        """Skaluje oś czasu składowej względem punktu anchor_time ze współczynnikiem factor."""
        factor = max(0.001, float(factor))
        self.times = [max(0.0, anchor_time + (t - anchor_time) * factor) for t in self.times]

    def time_reverse(self, t_start: Optional[float] = None, t_end: Optional[float] = None):
        """Odbija składową lustrzanie w czasie wewnątrz zadanego lub własnego przedziału czasowego."""
        if t_start is None:
            t_start = self.times[0]
        if t_end is None:
            t_end = self.times[-1]

        # Lustrzane odbicie punktów czasowych
        new_times = sorted([t_start + (t_end - t) for t in self.times])
        self.times = new_times
        self.freqs = list(reversed(self.freqs))
        self.amps = list(reversed(self.amps))
        if self.phases:
            self.phases = list(reversed(self.phases))

    def spectral_invert(self, f_axis: float, mode: str = 'linear'):
        """
        Inwersja widmowa wokół osi f_axis.
        mode: 'linear' -> f_new = 2 * f_axis - f_old
              'log'    -> f_new = f_axis^2 / f_old
        """
        new_freqs = []
        for f in self.freqs:
            if mode == 'log':
                f_new = (f_axis ** 2) / max(1.0, f)
            else:
                f_new = 2.0 * f_axis - f
            f_new = max(20.0, min(24000.0, f_new))
            new_freqs.append(f_new)
        self.freqs = new_freqs

    def intersects_box(self, t_min: float, t_max: float, f_min: float, f_max: float) -> bool:
        """Sprawdza, czy składowa przecina prostokąt zaznaczenia."""
        if self.times[-1] < t_min or self.times[0] > t_max:
            return False

        # 1. Sprawdzenie wierzchołków
        for t, f in zip(self.times, self.freqs):
            if t_min <= t <= t_max and f_min <= f <= f_max:
                return True

        # 2. Sprawdzenie odcinków przecinających obszar
        n = len(self.times)
        for i in range(n - 1):
            t1, f1 = self.times[i], self.freqs[i]
            t2, f2 = self.times[i + 1], self.freqs[i + 1]
            if max(t1, t_min) <= min(t2, t_max) and t2 > t1:
                fa = f1 + (f2 - f1) * (max(t1, t_min) - t1) / (t2 - t1)
                fb = f1 + (f2 - f1) * (min(t2, t_max) - t1) / (t2 - t1)
                seg_f_min = min(fa, fb)
                seg_f_max = max(fa, fb)
                if max(seg_f_min, f_min) <= min(seg_f_max, f_max):
                    return True

        return False


class SinusoidalEngine:
    @staticmethod
    def extract_peaks(
        frame: np.ndarray,
        window: np.ndarray,
        n_fft: int,
        fs: float,
        threshold_db: float,
        min_freq: float,
        max_freq: float
    ) -> List[Tuple[float, float, float]]:
        """
        Wykrywa szczyty spektralne w pojedynczej ramce z paraboliczną interpolacją.
        Zwraca listę krotek: (częstotliwość [Hz], amplituda [liniowa], faza [rad]).
        """
        windowed = frame * window
        spectrum = np.fft.rfft(windowed, n=n_fft)
        mag = np.abs(spectrum)

        # Skalowanie amplitudy szczytowej sinusoidy
        win_sum = np.sum(window) / 2.0
        if win_sum > 0:
            mag = mag / win_sum

        eps = 1e-12
        mag_db = 20.0 * np.log10(np.maximum(mag, eps))

        # Lokalne maksima
        is_peak = (
            (mag_db[1:-1] > mag_db[:-2]) &
            (mag_db[1:-1] > mag_db[2:]) &
            (mag_db[1:-1] > threshold_db)
        )
        peak_indices = np.where(is_peak)[0] + 1

        peaks = []
        for k in peak_indices:
            alpha = mag_db[k - 1]
            beta = mag_db[k]
            gamma = mag_db[k + 1]
            denom = alpha - 2.0 * beta + gamma

            if abs(denom) > 1e-12:
                delta = 0.5 * (alpha - gamma) / denom
                if abs(delta) <= 1.0:
                    p_k = k + delta
                    p_mag_db = beta - 0.25 * (alpha - gamma) * delta
                else:
                    p_k = float(k)
                    p_mag_db = beta
            else:
                p_k = float(k)
                p_mag_db = beta

            freq = p_k * (fs / n_fft)
            if min_freq <= freq <= max_freq:
                amp = 10.0 ** (p_mag_db / 20.0)
                phase = float(np.angle(spectrum[k]))
                peaks.append((freq, amp, phase))

        return peaks

    @classmethod
    def analyze(
        cls,
        audio: np.ndarray,
        fs: float,
        params: SinusoidalParams,
        progress_callback: Optional[Callable[[int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> List[Partial]:
        """
        Śledzenie szczytów widma metodą McAulay-Quatieri (Partial Tracking).
        """
        if audio.ndim > 1:
            audio = np.mean(audio, axis=1)

        # Dobór okna
        if params.window_name == "blackman":
            window = scipy.signal.windows.blackman(params.frame_size)
        elif params.window_name == "hamming":
            window = scipy.signal.windows.hamming(params.frame_size)
        else:
            window = scipy.signal.windows.hann(params.frame_size)

        n_fft = params.frame_size * params.zero_padding_factor
        n_samples = len(audio)
        hop = params.hop_size
        n_frames = max(1, (n_samples - params.frame_size) // hop)

        all_tracks: List[Partial] = []
        active_tracks: List[Partial] = []
        track_counter = 0

        for i in range(n_frames):
            if cancel_check and cancel_check():
                return []

            if progress_callback and (i % 20 == 0 or i == n_frames - 1):
                pct = int(100.0 * (i + 1) / n_frames)
                progress_callback(pct, f"Analiza STFT i śledzenie szczytów: ramka {i+1}/{n_frames} ({pct}%)")

            start_idx = i * hop
            frame = audio[start_idx : start_idx + params.frame_size]
            t_frame = (start_idx + params.frame_size / 2.0) / fs

            peaks = cls.extract_peaks(
                frame=frame,
                window=window,
                n_fft=n_fft,
                fs=fs,
                threshold_db=params.threshold_db,
                min_freq=params.min_freq,
                max_freq=min(params.max_freq, fs / 2.0 - 50.0)
            )

            # Przypadek 1: Brak aktywnych ścieżek
            if not active_tracks:
                t_born = max(0.0, t_frame - (hop / fs))
                for f, a, ph in peaks:
                    track_counter += 1
                    p = Partial(track_counter, t_born, f, 0.0, ph)
                    p.add_point(t_frame, f, a, ph)
                    active_tracks.append(p)
                    all_tracks.append(p)
                continue

            # Przypadek 2: Brak wykrytych szczytów w bieżącej ramce
            if not peaks:
                for tr in active_tracks:
                    tr.finish(t_frame)
                active_tracks.clear()
                continue

            # Przypadek 3: Dopasowywanie ścieżek do szczytów (McAulay-Quatieri)
            candidates = []
            for tr_idx, tr in enumerate(active_tracks):
                last_f = tr.freqs[-1]
                allowed_dev = max(params.max_freq_dev_hz, params.max_freq_dev_rel * last_f)
                for pk_idx, (pk_f, pk_a, pk_ph) in enumerate(peaks):
                    diff = abs(pk_f - last_f)
                    if diff <= allowed_dev:
                        candidates.append((diff, tr_idx, pk_idx))

            # Zachłanne parowanie od najmniejszych różnic częstotliwości
            candidates.sort(key=lambda x: x[0])
            matched_tracks = set()
            matched_peaks = set()

            for diff, tr_idx, pk_idx in candidates:
                if tr_idx not in matched_tracks and pk_idx not in matched_peaks:
                    matched_tracks.add(tr_idx)
                    matched_peaks.add(pk_idx)
                    pk_f, pk_a, pk_ph = peaks[pk_idx]
                    active_tracks[tr_idx].add_point(t_frame, pk_f, pk_a, pk_ph)

            # Ścieżki, które nie znalazły kontynuacji - wygasają
            new_active = []
            for tr_idx, tr in enumerate(active_tracks):
                if tr_idx in matched_tracks:
                    new_active.append(tr)
                else:
                    tr.finish(t_frame)

            # Nowe szczyty bez dopasowania - narodziny nowych składowych
            t_born = max(0.0, t_frame - (hop / fs))
            for pk_idx, (pk_f, pk_a, pk_ph) in enumerate(peaks):
                if pk_idx not in matched_peaks:
                    track_counter += 1
                    p = Partial(track_counter, t_born, pk_f, 0.0, pk_ph)
                    p.add_point(t_frame, pk_f, pk_a, pk_ph)
                    new_active.append(p)
                    all_tracks.append(p)

            active_tracks = new_active

        # Zakończenie wszystkich wciąż aktywnych ścieżek
        t_end = len(audio) / fs
        for tr in active_tracks:
            tr.finish(t_end)

        # Filtrowanie zbyt krótkich ścieżek
        min_pts = params.min_length_frames + 2
        filtered_tracks = [tr for tr in all_tracks if len(tr.times) >= min_pts]

        if progress_callback:
            progress_callback(100, f"Zakończono analizę. Znaleziono {len(filtered_tracks)} składowych.")

        return filtered_tracks

    @classmethod
    def resynthesize(
        cls,
        partials: List[Partial],
        fs: float,
        total_samples: int,
        progress_callback: Optional[Callable[[int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> np.ndarray:
        """
        Bank oscylatorów addytywnych z interpolacją obwiedni amplitudy i fazy ciągłej.
        """
        output = np.zeros(total_samples, dtype=np.float32)
        n_partials = len(partials)
        if n_partials == 0:
            return output

        dt = 1.0 / fs
        two_pi_dt = 2.0 * np.pi * dt

        for idx, tr in enumerate(partials):
            if cancel_check and cancel_check():
                return output

            if progress_callback and (idx % 100 == 0 or idx == n_partials - 1):
                pct = int(100.0 * (idx + 1) / n_partials)
                progress_callback(pct, f"Resynteza addytywna: {idx+1}/{n_partials} składowych ({pct}%)")

            times, freqs, amps = tr.to_numpy()

            i_start = max(0, int(np.floor(times[0] * fs)))
            i_end = min(total_samples, int(np.ceil(times[-1] * fs)))
            if i_end <= i_start:
                continue

            t_samples = np.arange(i_start, i_end, dtype=np.float32) * dt

            # Płynna interpolacja częstotliwości i amplitudy
            f_interp = np.interp(t_samples, times, freqs)
            a_interp = np.interp(t_samples, times, amps)

            # Całka fazy
            phase = np.cumsum(f_interp * two_pi_dt)
            init_phase = tr.phases[0] if len(tr.phases) > 0 else 0.0
            phase += init_phase

            sig = a_interp * np.sin(phase)
            output[i_start:i_end] += sig

        # Normalizacja aby uniknąć clippingu
        max_val = float(np.max(np.abs(output)))
        if max_val > 0.95:
            output = output * (0.95 / max_val)

        if progress_callback:
            progress_callback(100, f"Resynteza zakończona ({n_partials} składowych).")

        return output

    @staticmethod
    def prepare_plot_data(partials: List[Partial]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Przygotowuje wektory (X, Y) z separatorami NaN do natychmiastowego,
        wysokowydajnego wyrysowania w pyqtgraph (connect='finite').
        Zwraca również uśrednioną amplitudę dla każdej ścieżki.
        """
        if not partials:
            return np.array([], dtype=np.float32), np.array([], dtype=np.float32), np.array([], dtype=np.float32)

        xs = []
        ys = []
        mean_amps = []

        for tr in partials:
            xs.extend(tr.times)
            xs.append(np.nan)
            ys.extend(tr.freqs)
            ys.append(np.nan)
            mean_amps.append(tr.max_amplitude)

        return (
            np.array(xs, dtype=np.float32),
            np.array(ys, dtype=np.float32),
            np.array(mean_amps, dtype=np.float32)
        )

    @staticmethod
    def export_sdif(partials: List[Partial], filepath: str, fs: float = 44100.0) -> int:
        """
        Eksportuje listę składowych sinusoidalnych do binarnego pliku SDIF (IRCAM standard)
        z ramką 1NVT (Stream 0, Time = 0.0) oraz ramkami '1TRC' (Stream 1, Index >= 1, Freq, Amp, Phase).
        """
        if not partials:
            raise ValueError("Brak składowych do eksportu do formatu SDIF.")

        prepared_partials = []
        time_set = set()

        for idx, p in enumerate(partials):
            times = np.asarray(p.times, dtype=np.float64)
            freqs = np.asarray(p.freqs, dtype=np.float64)
            amps = np.asarray(p.amps, dtype=np.float64)

            if times.size == 0 or freqs.size == 0 or amps.size == 0:
                continue

            min_len = min(times.size, freqs.size, amps.size)
            times = times[:min_len]
            freqs = freqs[:min_len]
            amps = amps[:min_len]

            has_phases = getattr(p, "phases", None) is not None and len(p.phases) > 0
            if has_phases:
                phases = np.asarray(p.phases, dtype=np.float64)[:min_len]
            else:
                phases = np.zeros(min_len, dtype=np.float64)

            order = np.argsort(times, kind="mergesort")
            times = times[order]
            freqs = freqs[order]
            amps = amps[order]
            phases = phases[order]

            prepared_partials.append((
                float(idx + 1),
                times,
                freqs,
                amps,
                phases,
                float(times[0]),
                float(times[-1]),
            ))

            for t in times:
                t_val = round(float(t), 6)
                if t_val >= 0.0:
                    time_set.add(t_val)

        if not prepared_partials:
            raise ValueError("Brak poprawnych składowych do eksportu do formatu SDIF.")

        time_points = sorted(time_set)
        frame_count = 0

        with open(filepath, "wb") as f:
            f.write(struct.pack(">4sIII", b"SDIF", 8, 3, 1))

            nvt_str = (
                "BufferSize\t1024;\n"
                "Creator\tPartialsLab;\n"
                f"SamplingRate\t{float(fs)};\n"
                f"NumberOfPartials\t{len(prepared_partials)};\n"
            )
            nvt_raw = nvt_str.encode("ascii", errors="replace") + b"\x00"
            nvt_pad = (8 - (len(nvt_raw) % 8)) % 8
            nvt_padded = nvt_raw + (b"\x00" * nvt_pad)

            nvt_matrix_header = struct.pack(">4sIII", b"1NVT", 0x0301, 1, len(nvt_padded))
            nvt_matrix_total = nvt_matrix_header + nvt_padded
            nvt_frame_info = struct.pack(">dII", 0.0, 0, 1)
            nvt_frame_data = nvt_frame_info + nvt_matrix_total
            f.write(struct.pack(">4sI", b"1NVT", len(nvt_frame_data)))
            f.write(nvt_frame_data)

            last_time = -1.0
            for t in time_points:
                if t <= last_time:
                    continue

                rows = []
                for partial_idx, times, freqs, amps, phases, t_start, t_end in prepared_partials:
                    if t_start <= t <= t_end:
                        amp = float(np.interp(t, times, amps))
                        if amp <= 1e-6:
                            continue
                        freq = float(np.interp(t, times, freqs))
                        if freq <= 0.0:
                            continue
                        phase = float(np.interp(t, times, phases))
                        rows.append((partial_idx, freq, amp, phase))

                if not rows:
                    continue

                n_rows = len(rows)
                n_cols = 4

                data_bytes = bytearray()
                for r in rows:
                    data_bytes.extend(struct.pack(">4f", r[0], r[1], r[2], r[3]))

                pad_len = (8 - (len(data_bytes) % 8)) % 8
                if pad_len > 0:
                    data_bytes.extend(b"\x00" * pad_len)

                matrix_header = struct.pack(">4sIII", b"1TRC", 0x0004, n_rows, n_cols)
                matrix_total = matrix_header + data_bytes

                frame_info = struct.pack(">dII", float(t), 1, 1)
                frame_data = frame_info + matrix_total

                f.write(struct.pack(">4sI", b"1TRC", len(frame_data)))
                f.write(frame_data)
                last_time = t
                frame_count += 1

        return frame_count

    @staticmethod
    def export_openmusic_json(partials: List[Partial], filepath: str, fs: float = 44100.0) -> int:
        """
        Eksportuje składowe sinusoidalne do czytelnego pliku JSON dla OpenMusic
        (każda składowa zawiera id oraz tablice time, freq, amp, phase).
        """
        import json
        if not partials:
            raise ValueError("Brak składowych do eksportu.")

        exported = []
        for idx, p in enumerate(partials):
            times = [float(x) for x in p.times]
            freqs = [float(x) for x in p.freqs]
            amps = [float(x) for x in p.amps]
            if getattr(p, "phases", None) is not None and len(p.phases) >= len(times):
                phases = [float(x) for x in p.phases[:len(times)]]
            else:
                phases = [0.0] * len(times)

            exported.append({
                "index": idx + 1,
                "id": int(getattr(p, "id", idx + 1)),
                "times": times,
                "freqs": freqs,
                "amps": amps,
                "phases": phases,
            })

        payload = {
            "sample_rate": float(fs),
            "partials_count": len(exported),
            "partials": exported,
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return len(exported)

    @staticmethod
    def export_txt(partials: List[Partial], filepath: str, fs: float = 44100.0) -> int:
        """
        Eksportuje składowe sinusoidalne do czytelnego pliku tekstowego (.txt)
        w formacie kolumn: partial_index time freq_hz amp phase (łatwym do wczytania w OpenMusic przez TEXTFILE).
        """
        if not partials:
            raise ValueError("Brak składowych do eksportu.")

        lines = [
            f"# SampleRate: {float(fs)}",
            f"# PartialsCount: {len(partials)}",
            "# Columns: partial_index time_sec freq_hz amp phase_rad",
        ]
        point_count = 0
        for idx, p in enumerate(partials, start=1):
            times = p.times
            freqs = p.freqs
            amps = p.amps
            has_phases = getattr(p, "phases", None) is not None and len(p.phases) >= len(times)
            phases = p.phases if has_phases else [0.0] * len(times)

            for t, f, a, ph in zip(times, freqs, amps, phases):
                lines.append(f"{idx} {float(t):.6f} {float(f):.4f} {float(a):.6f} {float(ph):.6f}")
                point_count += 1

        with open(filepath, "w", encoding="utf-8") as out_f:
            out_f.write("\n".join(lines) + "\n")
        return point_count

    @staticmethod
    def save_project(
        filepath: str,
        partials: List[Partial],
        audio_file_path: Optional[str],
        sample_rate: float,
        duration: float,
        params: Optional[SinusoidalParams],
        selected_ids: Set[int]
    ):
        """Zapisuje kompletny stan projektu (.spearproj) z kompresją gzip."""
        data = {
            'format': 'PartialsLabProject',
            'version': 1,
            'audio_file': audio_file_path,
            'sample_rate': sample_rate,
            'duration': duration,
            'selected_ids': list(selected_ids),
            'analysis_params': {
                'frame_size': params.frame_size if params else 2048,
                'hop_size': params.hop_size if params else 512,
                'window_name': params.window_name if params else 'blackman',
                'threshold_db': params.threshold_db if params else -52.0,
                'min_length_frames': params.min_length_frames if params else 4,
                'max_freq': params.max_freq if params else 22050.0
            } if params else {},
            'partials': [
                {
                    'id': p.id,
                    'times': [round(float(t), 6) for t in p.times],
                    'freqs': [round(float(f), 3) for f in p.freqs],
                    'amps': [round(float(a), 6) for a in p.amps],
                    'phases': [round(float(ph), 4) for ph in p.phases] if p.phases else [],
                    'active': p.active
                }
                for p in partials
            ]
        }
        with gzip.open(filepath, 'wt', encoding='utf-8') as f:
            json.dump(data, f)

    @staticmethod
    def load_project(filepath: str) -> Dict[str, Any]:
        """Wczytuje projekt (.spearproj) z pliku gzip JSON."""
        with gzip.open(filepath, 'rt', encoding='utf-8') as f:
            data = json.load(f)

        loaded_partials = []
        for item in data.get('partials', []):
            times = [float(t) for t in item['times']]
            freqs = [float(f) for f in item['freqs']]
            amps = [float(a) for a in item['amps']]
            phases = [float(ph) for ph in item.get('phases', [])]

            p = Partial(
                partial_id=item['id'],
                start_time=times[0],
                start_freq=freqs[0],
                start_amp=amps[0],
                start_phase=phases[0] if phases else 0.0
            )
            p.times = times
            p.freqs = freqs
            p.amps = amps
            p.phases = phases
            p.active = item.get('active', True)
            loaded_partials.append(p)

        data['loaded_partials'] = loaded_partials
        return data
