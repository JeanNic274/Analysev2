import time
import inspect
t=time.monotonic()
from datetime import date, datetime
from pathlib import Path
import os, signal, sys

def temp_msg(msg,newline=False,done = False):
    if done:
        sys.stdout.write("\r\033[K\033[F")
        
    sys.stdout.write(
        f"\r\033[K{msg}" + ("\n" if newline else "")
    )
    sys.stdout.flush()


temp_msg('importing numpy')
import numpy
temp_msg('importing matplotlib')
import matplotlib

# import builtins

# _original_print = builtins.print


# def traced_print(*args, **kwargs):
#   # Get the frame of the caller (index 1 in the stack)
#   caller_frame = inspect.stack()[1]
#   location = f"[{caller_frame.filename}:{caller_frame.lineno}]"
#   _original_print(location, *args, **kwargs)


# builtins.print = traced_print


temp_msg('importing PySide6')
from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QPushButton, QApplication, QSplitter, QVBoxLayout, QDockWidget, QMessageBox
from PySide6.QtGui import QGuiApplication, Qt
from PySide6.QtCore import QSettings, QObject, QTimer, Signal, QThread

temp_msg(f'------------------ loaded libraries: {time.monotonic()-t:.8f} ------------------', newline=True,done=True)
t=time.monotonic()

temp_msg(f'------------------ loading PlotArea:  ----------------------------', newline=True)
from Python.app.ui.plot_area import PlotAreas

temp_msg(f'------------------ loaded PlotArea:  {time.monotonic()-t:.8f} ------------------', newline=True,done=True)
t=time.monotonic()

temp_msg(f'------------------ loading sidebar:   ----------------------------', newline=True)
from Python.app.ui.sidebar import SidebarView, SidebarMeasure
from Python.app.Measurements.detection import Handler_MH150
t_sidebar = time.monotonic()-t
if t_sidebar<10:
    temp_msg(f'------------------ loaded sidebar:   {t_sidebar:.8f} ------------------', newline=True,done=True)
else:
    temp_msg(f'------------------ loaded sidebar:   {t_sidebar:.7f} ------------------', newline=True,done=True)

t=time.monotonic()
temp_msg(f'------------------ loading toolbar:   ----------------------------', newline=True)
from Python.app.ui.toolbar import Toolbar

temp_msg(f'------------------ loaded toolbar:   {time.monotonic()-t:.8f} ------------------', newline=True,done=True)
t=time.monotonic()



from Python.app.Measurements.Fake_instruments import *
# from pyHegel.pyHegel import instruments

try: from amc_api_python import AMC
except ImportError as e: print(e)


try: from snAPI.Main import *
except ImportError as e: print(e)

from Python.app.ui.graphs import SpectrometerGraph
from Python.app.Measurements.devices import DeviceManager
from Python.app.Measurements.workers import SciPyLoader
t=time.monotonic()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.statusBar().showMessage(f"[{datetime.now().strftime('%H:%M:%S')}] Opening application.")
        self.meas_mode = 'fake'  # 'fake' or 'exp'
        self.setWindowTitle("PL ViewerV2")
        
        self._scipy_lock = threading.Lock()
        
        self.settings = QSettings(str(Path('data','settings','AppConfig.ini')),QSettings.IniFormat)
        
        self.save_folder=Path(self.settings.value("Filepaths/save_folder",r"C:"))
        self.session_number = self._get_session_number()
        self.measure_number = -1
        print(f"Session #{self.session_number}")
        self.close_attempts= 0
        
        self.selected_files = {}
        self.datasets = {}
        self.fit_results = {}

        self.device_manager = DeviceManager(
            meas_mode=self.meas_mode,
            status_callback=lambda message: self.statusBar().showMessage(
                f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
            ),
        )

        self.measurement_mode_on = False
        # Device graphs
        self.graph_spectrometer = None
        self.graph_rate_graph = None
        self.graphs_scan={}
        self.move_panel_is_open = False
        
        #Devices
        self.device_spectrometer = None
        self.device_MH150 = None
        self.device_laser = None
        self.device_nanopositionner = None
        self.device_ESP300 = None
        self.graph_windows = {}

        central = QWidget()
        self.setCentralWidget(central)
        self.main_layout = QHBoxLayout(central)
        self.layout = QSplitter(Qt.Horizontal)

        self.plot_areas = PlotAreas(self)  
        self.toolbar = Toolbar(self)  

        self.plot_area = self.plot_areas.currentWidget()
        self.plot_area_index = str(self.plot_areas.currentIndex())
        
        self.dock_sidebar = DockedSidebar(self)
        self.sidebar = QStackedWidget()
        
        self.sidebar_view = SidebarView(self)
        self.sidebar_measure = SidebarMeasure(self)
        
        self.sidebar.addWidget(self.sidebar_view)  # index 0
        self.sidebar.addWidget(self.sidebar_measure) 
        
        self.dock_sidebar.setWidget(self.sidebar)
        

        self.addDockWidget(Qt.LeftDockWidgetArea,self.dock_sidebar)
        self.layout.addWidget(self.plot_areas)
        self.layout.addWidget(self.toolbar)
        # self.layout.setSizes([150, 800,100])  # default pixel widths, sidebar, plot area, toolbar
        self.main_layout.addWidget(self.layout)
        self._restore_geometry()
        QTimer.singleShot(500, self.ensure_scipy_loaded)

    def _restore_geometry(self):
        geometry = self.settings.value("main_window/windowGeometry", None)
        if geometry is not None:
            self.restoreGeometry(geometry)
        else:
            self.resize(1200, 800)

        window_state = self.settings.value("main_window/windowState", None)
        if window_state is not None:
            self.restoreState(window_state)

        splitter_size = self.settings.value("main_window/splitterSizes", None)
        if splitter_size is not None:
            self.layout.restoreState(splitter_size)

    def meas_nb(self):
        self.measure_number+=1
        return self.measure_number

    def _get_session_number(self):
        today_str = date.today().isoformat()
        last_date = self.settings.value("last_launch_date", "")
        count = int(self.settings.value("session_count", 0))

        if last_date == today_str:
            count += 1
        else:
            count = 1
            self.settings.setValue("last_launch_date", today_str)

        self.settings.setValue("session_count", count)
        return count
        
    def ensure_scipy_loaded(self):
        if getattr(self, "_scipy_loaded", False):
            return

        self.statusBar().showMessage(
            f"[{datetime.now().strftime('%H:%M:%S')}] Loading SciPy."
        )

        self._scipy_loading = True
        self._scipy_thread = QThread(self)
        self._scipy_thread.setObjectName("SciPy loader")
        self._scipy_loader = SciPyLoader()
        self._scipy_loader.moveToThread(self._scipy_thread)

        self._scipy_thread.started.connect(self._scipy_loader.run)
        self._scipy_loader.loaded.connect(self._scipy_loaded_callback)
        self._scipy_loader.failed.connect(self._scipy_failed_callback)
        
        self._scipy_loader.finished.connect(self._scipy_thread.quit)
        self._scipy_loader.finished.connect(self._scipy_loader.deleteLater)
        self._scipy_thread.finished.connect(self._scipy_thread.deleteLater)
        self._scipy_thread.finished.connect(lambda:self._clear_scan_refs("_scipy_loader","_scipy_thread"))

        self._scipy_thread.start()
        
    def _clear_scan_refs(self, worker = None, thread = None, object = None):
        object = self if object is None else object
        if isinstance(worker,str):
            setattr(object,worker,None)
        if isinstance(thread,str):
            setattr(object,thread,None)

    def _scipy_loaded_callback(self, modules):
        with self._scipy_lock:
            self._scipy_modules = modules
            self._scipy_loaded = True
            self._scipy_loading = False

        self.statusBar().showMessage(
            f"[{datetime.now().strftime('%H:%M:%S')}] SciPy loaded successfully."
        )

    def _scipy_failed_callback(self, error):
        self._scipy_loading = False
        self.statusBar().showMessage(
            f"[{datetime.now().strftime('%H:%M:%S')}] SciPy loading failed: {error}"
        )
    
    def _stop_workers(self, timeout_ms=5000):
        measure = self.sidebar_measure
        nano = measure.UI_NanoPos

        workers = [
            getattr(measure.UI_MH150, "_cont_worker", None),
            getattr(measure.UI_AndorCamera, "_worker", None),
            getattr(measure.UI_AndorSpectro, "_worker", None),
            getattr(measure.UI_Scan, "_scan_worker", None),
            getattr(measure.UI_FilterWheel, "_esp300_worker", None),
            getattr(measure.UI_PowerMeter, "_cont_worker", None),
            getattr(self, "_scipy_loader", None),
        ]
        workers.extend(getattr(nano, "_cont_worker", {}).values())
        workers.extend(getattr(nano, "_param_worker", {}).values())

        # Continuous readers and scans provide cooperative stop methods.
        for worker in workers:
            if worker is None:
                continue
            stop = getattr(worker, "stop", None)
            request_stop = getattr(worker, "request_stop", None)
            if callable(stop):
                stop()
            elif callable(request_stop):
                request_stop()

        threads = [
            getattr(self, "_scipy_thread", None),
            getattr(measure.UI_MH150, "_cont_thread", None),
            getattr(measure.UI_AndorCamera, "_thread", None),
            getattr(measure.UI_AndorSpectro, "_thread", None),
            getattr(measure.UI_Scan, "_scan_thread", None),
            getattr(measure.UI_FilterWheel, "_esp300_thread", None),
            getattr(measure.UI_PowerMeter, "_cont_thread", None),
            getattr(measure.UI_PowerMeter, "_thread", None),
            getattr(measure.UI_Laser, "_thread", None),
        ]
        threads.extend(getattr(nano, "_cont_thread", {}).values())
        threads.extend(getattr(nano, "_param_thread", {}).values())

        unique_threads = {thread for thread in threads if thread is not None}

        all_stopped = True

        for thread in unique_threads:
            try:
                name = thread.objectName() or f"unnamed thread ({thread})"
                if thread.isRunning():
                    print(f"Requesting thread shutdown: {name}")
                    thread.quit()
            except RuntimeError:
                # The QThread's C++ object was already deleted
                continue

        for thread in unique_threads:
            try:
                name = thread.objectName() or f"unnamed thread ({thread})"
                stopped = not thread.isRunning() or thread.wait(timeout_ms)
                print(f"Thread {name}: {'stopped' if stopped else 'STILL RUNNING'}")
                all_stopped = all_stopped and stopped
            except RuntimeError:
                # A finished thread may be deleted between the loops
                continue

        return all_stopped

    def closeEvent(self, event):
        if not self._stop_workers():
            if self.close_attempts<3:
                self.close_attempts+=1
                self.statusBar().showMessage(
                    f"A worker is still running. Wait for it to finish, then close again ({self.close_attempts})."
                )
                
                QMessageBox.critical(
                    self,
                    "Could not close app",
                    f"Could not close app, a worker is still running.\nAttempt {self.close_attempts}/3 before forcing close which may lose data.",
                )
                event.ignore()
                return
            self.statusBar().showMessage(
                "A worker is still running. Forcing close, this may lose data."
            )

        if self.measurement_mode_on:
            self.device_manager.disconnect_all_devices()

        self.settings.setValue("main_window/windowGeometry", self.saveGeometry())
        self.settings.setValue("main_window/windowState", self.saveState())
        self.settings.setValue("main_window/splitterSizes", self.layout.saveState())
        self.settings.sync()

        app = QApplication.instance()
        if app is not None:
            for window in app.topLevelWidgets():
                if window is not self:
                    window.close()

        event.accept()
    
        
    def start_measurement_mode(self):
        if not self.measurement_mode_on:
            self.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Starting LabScan.")
            btn_meas = QPushButton("Lab Scan")
            btn_meas.clicked.connect(self.swap_sidebars)
            self.sidebar_view.top_layout.addWidget(btn_meas)
            self.measurement_mode_on = True
            
            self.sidebar.setCurrentIndex(1) 
        else:
            self.sidebar.setCurrentIndex(1)
            return 
        
        self.device_manager.connect_all_devices()
        
        if self.device_manager.devices.get("nanopositionner") is not None:
            self.sidebar_measure.UI_NanoPos.refresh_initial_values()
        if self.device_manager.devices.get("MH150") is not None:
            self.sidebar_measure.UI_MH150.refresh_initial_values()
        if self.device_manager.devices.get("TaikoPDLM1") is not None:
            self.sidebar_measure.UI_Laser.refresh_initial_values()
        if self.device_manager.devices.get("ESP300") is not None:
            self.sidebar_measure.UI_FilterWheel.refresh_initial_values()
        if self.device_manager.devices.get("PM100A") is not None:
            self.sidebar_measure.UI_PowerMeter.refresh_initial_values()
        if self.device_manager.devices.get("Andor Spectro") is not None:
            self.sidebar_measure.UI_AndorSpectro.refresh_initial_values()
            self.sidebar_measure.UI_AndorCamera.refresh_initial_values()



    def swap_sidebars(self):
        curr_idx = self.sidebar.currentIndex()
        goto_idx = (curr_idx+1)%2
        self.sidebar.setCurrentIndex(goto_idx) 
        if goto_idx == 0:
            self.sidebar_view.refresh_tree()
            
    
    
class DockedSidebar(QDockWidget):
    def __init__(self,main_window):
        super().__init__('Sidebar')
        self.setObjectName("dock_sidebar")
        self.main = main_window
        self.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        
    def _toggle_dock(self):
        if self.isFloating():
            self.setFloating(False)
        else:
            self.setFloating(True)