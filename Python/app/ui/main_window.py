import time
import inspect
t=time.time()
from datetime import date, datetime
from pathlib import Path
import os, signal, sys

def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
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
from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QPushButton, QApplication, QSplitter, QVBoxLayout, QDockWidget
from PySide6.QtGui import QGuiApplication, Qt
from PySide6.QtCore import QSettings, QObject, Signal
sys.stdout.write('\r\033[K\033[F\033[K')
print(f'------------------ loaded libraries: {time.time()-t:.8f} ------------------')

t=time.time()

print(f'------------------ loading PlotArea:  ----------------------------',end = '\r')
from Python.app.ui.plot_area import PlotAreas
sys.stdout.write('\r\033[K\033[F\033[K')
print(f'------------------ loaded PlotArea:  {time.time()-t:.8f} ------------------')
t=time.time()

print(f'------------------ loading sidebar:   ----------------------------')
print('', end='')
from Python.app.ui.sidebar import SidebarView, SidebarMeasure
from Python.app.Measurements.detection import Handler_MH150
sys.stdout.write('\r\033[K\033[F\033[K')
print(f'------------------ loaded sidebar:   {time.time()-t:.8f} ------------------')

t=time.time()
print(f'------------------ loading toolbar:   ----------------------------',end = '\r')
from Python.app.ui.toolbar import Toolbar
print(f'------------------ loaded toolbar:   {time.time()-t:.8f} ------------------')
t=time.time()



from Python.app.Measurements.Fake_instruments import *
from pyHegel.pyHegel import instruments

try: from amc_api_python import AMC
except ImportError as e: print(e)


try: from snAPI.Main import *
except ImportError as e: print(e)

from Python.app.ui.graphs import SpectrometerGraph

t=time.time()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.meas_mode = 'exp'
        self.setWindowTitle("PL ViewerV2")
        
        self.settings = QSettings(str(Path('data','settings','AppConfig.ini')),QSettings.IniFormat)
        
        self.save_folder=Path(self.settings.value("Filepaths/save_folder",r"C:"))
        self.session_number = self._get_session_number()
        self.measure_number = -1
        print(f"Session #{self.session_number}")
        
        self.selected_files = {}
        self.datasets = {}
        self.fit_results = {}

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

    def _restore_geometry(self):
        geometry = self.settings.value("main_window/windowGeometry",None)
        if geometry is not None:
            self.restoreGeometry(geometry)
        else:
            self.resize(1200, 800)
            
        splitter_size = self.settings.value("main_window/splitterSizes",None)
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
    
    def closeEvent(self, event):
        print(f'Closing Python.app. Runtime: {time.time()-t:.3f} s')
        self.settings.setValue("main_window/windowGeometry", self.saveGeometry())
        self.settings.setValue("main_window/splitterSizes", self.layout.saveState())
        self.settings.sync()
        QApplication.closeAllWindows()
        super().closeEvent(event)
        os.kill(os.getpid(), signal.SIGINT)
        
    def start_measurement_mode(self):
        # ------------ imports for measurement mode ------------
        
        if not self.measurement_mode_on:
            self.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Starting LabScan.")
            btn_meas = QPushButton("Lab Scan")
            btn_meas.clicked.connect(self.swap_sidebars)
            self.sidebar_view.top_layout.addWidget(btn_meas)
            self.measurement_mode_on = True
            
            self.sidebar.setCurrentIndex(1) 
            
        # ----- Spectrometer 
        # if self.graph_spectrometer is None:
        #     self.graph_spectrometer = SpectrometerGraph(self)
        #     self.graph_spectrometer.show()
        
        if self.device_spectrometer == None:
            #if self.meas_mode =='fake':
            self.device_spectrometer = Fake_spectrometer()
            
        # ----- MultiHarp
        if self.device_MH150 == None:
            if self.meas_mode =='fake':
                self.device_MH150 = Handler_MH150(Fake_MH150())
            elif self.meas_mode == 'exp':
                try:
                    sn=snAPI()
                    sn.getDevice()
                    # sn.closeDevice()
                    # time.sleep(0.5)
                    # sn.getDevice()
                    sn.initDevice(MeasMode.T2)
                    sn.loadIniConfig(r"C:\Codes\Picoquant\snAPI_configs\channels_config.ini")
                    self.device_MH150 = sn.device
                except Exception as e:
                    print(e)
                    
                    
        # ----- Laser
        if self.device_laser == None:
            if self.meas_mode =='fake':
                self.device_laser = Fake_laser()
            elif self.meas_mode == 'exp':
                try:
                    self.device_laser = instruments.picoQuant.PicoQuant_Taiko_PDL_M1()
                except Exception as e:
                    print(e)
            
        # ----- Fake_NanoPositionner
        if self.device_nanopositionner == None:
            if self.meas_mode =='fake':
                self.device_nanopositionner = Fake_NanoPositionner()
            elif self.meas_mode == 'exp':
                try:
                    amc_address = "amc100num-a01-0248.local"
                    self.device_nanopositionner = AMC.Device(amc_address)
                    self.device_nanopositionner.connect()
                    print(self.device_nanopositionner.status.getFullCombinedStatus(0))
                    print(self.device_nanopositionner.about.getInstalledPackages())
                except Exception as e:
                    print(e)
            
        # ----- Fake_ESP300
        if self.device_ESP300 == None:
            self.device_ESP300 = Fake_ESP300()



    def swap_sidebars(self):
        curr_idx = self.sidebar.currentIndex()
        goto_idx = (curr_idx+1)%2
        self.sidebar.setCurrentIndex(goto_idx) 
        if goto_idx == 0:
            self.sidebar_view.refresh_tree()
            
    
    
class DockedSidebar(QDockWidget):
    def __init__(self,main_window):
        super().__init__('Sidebar')
        self.main = main_window
        self.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        
    def _toggle_dock(self):
        if self.isFloating():
            self.setFloating(False)
        else:
            self.setFloating(True)
            