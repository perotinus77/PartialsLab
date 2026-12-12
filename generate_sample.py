"""Skrypt generujący przykładowy plik audio WAV do testowania spektrogramu."""

import numpy as np
import soundfile as sf

def create_sample_wav(filename: str = "sample.wav", duration: float = 5.0, sample_rate: int = 44100):
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    
    # 1. Stałe tony harmoniczne (440 Hz, 880 Hz, 1320 Hz)
    tone1 = 0.3 * np.sin(2 * np.pi * 440 * t)
    tone2 = 0.15 * np.sin(2 * np.pi * 880 * t)
    tone3 = 0.08 * np.sin(2 * np.pi * 1320 * t)
    
    # 2. Narastający i opadający świergot częstotliwościowy (chirp: 500 Hz -> 8000 Hz -> 200 Hz)
    chirp_phase = 2 * np.pi * (500 * t + (7500 / duration) * (t ** 2) / 2)
    chirp = 0.25 * np.sin(chirp_phase)
    
    # 3. Krótkie impulsy modulowane w czasie
    modulator = np.sin(2 * np.pi * 4 * t) ** 2
    beeps = 0.2 * np.sin(2 * np.pi * 3000 * t) * (modulator > 0.7)
    
    # 4. Cichy szum tła
    noise = 0.01 * np.random.normal(0, 1, len(t))
    
    signal = tone1 + tone2 + tone3 + chirp + beeps + noise
    
    # Normalizacja amplitudy do zakresu [-0.95, 0.95]
    max_val = np.max(np.abs(signal))
    if max_val > 0:
        signal = signal / max_val * 0.95
        
    sf.write(filename, signal.astype(np.float32), sample_rate)
    print(f"Wygenerowano przykładowy plik: {filename} (czas trwania: {duration}s, fs: {sample_rate} Hz)")

if __name__ == "__main__":
    create_sample_wav()
