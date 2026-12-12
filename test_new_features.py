import os
import sys
import struct
import numpy as np

# Use headless platform for Qt
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication
from sinusoidal_engine import SinusoidalEngine, SinusoidalParams, Partial
from main import PartialsLabApp, TimeStretchDialog, SpectralInversionDialog

def test_headless():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    print("=== TEST 1: Dialog instantiation ===")
    dlg_stretch = TimeStretchDialog()
    dlg_stretch.spin_factor.setValue(1.75)
    assert abs(dlg_stretch.get_factor() - 1.75) < 1e-4, "TimeStretchDialog get_factor failed"

    dlg_inv = SpectralInversionDialog(default_f=500.0)
    dlg_inv.spin_f.setValue(600.0)
    dlg_inv.radio_log.setChecked(True)
    f_axis, mode = dlg_inv.get_settings()
    assert abs(f_axis - 600.0) < 1e-4 and mode == 'log', "SpectralInversionDialog get_settings failed"
    print("✓ Dialogs initialized and verified")

    print("\n=== TEST 2: Partial Transformations & Inversion ===")
    p = Partial(1, 0.1, 400.0, 0.8, 0.0)
    p.add_point(0.2, 500.0, 0.9, 0.5)
    p.add_point(0.3, 600.0, 0.6, 1.0)

    # Clone test
    p_clone = p.clone()
    assert p_clone.id == p.id
    assert p_clone.times == p.times
    assert p_clone.freqs == p.freqs
    assert p_clone.amps == p.amps

    # Time stretch test (anchor at 0.1, factor 2.0)
    p_stretch = p.clone()
    p_stretch.time_stretch(2.0, anchor_time=0.1)
    assert abs(p_stretch.times[0] - 0.1) < 1e-5
    assert abs(p_stretch.times[1] - 0.3) < 1e-5
    assert abs(p_stretch.times[2] - 0.5) < 1e-5
    print("✓ Time stretch verified")

    # Time reverse test
    p_rev = p.clone()
    p_rev.time_reverse()
    assert abs(p_rev.times[0] - 0.1) < 1e-5
    assert abs(p_rev.times[1] - 0.2) < 1e-5
    assert abs(p_rev.times[2] - 0.3) < 1e-5
    # freqs should be reversed: 600, 500, 400
    assert p_rev.freqs == [600.0, 500.0, 400.0]
    assert p_rev.amps == [0.6, 0.9, 0.8]
    print("✓ Time reverse verified")

    # Spectral invert linear (f_axis = 500 Hz): f_new = 2*500 - f
    # 400 -> 600, 500 -> 500, 600 -> 400
    p_lin = p.clone()
    p_lin.spectral_invert(500.0, mode='linear')
    assert np.allclose(p_lin.freqs, [600.0, 500.0, 400.0])
    print("✓ Spectral invert linear verified")

    # Spectral invert log (f_axis = 500 Hz): f_new = 500^2 / f
    # 500^2 = 250000; 250000/400 = 625; 250000/500 = 500; 250000/600 = 416.666...
    p_log = p.clone()
    p_log.spectral_invert(500.0, mode='log')
    assert abs(p_log.freqs[0] - 625.0) < 1e-2
    assert abs(p_log.freqs[1] - 500.0) < 1e-2
    assert abs(p_log.freqs[2] - 416.666) < 1e-2
    print("✓ Spectral invert log verified")

    print("\n=== TEST 3: Project Save & Load (.spearproj) ===")
    test_proj = "/tmp/test_project.spearproj"
    partials = [p.clone(), p_stretch.clone()]
    selected_ids = {1}
    SinusoidalEngine.save_project(
        filepath=test_proj,
        partials=partials,
        audio_file_path="/tmp/fake.wav",
        sample_rate=44100,
        duration=1.5,
        params=SinusoidalParams(),
        selected_ids=selected_ids
    )
    assert os.path.exists(test_proj)
    data = SinusoidalEngine.load_project(test_proj)
    assert data['sample_rate'] == 44100
    assert data['duration'] == 1.5
    assert set(data['selected_ids']) == {1}
    assert len(data['loaded_partials']) == 2
    assert data['loaded_partials'][0].id == 1
    assert np.allclose(data['loaded_partials'][0].freqs, [400.0, 500.0, 600.0])
    assert np.allclose(data['loaded_partials'][1].times, [0.1, 0.3, 0.5])
    print(f"✓ Project save & load verified (file size: {os.path.getsize(test_proj)} bytes)")
    os.remove(test_proj)

    print("\n=== TEST 4: SDIF Export (.sdif) ===")
    test_sdif = "/tmp/test_output.sdif"
    frames = SinusoidalEngine.export_sdif(partials, test_sdif, fs=44100)
    assert os.path.exists(test_sdif)
    assert frames > 0, f"Expected > 0 frames, got {frames}"
    with open(test_sdif, "rb") as f:
        header = f.read(16)
        sdif_sig, head_size, version, order = struct.unpack('>4sIII', header)
        assert sdif_sig == b'SDIF', f"Invalid SDIF signature: {sdif_sig}"
        assert version == 3, f"Invalid version: {version}"
        assert order == 1, f"Invalid byte order: {order}"

        # Read first frame
        frame_head = f.read(8)
        frame_type, frame_sz = struct.unpack('>4sI', frame_head)
        assert frame_type == b'1TRC', f"Invalid frame type: {frame_type}"
        frame_bytes = f.read(frame_sz)
        time_tag, stream_id, matrix_cnt = struct.unpack('>dII', frame_bytes[:16])
        assert matrix_cnt == 1
        mat_sig, data_type, n_rows, n_cols = struct.unpack('>4sIII', frame_bytes[16:32])
        assert mat_sig == b'1TRC'
        assert n_cols == 4
        print(f"✓ SDIF binary header & 1TRC frame verified (time={time_tag:.3f}s, rows={n_rows}, cols={n_cols})")
    os.remove(test_sdif)

    print("\n=== TEST 5: PartialsLabApp offscreen GUI integration ===")
    win = PartialsLabApp()
    # Mock some partials directly
    p1 = Partial(1, 0.1, 440.0, 0.5)
    p1.add_point(0.3, 440.0, 0.5)
    p2 = Partial(2, 0.1, 880.0, 0.3)
    p2.add_point(0.3, 880.0, 0.3)
    win.partials = [p1, p2]
    win.duration = 1.0
    win.sample_rate = 44100
    win.selected_partial_ids = {1}
    win._update_selection_display()

    # 1. Test Time Stretch via MainWindow method
    win._time_stretch_selected(2.0)
    p1_stretched = next(p for p in win.partials if p.id == 1)
    p2_unmod = next(p for p in win.partials if p.id == 2)
    assert abs(p1_stretched.times[-1] - 0.5) < 1e-4, f"Stretch failed: {p1_stretched.times}"
    assert abs(p2_unmod.times[-1] - 0.3) < 1e-4, f"Unselected changed: {p2_unmod.times}"
    assert len(win.undo_stack) == 1

    # Undo
    win._undo()
    p1_undone = next(p for p in win.partials if p.id == 1)
    assert abs(p1_undone.times[-1] - 0.3) < 1e-4, f"Undo failed: {p1_undone.times}"

    # Redo
    win._redo()
    p1_redone = next(p for p in win.partials if p.id == 1)
    assert abs(p1_redone.times[-1] - 0.5) < 1e-4, f"Redo failed: {p1_redone.times}"
    print("✓ MainWindow Time Stretch & Undo/Redo verified")

    # 2. Test Spectral Invert via MainWindow method
    win.selected_partial_ids = {2}
    win._spectral_invert_selected(f_axis=880.0, mode='linear')
    p2_inv = next(p for p in win.partials if p.id == 2)
    assert np.allclose(p2_inv.freqs, [880.0, 880.0])

    win._spectral_invert_selected(f_axis=440.0, mode='linear') # 2*440 - 880 = 0 -> clamped to 20
    p2_inv2 = next(p for p in win.partials if p.id == 2)
    assert np.allclose(p2_inv2.freqs, [20.0, 20.0])
    print("✓ MainWindow Spectral Inversion (clamping) verified")

    # 3. Test Time Reverse via MainWindow method
    p_test = Partial(3, 0.0, 100.0, 0.2)
    p_test.add_point(0.5, 500.0, 0.9)
    win.partials.append(p_test)
    win.selected_partial_ids = {3}
    win._time_reverse_selected()
    p3_rev = next(p for p in win.partials if p.id == 3)
    assert np.allclose(p3_rev.freqs, [500.0, 100.0])
    assert np.allclose(p3_rev.amps, [0.9, 0.2])
    print("✓ MainWindow Time Reverse verified")

    # Clean up
    win.deleteLater()
    app.processEvents()
    print("\nALL 5 TEST SUITES PASSED SUCCESSFULLY!")
    os._exit(0)

if __name__ == "__main__":
    test_headless()
