import time
import sys
import traceback
import threading
def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()
    
from PySide6.QtCore import Qt, QDir, QSortFilterProxyModel, QSettings, QThread, QObject, Signal, Slot, QMimeData, QPoint, QTimer
import numpy as np

from Python.app.Processing.io import create_file_header

temp_msg('starting pyHegel')
from pyHegel.pyHegel import commands as cmds # pyright: ignore[reportMissingImports]


        
class CommWorker(QObject):
    finished = Signal()  
    completed = Signal()  
    error = Signal(str)
    value_error = Signal(list)
    
    def __init__(self, device, set_fn):
        super().__init__()
        self.device = device
        self.set_fn = set_fn
        self.kwargs = {}

    def run(self):
        try:
            if isinstance(self.set_fn,(list,tuple)):
                for set_fn in self.set_fn:
                    val = set_fn(device = self.device, **self.kwargs)
                    if val:
                        self.value_error.emit(val)
            else:
                val = self.set_fn(device = self.device, **self.kwargs)
                if val:
                    self.value_error.emit(val)
            self.completed.emit()
        except Exception as e:
            traceback.print_exc()
            self.error.emit(str(e))
        finally:
            self.finished.emit() 
        
        
class MeasureWorker(QObject):
    completed = Signal(object)  
    finished = Signal()  
    error = Signal(str)

    def __init__(self, meas_fn):
        super().__init__()
        self.meas_fn = meas_fn

    def run(self):
        try:
            val = self.meas_fn()
            self.completed.emit(val)
        except Exception as e:
            traceback.print_exc()
            self.error.emit(str(e))
        finally:
            self.finished.emit()
                   
            
class ContinuousReadWorker(QObject):
    reading = Signal(object)   
    error = Signal(str)
    finished = Signal()

    def __init__(self, measure_fn, interval_ms=500, graph = None):
        super().__init__()
        self.measure_fn = measure_fn
        self.interval_ms = interval_ms
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        try:
            while self._running:
                value = self.measure_fn()
                self.reading.emit(value)

                # sleep in small chunks so it feels less laggy
                slept = 0
                chunk = 100  # ms
                while slept < self.interval_ms and self._running:
                    QThread.msleep(chunk)
                    slept += chunk
        except Exception as e:
            traceback.print_exc()
            self.error.emit(str(e))
        finally:
            self.finished.emit()        
            
            
class ScanWorker(QObject): 
    point_measured = Signal(tuple, dict, object)
    finished = Signal()
    completed = Signal(float)
    error = Signal(str)
    progress = Signal(str)

    def __init__(self, axes, move_fns, measure_fn, sess_nb="" ,meas_nb = "", file_path = 'ScanError.txt', save_points = False, value_idx = -1, slice_idx = slice(100), meas_names = range(10)):
        super().__init__()
        self.axes = axes
        self.meas_nb = meas_nb
        self.sess_nb = sess_nb
        self.save_points = save_points
        self.move_fns = move_fns
        self.measure_fn = measure_fn
        self.meas_names = meas_names
        self._stop_requested = False
        self.value_idx = value_idx
        self.slice_idx = slice_idx
        self._file_path = file_path
        
        self._pause_event = threading.Event()
        self._stop_event = threading.Event()
        self._stop_msg = None
        self._stop_msg_lock = threading.Lock()
        
        self.axis_names = list(reversed(axes.keys()))
        self.axis_values = []
        try:
            for name in self.axis_names:
                start, stop, step = axes[name]
                if (start>stop and step >0) or (start<stop and step <0):
                    start, stop = stop, start
                start, stop, step = int(1000*start), int(1000*stop), int(1000*step)
                values = np.arange(start, stop + step / 2, step, dtype= int)
                self.axis_values.append(values)
        except Exception as e:
            with self._stop_msg_lock:
                self._stop_msg = str(e)
            self._stop_event.set()
            traceback.print_exc()
            return None

        self.shape = tuple(len(v) for v in self.axis_values)
        if len(axes) == 1:
            self.data = np.full(self.shape, np.nan, dtype = object)
        else:
            self.data = np.full(self.shape, np.nan)
        
    def _boustrophedon_scan(self, index_ranges): # snake like order
        n = len(index_ranges)

        def recurse(level, parity):
            seq = list(index_ranges[level])
            if parity % 2 == 1:
                seq.reverse()

            if level == n - 1:
                for i in seq:
                    yield (i,)
            else:
                for k, i in enumerate(seq):
                    # every outer step flips the inner axes
                    for rest in recurse(level + 1, parity + k):
                        yield (i,) + rest

        yield from recurse(0, 0)
        
    def request_stop(self):
        with self._stop_msg_lock:
            self._stop_msg = "Manual stop requested"
        self._stop_event.set()

        self.request_resume()

    def request_pause(self):
        self._pause_event.set()

    def request_resume(self):
        self._pause_event.clear()

    def _wait_while_paused(self):
        if not self._pause_event.is_set():
            return

        paused_at = time.monotonic()

        while self._pause_event.is_set():
            if self._stop_event.is_set():
                break
            time.sleep(0.2)


    def run(self):
        try:
            with open(self._file_path,'a') as file:
                index_ranges = [range(len(v)) for v in self.axis_values]
                combos = list(self._boustrophedon_scan(index_ranges))
                total = len(combos)
                file.write('#')
                for name in self.axis_names[::-1]:
                    file.write(name+'.ReqPosition(um)'+'\t')
                    file.write(name+'.DetPos(um)'+'\t')
                for name in self.meas_names:
                    file.write(name+'\t')
                file.write('\n')
                
                last_coords = {name: None for name in self.axis_names}
                det_coords = {name: None for name in self.axis_names}
                t_start = time.monotonic()
                for i, idx in enumerate(combos):
                    
                    self._wait_while_paused()
                    
                    
                    if self._stop_event.is_set():
                        with self._stop_msg_lock:
                            stop_msg = self._stop_msg
                        raise Exception(stop_msg or "Scan stopped (reason unknown)")
                    save_data = []

                    coords = {
                        name: self.axis_values[a][idx[a]]
                        for a, name in enumerate(self.axis_names)
                    }
                    
                    # only move relevant axes
                    for name in self.axis_names[::-1]:
                        if coords[name] != last_coords[name]:
                            det_coords[name] = self.move_fns[name](coords[name]) / 1000

                            last_coords[name] = coords[name]
                        save_data.append(str(coords[name]/1000))
                        save_data.append(str(det_coords[name]))
                        
                    value_raw = self.measure_fn()
                    
                    value = value_raw[self.slice_idx]
                    self.data[idx] = value[self.value_idx] # used by _on_point_measured, dont remove
                    values_str = [str(val) for val in value]
                    save_data += values_str
                    file.write('\t'.join(save_data) + '\n')
                    file.flush()
                    self.point_measured.emit(idx, coords, value[self.value_idx])
                    if self.save_points:
                        self.save_point(value_raw[-1],idx)
                        
                    self.progress.emit(time.strftime('%H:%M:%S', time.gmtime((total-i)*( time.monotonic()-t_start)/(i+1))))

                self.completed.emit(time.monotonic()-t_start)
        except Exception as e:
            traceback.print_exc()
            self.error.emit(str(e))
        finally:
            self.finished.emit()
            
    def save_point(self,val,idx):
        file_path = create_file_header(devices = [], sess_nb=self.sess_nb,meas_nb = self.meas_nb, idx = idx,sub_level = True)
        columns = ["IdusCam.Pixel(Num)","IdusCam.Wavelenght(nm)","IdusCam.Y Pix Track 1(Cnt)"]
        fmts = ["%d", "%.4f", "%d"]
        if len(val)>3:
            columns.append("IdusCam.Bckgnd Y Pix Row 1(Cnt)")
            columns.append("IdusCam.Corr Y Pix Row 1(Cnt)")
            fmts.append("%d")
            fmts.append("%d")
        if len(val) != len(columns):
            columns = [str(x) for x in range(len(val))]
            fmts = len(val) * ["%.4f"]
        np.savetxt(
                file_path,
                np.column_stack(val),
                delimiter="\t",
                header="\t".join(columns),
                comments="#",          
                fmt=fmts,   
            )
            
            
class SetParamWorker(QObject):
    completed = Signal(bool)
    error = Signal(str)
    finished = Signal()

    def __init__(self, operation):
        super().__init__()
        self.operation = operation

    def run(self):
        try:
            self.operation()
            self.completed.emit(True)
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()
            


class VisaWorker(QObject):
    finished = Signal()  
    curr_val = Signal(float)
    error = Signal(str)
    
    def __init__(self, device, axis, target_pos, tolerance_mm=0.01, move_timeout_s=10):
        super().__init__()
        self.device = device
        self.axis = axis
        self.target_pos = float(target_pos)
        self.tolerance_mm = tolerance_mm
        self.move_timeout_s = move_timeout_s
        self.kwargs = {}

    def run(self):
        try:
            t0 = time.monotonic()
            self.device.write(f"{self.axis}PA{self.target_pos}")
            pos_now = None
            while time.monotonic() - t0 < self.move_timeout_s:
                resp = self.device.query(f"{self.axis}TP?").strip()
                if resp:
                    pos_now = float(resp)
                    if abs(pos_now - self.target_pos) < self.tolerance_mm:
                        self.curr_val.emit(pos_now)
                        return
                time.sleep(0.15)
            print(f"Axis {self.axis} did not reach {self.target_pos} mm within {self.move_timeout_s:.0f} s (last: {pos_now} mm)")
            self.curr_val.emit(pos_now)
        except Exception as e:  # noqa: BLE001
            print(f"ESP communication error on axis {self.axis}: {e}")
            traceback.print_exc()
            self.error.emit(str(e))
        finally:
            self.finished.emit() 
        

    
            
class SciPyLoader(QObject):
    loaded = Signal(object)
    failed = Signal(str)
    finished = Signal()
    def run(self):
        try:
            import scipy
            import scipy.optimize
            import scipy.signal
            import scipy.interpolate
            from lmfit import Model, Parameters, models

            modules = {
                "scipy": scipy,
                "optimize": scipy.optimize,
                "signal": scipy.signal,
                "interpolate": scipy.interpolate,
            }
            self.loaded.emit(modules)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()



class CameraTemperatureWorker(QObject):
    temperature = Signal(float)
    error = Signal(str)
    finished = Signal()
    stop_requested = Signal()

    def __init__(self, device, interval_ms=15000):
        super().__init__()
        self.device = device
        self.interval_ms = interval_ms
        self.timer = None
        self.stop_requested.connect(self.stop)

    @Slot()
    def start(self):
        self.timer = QTimer(self)
        self.timer.setInterval(self.interval_ms)
        self.timer.timeout.connect(self.read_temperature)
        self.read_temperature()  
        self.timer.start()

    @Slot()
    def read_temperature(self):
        try:
            value = cmds.get(self.device.camera.temperature)
            self.temperature.emit(float(value))
        except Exception as exc:
            self.error.emit(str(exc))

    def request_stop(self):
        self.stop_requested.emit()

    @Slot()
    def stop(self):
        if self.timer is not None:
            if self.timer.isActive():
                self.timer.stop()
        self.finished.emit()





