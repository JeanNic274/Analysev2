import time
import sys

from pyparsing import Forward

def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()
    
temp_msg('importing numpy')
import numpy as np


temp_msg('starting pyHegel')
from pyHegel.pyHegel import commands as cmds # pyright: ignore[reportMissingImports]
# from pyHegel.pyHegel import instruments
# from Python.app.Measurements.devices import *
from snAPI.Main import snAPI, MeasMode

# try: from snAPI.Main import *
# except ImportError as e: print(e)

# try: import nidaqmx; from nidaqmx.constants import Edge
# except ImportError as e: print(e)

# from thorlabs_tsi_sdk.tl_camera import TLCameraSDK
# from thorlabs_tsi_sdk.tl_camera_enums import OPERATION_MODE


# from Python.Python.app.Measurements.filters import filterwheel, filter_switch, detector_switch

class Handler_MH150:
    def __init__(self, device):
        self.device = device
        self.channels = (3, 4)

    def __getattr__(self, name):
        #Forward unknown attributes directly to snAPI.
        return getattr(self.device, name)

    def countRates(self):
        time.sleep(0.1)
        counts = tuple(self.device.getCountRates())
        return counts + (int(sum(counts)),)
    
    def countRates_channels(self, channels):
        time.sleep(0.1)
        counts = tuple(self.device.getCountRates())
        total = int(sum(counts))

        if isinstance(channels, int):
            channels = (channels,)

        return tuple(counts[index] for index in channels) + (total,)

    def acqHistogram(self, acqTime = 60000):
        if getattr(self.device,"deviceConfig").get('MeasMode') != 1:
            self.initDevice(MeasMode.T3)
        self.device.histogram.measure(acqTime=acqTime, waitFinished=True)

    def close(self):
        parent = getattr(self.device, "parent", None)
        if parent is not None:
            close = getattr(parent, "closeDevice", None)
            if close is not None:
                close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


class Handler_Andor:
    def __init__(self, device):
        self.device = device
        self.nb_acq = 1
        self.t_int_ms = 100
        self.background_curve = None
        self._closed = False
        self._cold = False
        self._cold_recheck_s = 30

        if isinstance(device, tuple):
            if len(device) != 2:
                raise ValueError("Expected (spectro, camera).")
            self.spectro, self.camera = device
        elif hasattr(device, "readval") and hasattr(device, "shutter"):
            self.spectro = None
            self.camera = device
        else:
            self.spectro = device
            self.camera = None

        if self.spectro is not None and not hasattr(self.spectro, "wavelength_nm"):
            raise TypeError("Invalid Kymera spectrometer handle.")

        if self.camera is not None and not hasattr(self.camera, "readval"):
            raise TypeError("Invalid iDus camera handle.")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def __getattr__(self, name):
        if "device" in self.__dict__:
            return getattr(self.device, name)
        raise AttributeError(name)

    def _get(self, parameter, *args, **kwargs):
        if callable(parameter):
            return parameter(*args, **kwargs)

        get = getattr(parameter, "get", None)
        if callable(get):
            return get(*args, **kwargs)

        return cmds.get(parameter, *args, **kwargs)

    def _set(self, parameter, value):
        set_value = getattr(parameter, "set", None)
        if callable(set_value):
            set_value(value)
            return

        cmds.set(parameter, value)
    def configure(
        self,
        wl=None,
        grating=2,
        exposure_s=None,
        acq_mode=None,
        nb_acq=None,
        cosmic_filter=True,
    ):
        if nb_acq is not None:
            self.nb_acq = max(1, int(nb_acq))

        if self.spectro is not None:
            if grating is not None:
                self._set(self.spectro.active_grating, int(grating))
            if wl is not None:
                self._set(self.spectro.wavelength_nm, float(wl))

        if exposure_s is not None:
            self.t_int_ms = float(exposure_s) * 1000.0

        if self.camera is not None:
            if acq_mode is None:
                acq_mode = "accumulate" if self.nb_acq > 1 else "single_scan"

            conf = {
                "read_mode": "full_vertical_binning",
                "exposure_time": self.t_int_ms / 1000.0,
                "acq_mode": acq_mode,
            }

            if acq_mode == "accumulate":
                conf["acc_N"] = self.nb_acq

            self.camera.conf(**conf)

            if hasattr(self.camera, "cosmic_filter_en"):
                self._set(self.camera.cosmic_filter_en, bool(cosmic_filter))

        return self.get_settings()

    set_spectro = configure
    set_spectrum = configure
    apply_settings = configure

    def get_settings(self):
        settings = {
            "center_wl_nm": None,
            "grating": None,
            "exposure_s": self.t_int_ms / 1000.0,
            "acq_mode": "accumulate" if self.nb_acq > 1 else "single_scan",
            "nb_acq": self.nb_acq,
            "wavelength_range_nm": None,
            "cosmic": None,
        }

        try:
            if self.spectro is not None:
                settings["center_wl_nm"] = float(
                    self._get(self.spectro.wavelength_nm)
                )
                settings["grating"] = int(
                    self._get(self.spectro.active_grating)
                )

                wavelengths = np.asarray(
                    self._get(self.spectro.sensor_wavelengths_nm),
                    dtype=float,
                )
                settings["wavelength_range_nm"] = (
                    float(wavelengths.min()),
                    float(wavelengths.max()),
                )
        except (AttributeError, RuntimeError, TypeError):
            pass

        try:
            if self.camera is not None:
                conf = self.camera.conf() or {}
                settings["exposure_s"] = float(
                    conf.get("exposure_time", settings["exposure_s"])
                )
                settings["acq_mode"] = conf.get(
                    "acq_mode",
                    settings["acq_mode"],
                )
                settings["nb_acq"] = int(
                    conf.get("acc_N", self.nb_acq)
                )

                if hasattr(self.camera, "cosmic_filter_en"):
                    settings["cosmic"] = bool(
                        self._get(self.camera.cosmic_filter_en)
                    )
        except (AttributeError, RuntimeError, TypeError):
            pass

        return settings

    def print_range(self):
        window = self.get_wavelength_window()
        if window is not None:
            _, low, high = window
            print(f"Current wavelength range: {int(low)} nm to {int(high)} nm")
            return low, high
        return None

    def wait_for_cooler(self, target_c=-80, timeout_s=300):
        if self.camera is None:
            raise ConnectionError("No iDus camera is connected.")

        if hasattr(self.camera, "cooler_en"):
            try:
                if not bool(self._get(self.camera.cooler_en)):
                    self._set(self.camera.cooler_en, True)
            except (AttributeError, RuntimeError):
                pass

        start = time.time()
        shown = False

        while True:
            temperature = float(self._get(self.camera.temperature))

            status = "UNKNOWN"
            if hasattr(self.camera, "temperature_last_status"):
                status_value = self._get(
                    self.camera.temperature_last_status,
                    readnow=True,
                )
                status = str(getattr(status_value, "name", status_value)).upper()

            stable = "STABILIZED" in status
            ready = stable or temperature <= target_c + 2.0

            if ready:
                self._cold = True
                return temperature

            elapsed = time.time() - start
            if elapsed > timeout_s:
                raise RuntimeError(
                    f"iDus still at {temperature:.1f} C after "
                    f"{elapsed / 60:.1f} minutes."
                )

            sys.stdout.write(
                f"\rWaiting for iDus: {temperature:.1f} C -> "
                f"{target_c:.0f} C ({elapsed / 60:.1f} min)"
            )
            sys.stdout.flush()
            shown = True
            time.sleep(1)

    wait_spectro_cool = wait_for_cooler

    def acquire_background(self, filename=None):
        if self.camera is None:
            raise ConnectionError("No iDus camera is connected.")

        self.wait_for_cooler()

        if not hasattr(self.camera, "shutter"):
            raise ConnectionError("Camera has no shutter control.")

        self._set(self.camera.shutter, False)
        time.sleep(1)

        try:
            readval = getattr(self.camera, "readval", None)
            result = cmds.get(readval, **kwargs)

            wavelengths = np.asarray(result[0], dtype=float)
            counts = np.asarray(result[1], dtype=float)

            self.background_curve = (wavelengths, counts)
            return wavelengths, counts
        finally:
            self._set(self.camera.shutter, True)
            time.sleep(1)

    take_background = acquire_background
    take_spectrum_bg = acquire_background

    def read_spectrum(self, bkg_rem=None, filename=None):
        if self.camera is None:
            raise ConnectionError("No iDus camera is connected.")

        # self.wait_for_cooler()

        kwargs = {}
        if filename:
            kwargs["filename"] = filename
        if bkg_rem is not None:
            kwargs["bkg_rem"] = np.asarray(bkg_rem, dtype=float)

        readval = getattr(self.camera, "readval", None)

        result = cmds.get(readval)
        wavelengths = np.asarray(result[0], dtype=float)
        counts = np.asarray(result[1], dtype=float)

        if bkg_rem is None:
            bg_counts = np.zeros(len(counts), dtype=float)
        else:
            bg_counts = np.asarray(bkg_rem, dtype=float)
            if bg_counts.size != counts.size:
                bg_counts = np.resize(bg_counts, counts.size)

        pixel_numbers = np.arange(counts.size)
        corrected_counts = counts - bg_counts

        return (
            pixel_numbers,
            wavelengths,
            counts,
            bg_counts,
            corrected_counts,
        )

    def take_spectrum(
        self,
        bg=True,
        vbg=None,
        filename=None,
    ):

        if bg and vbg is None:
            if self.background_curve is None:
                print("Taking background...")
                _, vbg = self.acquire_background()
            else:
                vbg = self.background_curve

        if bg and vbg is not None:
            _, wavelengths, counts, _, _ = self.read_spectrum(
                bkg_rem=vbg[1] if isinstance(vbg, tuple) else vbg,
                filename=filename,
            )
        else:
            _, wavelengths, counts, _, _ = self.read_spectrum(
                filename=filename,
            )

        return (wavelengths, counts)

    def get_wavelength_window(self):
        if self.spectro is None:
            raise ConnectionError("No Kymera spectrometer is connected.")

        centre = float(self._get(self.spectro.wavelength_nm))
        wavelengths = np.asarray(
            self._get(self.spectro.sensor_wavelengths_nm),
            dtype=float,
        )
        return centre, float(wavelengths.min()), float(wavelengths.max())

    def set_wavelength(self, wl,device = None):# leave device for separate thread communication worker
        if wl is None:
            return
        if self.spectro is None:
            raise ConnectionError("No Kymera spectrometer is connected.")
        self._set(self.spectro.wavelength_nm, float(wl))
        
    def set_focus_mirror(self, focus,device = None):# leave device for separate thread communication worker
        if focus is None:
            return
        if self.spectro is None:
            raise ConnectionError("No Kymera spectrometer is connected.")
        self._set(self.spectro.focus_mirror_step_pos, int(focus))
        
    def set_grating(self, grating_idx,device = None):# leave device for separate thread communication worker
        if grating_idx is None:
            return
        if self.spectro is None:
            raise ConnectionError("No Kymera spectrometer is connected.")
        self._set(self.spectro.active_grating, int(grating_idx))
        
    def get_focus_mirror(self):
        if self.spectro is None:
            raise ConnectionError("No Kymera spectrometer is connected.")
        self._get(self.spectro.focus_mirror_step_pos)

    def full_range_centers(self, first_center=None, wl_to=750, step_nm=100):
        centre, low, high = self.get_wavelength_window()
        width = high - low
        below = centre - low
        first = centre if first_center is None else float(first_center)

        if step_nm <= 0 or step_nm >= width:
            raise ValueError(
                f"step_nm must be between 0 and the window width ({width:.1f} nm)"
            )

        centres = [round(first, 3)]
        while centres[-1] - below + width < wl_to:
            centres.append(round(centres[-1] + step_nm, 3))

        return centres, width, width - step_nm

    def read_full_range(
        self,
        first_center=None,
        wl_to=750,
        step_nm=100,
        bg=True,
        backgrounds=None,
        restore=True,
        stop=None,
        on_window=None,
    ):
        centres, _, _ = self.full_range_centers(
            first_center,
            wl_to,
            step_nm,
        )
        before = self.get_wavelength_window()[0] if restore else None
        windows = []

        try:
            for index, centre in enumerate(centres):
                if stop is not None and stop.is_set():
                    break

                self.set_wavelength(centre)

                if backgrounds is not None:
                    background = np.asarray(backgrounds[index]["bg"], dtype=float)
                elif bg:
                    _, background = self.acquire_background()
                else:
                    background = None
                    
                _, wavelengths, raw, _, _ = self.read_spectrum(
                    bkg_rem=background,
                )

                windows.append({
                    "center": float(centre),
                    "wl": wavelengths,
                    "raw": raw,
                    "bg": (
                        background
                        if background is not None and len(background) == len(wavelengths)
                        else np.zeros(len(wavelengths))
                    ),
                })

                if on_window is not None:
                    on_window(index, len(centres), windows[-1])
        finally:
            if restore and before is not None:
                self.set_wavelength(before)

        return windows

    def stitch(self, windows, sub_bg=True, grid=None, match=True):
        if not windows:
            raise ValueError("No spectral windows supplied.")

        windows = sorted(windows, key=lambda w: np.min(w["wl"]))
        xs = []
        ys = []

        for window in windows:
            wl = np.asarray(window["wl"], dtype=float)
            raw = np.asarray(window["raw"], dtype=float)
            bg = np.asarray(window["bg"], dtype=float)

            signal = raw - bg if sub_bg else raw
            order = np.argsort(wl)
            xs.append(wl[order])
            ys.append(signal[order])

        if grid is None:
            spacings = [
                float(np.median(np.diff(wl)))
                for wl in xs
                if len(wl) > 1
            ]
            if not spacings:
                raise ValueError("Spectral windows contain too few points.")

            step = min(spacings)
            start = xs[0][0]
            end = max(wl[-1] for wl in xs)
            grid = np.arange(start, end + step / 2.0, step)

        numerator = np.zeros(len(grid), dtype=float)
        denominator = np.zeros(len(grid), dtype=float)

        previous_x = None
        previous_y = None
        scale = 1.0

        for index, (wl, signal) in enumerate(zip(xs, ys)):
            inside = (grid >= wl[0]) & (grid <= wl[-1])
            current_grid = grid[inside]
            current = np.interp(current_grid, wl, signal)

            weight = np.ones(len(current_grid), dtype=float)

            if index > 0:
                previous_end = xs[index - 1][-1]
                weight = np.minimum(
                    weight,
                    np.clip(
                        (current_grid - wl[0]) / (previous_end - wl[0]),
                        0.0,
                        1.0,
                    ),
                )

            if index < len(xs) - 1:
                next_start = xs[index + 1][0]
                weight = np.minimum(
                    weight,
                    np.clip(
                        (wl[-1] - current_grid) / (wl[-1] - next_start),
                        0.0,
                        1.0,
                    ),
                )

            if match and previous_x is not None:
                overlap = (
                    (current_grid >= wl[0])
                    & (current_grid <= previous_x[-1])
                )

                if np.any(overlap):
                    reference = np.interp(
                        current_grid[overlap],
                        previous_x,
                        previous_y * scale,
                    )
                    comparison = current[overlap]

                    if np.median(np.abs(comparison)) > 0:
                        scale = float(
                            np.median(reference) / np.median(comparison)
                        )

            numerator[inside] += weight * current * scale
            denominator[inside] += weight
            previous_x = wl
            previous_y = signal

        counts = np.divide(
            numerator,
            np.maximum(denominator, 1e-12),
            out=np.full(len(grid), np.nan),
            where=denominator > 0,
        )

        return grid, counts

    def full_range_backgrounds(
        self,
        first_center=None,
        wl_to=750,
        step_nm=100,
        restore=True,
    ):
        centres, _, _ = self.full_range_centers(
            first_center,
            wl_to,
            step_nm,
        )
        before = self.get_wavelength_window()[0] if restore else None
        windows = []

        try:
            for centre in centres:
                self.set_wavelength(centre)
                wl, background = self.acquire_background()
                windows.append({
                    "center": float(centre),
                    "wl": np.asarray(wl, dtype=float),
                    "raw": np.asarray(background, dtype=float),
                    "bg": np.asarray(background, dtype=float),
                })
        finally:
            if restore and before is not None:
                self.set_wavelength(before)

        return windows

    def save_windows(self, path, windows):
        np.savez_compressed(
            path,
            center=np.asarray([w["center"] for w in windows]),
            wl=np.asarray([w["wl"] for w in windows]),
            raw=np.asarray([w["raw"] for w in windows]),
            bg=np.asarray([w["bg"] for w in windows]),
        )
        return path

    def take_full_spectrum(
        self,
        first_center=None,
        wl_to=750,
        step_nm=100,
        bg=True,
        sav_data=False,
        filename=None,
        show_plot=True,
    ):
        windows = self.read_full_range(
            first_center=first_center,
            wl_to=wl_to,
            step_nm=step_nm,
            bg=bg,
        )

        wavelengths, counts = self.stitch(windows, sub_bg=bg)

        if sav_data:
            if filename is None:
                filename = f"full_spectrum_{time.strftime('%Y%m%d_%H%M%S')}.txt"

            np.savetxt(
                filename,
                np.column_stack((wavelengths, counts)),
                fmt="%.6f",
                delimiter="\t",
                header="wavelength_nm\tcounts",
            )
            print(f"Saved full spectrum to {filename}")

        if show_plot:
            import matplotlib.pyplot as plt

            colours = ["#5ab4ff", "#7ee08a", "#ff7ab0", "#c9a0ff"]

            _, ax = plt.subplots(figsize=(10, 5))

            for index, window in enumerate(windows):
                signal = np.asarray(window["raw"], dtype=float)
                if bg:
                    signal -= np.asarray(window["bg"], dtype=float)

                ax.plot(
                    window["wl"],
                    signal,
                    color=colours[index % len(colours)],
                    lw=0.8,
                    alpha=0.55,
                    label=f'window {window["center"]:.0f} nm',
                )

            ax.plot(wavelengths, counts, color="#ff8c00", lw=1.4, label="stitched")
            ax.set_xlabel("Wavelength (nm)")
            ax.set_ylabel("Counts")
            ax.grid(True)
            ax.legend(fontsize=7)
            plt.show()

        return wavelengths, counts, windows

    def close(self, warm_up=False, keep_cooling=True):
        if self._closed:
            return

        if self.camera is not None:
            try:
                if warm_up and hasattr(self.camera, "do_warm_up"):
                    self.camera.do_warm_up(at_least=-20, wait=True)

                sdk = getattr(self.camera, "_sdk", None)
                if sdk is not None:
                    abort = getattr(sdk, "AbortAcquisition", None)
                    if callable(abort):
                        abort()

                    if keep_cooling:
                        set_cooler_mode = getattr(sdk, "SetCoolerMode", None)
                        if callable(set_cooler_mode):
                            set_cooler_mode(1)

                    shutdown = getattr(sdk, "ShutDown", None)
                    if callable(shutdown):
                        shutdown()

                print("iDus closed.")
            except Exception as error:
                print(f"iDus close failed: {error}")

        if self.spectro is not None:
            try:
                close_handle = getattr(self.spectro, "_handle_close", None)
                if close_handle is not None:
                    close = getattr(close_handle, "close", None)
                    if callable(close):
                        close()
                    elif hasattr(close_handle, "func"):
                        close_handle.func(
                            *close_handle.args,
                            **close_handle.kwargs,
                        )

                print("Kymera closed.")
            except Exception as error:
                print(f"Kymera close failed: {error}")

        self._closed = True
