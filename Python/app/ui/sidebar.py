import configparser
import subprocess
from pathlib import Path
import sys
import time
from time import perf_counter
import re
import locale
from collections import deque
import traceback
locale.setlocale(locale.LC_ALL, 'fr_FR.UTF-8')
from datetime import datetime


def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()

temp_msg('importing numpy')
import numpy as np

temp_msg('importing serial')
import serial

temp_msg('importing PySide6')
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QAbstractItemView,
    QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem, QSizePolicy, QFileSystemModel, QFrame, QMessageBox, QCheckBox, QTableWidgetItem, QTableWidget, QAbstractScrollArea, QHeaderView, QScrollArea, QTextEdit, QButtonGroup, QApplication, QSpinBox, QMenu, QGridLayout, QStyle, QTabWidget
)
from PySide6.QtCore import Qt, QDir, QSortFilterProxyModel, QSettings, QThread, QObject, Signal, QMimeData, QPoint, QTimer
from PySide6.QtGui import QBrush, QPalette, QColor, QColorConstants, QIcon, QDrag, QPixmap, QIntValidator

temp_msg('loading app processing funcs 0/8')
from Python.app.Processing.data_import import Data_Set_Import
temp_msg('loading app processing funcs 1/8')
from Python.app.Processing.misc import browse
temp_msg('loading app processing funcs 2/8')
from Python.app.Processing.io import create_file_header
temp_msg('loading app processing funcs 3/8')
from Python.app.ui.tools import resize_table_to_contents, RevertableLineEdit, LabeledLineEdit, NoScrollSpinBox, MyQComboBox, DraggableFrame, ReorderableContainer, LightIndicator, HoverColorDelegate
temp_msg('loading app processing funcs 4/8')
from Python.app.ui.graphs import SpectrometerGraph, RateGraph, ScanPlot1D, ScanPlot2D
temp_msg('loading app processing funcs 5/8')
from Python.app.ui.DialogWindow import MovePanel
temp_msg('loading app processing funcs 6/8')
from Python.app.Measurements.devices import Scanner
temp_msg('loading app processing funcs 7/8')
from Python.app.Measurements.workers import CommWorker, MeasureWorker, ContinuousReadWorker, ScanWorker, SetParamWorker, VisaWorker, CameraTemperatureWorker

from pyHegel.pyHegel import commands as cmds # pyright: ignore[reportMissingImports]






class SidebarView(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        
        self.path=Path(self.main.settings.value("Filepaths/last_folder","C:"))
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setAlignment(Qt.AlignTop)

        # path input
        self.top_layout = QHBoxLayout()
        
        self.btn_dock_toggle = QPushButton()
        icon = QIcon()
        icon.addFile(str(Path("data","assets","window-dock-undock.svg")))
        self.btn_dock_toggle.setIcon(icon)
        self.btn_dock_toggle.setFixedWidth(25)
        self.btn_dock_toggle.clicked.connect(self.main.dock_sidebar._toggle_dock)
        
        self.top_layout.addWidget(self.btn_dock_toggle)
        self.path_input = RevertableLineEdit()
        self.path_input.setStyleSheet('font-size: 10pt;')
        self.path_input.setPlaceholderText("Enter path...")
        # self.path_input.returnPressed.connect(self._set_path)
        self.path_input.editingFinished.connect(self._set_path)
        self.top_layout.addWidget(QLabel("Browse Files"))
        
        
        
        layout.addLayout(self.top_layout)
        
        layout_top = QHBoxLayout()
        btn_refresh = QPushButton()
        icon_refresh = QIcon()
        icon_refresh.addFile(str(Path("data","assets","refresh.svg")))
        btn_refresh.setIcon(icon_refresh)
        btn_refresh.setFixedWidth(30)
        btn_refresh.clicked.connect(self.refresh_tree)
        layout_top.addWidget(btn_refresh)
        layout_top.addWidget(self.path_input)
        layout.addLayout(layout_top)
        
        layout_btn = QHBoxLayout()
        
        btn_return = QPushButton("  📁 ..")
        btn_return.setStyleSheet("text-align: left")
        btn_return.clicked.connect(self.return_folder)
        
        btn_meas = QPushButton("Open meas.txt")
        btn_meas.clicked.connect(self._open_meas)

        layout_btn.addWidget(btn_return)
        layout_btn.addWidget(btn_meas)
        layout.addLayout(layout_btn)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.NoSelection)
        self.tree.setSelectionMode(QAbstractItemView.NoSelection)
        self.tree.setMouseTracking(True)
        self.tree.viewport().setMouseTracking(True)
        self.tree.viewport().setAttribute(Qt.WA_Hover, True)
        self.tree.setItemDelegate(HoverColorDelegate(self.tree))
        self.tree.setStyleSheet("""
            QTreeWidget {
                font-size: 10pt;
            }
        """)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_tree_context_menu)
        self.populate_tree(self.path)
        
        self.tree.itemClicked.connect(self._item_clicked)
        
        
        
        layout.addWidget(self.tree)

        # selected files label
        layout.addWidget(QLabel("Selected Files"))
        self.selected_label = QLabel("No files selected")
        self.selected_label.setWordWrap(True)
        self.selected_label.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(self.selected_label)

        # plot + clear buttons
        btn_row = QWidget()
        btn_layout = QHBoxLayout(btn_row)
        btn_layout.setContentsMargins(0, 0, 0, 0)

        clear_btn = QPushButton("✕")
        clear_btn.setFixedWidth(30)
        clear_btn.clicked.connect(self._clear_selection)

        btn_layout.addWidget(clear_btn)
        layout.addWidget(btn_row)
        
        self.auto_refresh = QTimer(self)
        self.auto_refresh.timeout.connect(self.refresh_tree)
        self.auto_refresh.start(30000)
        
        self.trigger_refresh = QTimer(self)
        self.trigger_refresh.setSingleShot(True)
        self.trigger_refresh.timeout.connect(self.refresh_tree)
    
    def return_folder(self):
        self.populate_tree("")
    
    def refresh_tree(self):
        self.populate_tree(self.path)
        
    
    def populate_tree(self, path):
        if path:
            self.path = Path(path)
        else:
            self.path = self.path.parent

        files = browse(self.path)
        self.tree.clear()

        self._tree_items_by_path = {}

        for file in files:
            item = QTreeWidgetItem([file["name"]])
            item.setData(0, Qt.UserRole, file["path"])
            item.setData(0, Qt.UserRole + 1, file["is_dir"])

            if not file["is_dir"]:
                self._tree_items_by_path[file["path"]] = item
                item.setData(0, Qt.UserRole + 2, False)

            self.tree.addTopLevelItem(item)

        self._highlight_selected_files()

    def _highlight_selected_files(self):
        current_folder = self.path

        for filepath in self.main.selected_files[self.main.plot_area_index]:
            selected_path = Path(filepath)

            if selected_path.parent != current_folder:
                continue

            item = self._tree_items_by_path.get(
                selected_path
            )

            if item is not None:
                item.setData(0, Qt.UserRole + 2, True)
                item.setBackground(0, QBrush(Qt.blue))

            
    def _set_path(self):
        path = self.path_input.text()
        if QDir(path).exists():
            self.populate_tree(path)
            
    def _item_clicked(self, item):
        timings = {}
        
        start = perf_counter()
        path = str(item.data(0, Qt.UserRole))
        is_dir = item.data(0, Qt.UserRole + 1)
        if is_dir:
            self.populate_tree(path)
            self.main.settings.setValue("Filepaths/last_folder", rf"{path}")
        else:
            if path in self.main.selected_files[self.main.plot_area_index]:
                # self.main.selected_files[self.main.plot_area_index].remove(path)
                # dataset = self.main.datasets.pop(path)
                self.main.plot_area.remove(path)
                item.setData(0, Qt.UserRole + 2, False)
                item.setBackground(0, QBrush())
            else:
                try:
                    dataset = Data_Set_Import(path)
                    
        
                    timings["Data_Set_Import"] = perf_counter() - start
                except Exception as e:
                    print(f'Error importing dataset: {path}.\n{e}')
                    return
                start = perf_counter()
            
                self.main.selected_files[self.main.plot_area_index].append(path)
                self.main.datasets[path] = dataset
                self.main.plot_area.manager.add(dataset)
                timings["pre-add"] = perf_counter() - start
                self.main.plot_area.add(path, dataset,timings = timings)
                item.setData(0, Qt.UserRole + 2, True)
                item.setBackground(0, QBrush(Qt.blue))
        

    def _show_tree_context_menu(self, position):
        item = self.tree.itemAt(position)
        if item is None:
            return

        path = str(item.data(0, Qt.UserRole))
        is_dir = item.data(0, Qt.UserRole + 1)

        if is_dir:
            return

        menu = QMenu(self.tree)
        open_action = menu.addAction("Open File")
        action = menu.exec(self.tree.viewport().mapToGlobal(position))

        if action == open_action:
            self._open_in_notepad(path)
        
    def _open_in_notepad(self, path):
        path = Path(path)

        if not path.is_file():
            QMessageBox.warning(self, "File not found", str(path))
            return

        try:
            subprocess.Popen(
                ["notepad.exe", str(path)],
                cwd=str(path.parent),
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "Unable to open file",
                f"Could not open {path.name}:\n{error}",
            )
        
    def _clear_selection(self):
        self.main.plot_area.remove_all()
        self.main.selected_files[self.main.plot_area_index] = []
        self.refresh_tree()

    def _open_meas(self):
        path_meas = self.path.joinpath(str(self.path.name)+" measurements.txt")
        if not path_meas.exists():
            print('File not found at: ',path_meas)
            return
        print('Opening: ',path_meas)
        pid = subprocess.Popen(['notepad.exe', str(path_meas)]).pid

     
            
class SidebarMeasure(QScrollArea):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        
        self.FAKE = True
        self._build()

    def _build(self):
        
        self.setStyleSheet("""
            QScrollBar:vertical {
                background: transparent;
                width: 12px;
                margin: 2px 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(160, 160, 160, 0.7);
                min-height: 24px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(200, 200, 200, 0.9);
                width: 12px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
                height: 0px;
            }
        """)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(4, 4, 4, 4)

        self.top_layout = QHBoxLayout()

        self.btn_dock_toggle = QPushButton()
        icon = QIcon()
        icon.addFile(str(Path("data", "assets", "window-dock-undock.svg")))
        self.btn_dock_toggle.setIcon(icon)
        self.btn_dock_toggle.setFixedWidth(25)
        self.btn_dock_toggle.clicked.connect(
            self.main.dock_sidebar._toggle_dock
        )

        self.top_layout.addWidget(self.btn_dock_toggle)
        self.top_layout.addStretch()

        btn_view_sidebar = QPushButton("File Browser")
        btn_view_sidebar.clicked.connect(self.main.swap_sidebars)
        self.top_layout.addWidget(btn_view_sidebar)

        self.layout.addLayout(self.top_layout)

        # Only the device container scrolls.
        self.container = ReorderableContainer()
        self.container.setObjectName("sidebarMeasureContainer")
        self.container.setStyleSheet(
            "#sidebarMeasureContainer > QFrame { "
            "border: 2px solid #4d4d4d; border-radius: 4px; }"
        )

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.container)
        self.layout.addWidget(self.scroll_area, 1)
        
        self.UI_MH150 = UI_MH150(self.main,"MH150")
        self.add_device_ui(self.UI_MH150)
        
        self.UI_Scan = UI_Scan(self.main,"Scan")
        self.add_device_ui(self.UI_Scan)
        
        self.UI_NanoPos = UI_NanoPos(self.main,'NanoPos')
        self.add_device_ui(self.UI_NanoPos)
        
        self.UI_Laser = UI_Laser(self.main,'Laser')
        self.add_device_ui(self.UI_Laser)
        
        self.UI_PowerMeter = UI_PowerMeter(self.main,'PowerMeter')
        self.add_device_ui(self.UI_PowerMeter)
        
        self.UI_FilterWheel = UI_FilterWheel(self.main,'FilterWheel')#check self.main
        self.add_device_ui(self.UI_FilterWheel)
        
        self.UI_AndorCamera = UI_AndorCamera(self.main,'Andor Camera')
        self.add_device_ui(self.UI_AndorCamera)
        
        self.UI_AndorSpectro = UI_AndorSpectro(self.main,'Andor Spectro')#check self.main
        self.add_device_ui(self.UI_AndorSpectro)
        
        self.container.restore_order()
        
    def add_device_ui(self,dev_ui):
        self.container.add_frame(dev_ui)

#************************ UI Widgets for instruments/commands ************************#


class UI_MH150(DraggableFrame):    
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window

        self.setFrameShape(QFrame.StyledPanel)
        


        self._build()
        
    def _build(self):
        
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        layer0 = QHBoxLayout()
        
        layer0.addWidget(QLabel('MultiHarp150'))
        
        self.btn_connect = LightIndicator("Con.")
        self.btn_connect.setLayoutDirection(Qt.RightToLeft)
        self.btn_connect.setToolTip("Connect/Disconnect")
        
        self.btn_connect.toggled.connect(self.connect_toggle)
        
        layer0.addStretch()
        layer0.addWidget(self.btn_connect)
        
        
        layer1 = QHBoxLayout()
        
        self.btn_read_cont = QCheckBox('Read Cont.')        
        self.btn_read_cont.toggled.connect(self.on_continuous_toggled)
        self.btn_rate_graph = QCheckBox('Rate Graph')        
        self.btn_rate_graph.toggled.connect(self.rate_graph_toggle)
        
        self.label_sync = QLabel("Sync Rate: -")
        
        
        layer1.addWidget(self.btn_read_cont)
        layer1.addWidget(self.btn_rate_graph)
        layer1.addWidget(self.label_sync)
        
        layer2 = QHBoxLayout()
        
        self.label_counts1 = QLabel("Ch1: -")
        self.label_counts2 = QLabel("Ch2: -")
        self.label_counts3 = QLabel("Ch3: -")
        self.label_counts4 = QLabel("Ch4: -")
        self.label_countst = QLabel("Total: -")
        layer2.addWidget(self.label_counts1)
        layer2.addWidget(self.label_counts2)
        layer2.addWidget(self.label_counts3)
        layer2.addWidget(self.label_counts4)
        layer2.addWidget(self.label_countst)
        

        layer3 = QHBoxLayout()
        
        self.btn_save_hist = QCheckBox('Save')  
        self.btn_cont_acq_trpl = QCheckBox('Cont. Acq.')  

        self.btn_measure = QPushButton('Acq. Hist.') 
        self.btn_measure.setCheckable(True)
        self.btn_measure.setFixedWidth(80)
        self.btn_measure.setStyleSheet("QPushButton:checked { background-color: red }"
                                       "QPushButton {background-color: darkGreen}")       
        self.btn_measure.toggled.connect(self.start_trpl)
        self.label_trpl_remaining = QLabel('Remaining: ---:-- s')  

        layer3.addWidget(self.btn_measure)
        layer3.addWidget(self.btn_save_hist)
        layer3.addWidget(self.btn_cont_acq_trpl)
        layer3.addStretch()
        layer3.addWidget(self.label_trpl_remaining)
        
        layer4 = QHBoxLayout()

        self.qle_trpl_acq_time_ms = QLineEdit()  
        self.qle_trpl_offset_ns = QLineEdit()  

        layer4.addWidget(QLabel('Acq. Time (ms)'))
        layer4.addWidget(self.qle_trpl_acq_time_ms)
        layer4.addStretch()
        layer4.addWidget(QLabel('Offset (ns)'))
        layer4.addWidget(self.qle_trpl_offset_ns)


        rates_page = QWidget()
        rates_page.setStyleSheet("background-color: #1E1E1E;")
        rates_layout = QVBoxLayout(rates_page)
        rates_layout.addLayout(layer0)
        rates_layout.addLayout(layer1)
        rates_layout.addLayout(layer2)
        root_layout.addWidget(rates_page)

        tabs = QTabWidget(self)
        tabs.setStyleSheet("""
            QTabWidget::pane {
                background-color: #1E1E1E;
            }
            QTabBar::tab {
                background-color: #454545;
                border: 2px solid #454545;
                color: white;
                padding: 5px 10px;
            }
            QTabBar::tab:selected {
                background-color: #1E1E1E;
                border: 2px solid #454545;
            }
        """)

        trpl_page = QWidget()
        trpl_page.setStyleSheet("background-color: #1E1E1E;")
        trpl_layout = QVBoxLayout(trpl_page)
        trpl_layout.addLayout(layer3)
        trpl_layout.addStretch()
        trpl_layout.addLayout(layer4)
        tabs.addTab(trpl_page, "TRPL")

        g2_page = QWidget()
        g2_page.setStyleSheet("background-color: #1E1E1E;")
        g2_layout = QVBoxLayout(g2_page)
        g2_layout.addWidget(QLabel("g2"))
        g2_layout.addStretch()
        tabs.addTab(g2_page, "  g2  ")

        root_layout.addWidget(tabs)

    def connect_toggle(self, checked):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        try:
            if checked:
                device_manager.connect_device("MH150")
            else:
                self.btn_read_cont.blockSignals(True)
                self.btn_read_cont.setChecked(False)
                self.btn_read_cont.blockSignals(False)
                self._stop_continuous_read()
                device_manager.disconnect_device("MH150")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "MH150 error",
                f"Failed to {'connect' if checked else 'disconnect'}: {exc}",
            )
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(not checked)
            self.btn_connect.blockSignals(False)
            return

    def start_trpl(self):
        return

    def on_continuous_toggled(self, checked):
        if checked:
            self._start_continuous_read()
            if self.main.graph_rate_graph:
                self.main.graph_rate_graph.graph.resume()
        else:
            self._stop_continuous_read()
            if self.main.graph_rate_graph:
                self.main.graph_rate_graph.graph.pause()
                
    def rate_graph_toggle(self,checked):
        if checked:
            self.main.graph_rate_graph = RateGraph(self.main,parent = self,channels = (3,4))
            self.main.graph_rate_graph.show()
        else:
            if self.main.graph_rate_graph:
                self.main.graph_rate_graph.close()
                self.main.graph_rate_graph = None
            
    def _start_continuous_read(self):
        
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        
        device = device_manager.devices.get("MH150")
        
        
        if device is None:  
            QMessageBox.warning(
                self,
                "MH150 error",
                "MultiHarp 150 not found.",
            )
            self.btn_read_cont.blockSignals(True)
            self.btn_read_cont.setChecked(False)
            self.btn_read_cont.blockSignals(False)
            return
        
        if hasattr(self, '_cont_thread') and self._cont_thread is not None and self._cont_thread.isRunning():
            return
        

        self._cont_thread = QThread()
        self._cont_thread.setObjectName("MH150 Continuous Read Worker")
        self._cont_worker = ContinuousReadWorker(device.countRates, interval_ms=500)
        self._cont_worker.moveToThread(self._cont_thread)

        self._cont_thread.started.connect(self._cont_worker.run)
        self._cont_worker.reading.connect(self._on_continuous_reading)
        self._cont_worker.error.connect(self._on_continuous_error)

        self._cont_worker.finished.connect(self._cont_thread.quit)
        self._cont_worker.finished.connect(self._cont_worker.deleteLater)
        self._cont_thread.finished.connect(self._cont_thread.deleteLater)

        self._cont_thread.finished.connect(self._clear_cont_refs)
        self._cont_thread.start()

    def _stop_continuous_read(self):
        if hasattr(self, '_cont_worker'):
            if self._cont_worker is not None:
                self._cont_worker.stop()
        

    def _on_continuous_reading(self, value):
        self.val = value
        self.label_countst.setText(f"Total: {self.val[-1]:n}")
        self.label_counts1.setText(f"Ch1: {self.val[1]:n}")
        self.label_counts2.setText(f"Ch2: {self.val[2]:n}")
        self.label_counts3.setText(f"Ch3: {self.val[3]:n}")
        self.label_counts4.setText(f"Ch4: {self.val[4]:n}")
        self.label_sync.setText(f"Sync Rate: {self.val[0]/1e6:2g}E6")
        if self.btn_rate_graph.isChecked():
            if self.main.graph_rate_graph is not None:
                self.main.graph_rate_graph.add_data(self.val)

    def _on_continuous_error(self, message):
        QMessageBox.critical(self, "Measurement error", message)
        self.btn_read_cont.setChecked(False)
        
    def _clear_cont_refs(self):
        self._cont_thread = None
        self._cont_worker = None

    def _graph_closed(self):
        self.btn_rate_graph.blockSignals(True)
        self.btn_rate_graph.setChecked(False)
        self.btn_rate_graph.blockSignals(False)
        self.main.graph_power_graph = None

    def refresh_initial_values(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("MH150")
        if device is not None:
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(True)
            self.btn_connect.blockSignals(False)

class UI_AndorCamera(DraggableFrame): 
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window
        self.setFrameShape(QFrame.StyledPanel)
        
        self._thread = None
        self._worker = None
        self.file_path = None
        self._worker_temp = None
        self._thread_temp = None
        self.val = None
        self.cont_reading = False
        
        self._cont_worker = None
        self._cont_thread = None
        
        self._build()
        
        
    def _build(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(5)
        self.layout.setContentsMargins(5, 1, 5, 1)
        
        
        layer0 = QHBoxLayout()
        layer0.addWidget(QLabel('Andor iDus'))
        
        layer0.addStretch()
        
        self.btn_connect = LightIndicator("Con.")
        self.btn_connect.setLayoutDirection(Qt.RightToLeft)
        self.btn_connect.setToolTip("Connect/Disconnect")
        
        self.btn_connect.toggled.connect(self.connect_toggle)
        layer0.addWidget(self.btn_connect)
        
        
        self.btn_measure = QPushButton('Acquire') 
        self.btn_measure.setCheckable(True)
        self.btn_measure.setStyleSheet("QPushButton:checked { background-color: red }"
                                       "QPushButton {background-color: darkGreen}")       
        self.btn_measure.toggled.connect(self.start_measure)
        
        self.lle_tgt_temp = LabeledLineEdit('Tgt temp (\u00b0C)')
        self.lle_tgt_temp.line_edit.setFixedWidth(65)
        self.lle_tgt_temp.line_edit.setText("-80")
        validator = QIntValidator(-100, 20)
        self.lle_tgt_temp.line_edit.setValidator(validator)
        self.lle_tgt_temp.line_edit.editingFinished.connect(self.change_target_temperature)
        self.lle_tgt_temp.setFixedWidth(65)
        
        
        self.lle_cur_temp = LabeledLineEdit('Temp (\u00b0C)')
        self.lle_cur_temp.line_edit.setEnabled(False)
        self.lle_cur_temp.line_edit.setFixedWidth(60)
        self.lle_cur_temp.setFixedWidth(65)
        
        
        self.btn_cont_acq = QCheckBox()
        self.btn_cont_acq.setText('Cont. acq.')
        self.btn_cont_acq.setLayoutDirection(Qt.RightToLeft)
        self.btn_cont_acq.toggled.connect(self.on_continuous_toggled)
        
        self.btn_save = QCheckBox()
        self.btn_save.setText('save')
        self.btn_save.setLayoutDirection(Qt.RightToLeft)
        
        self.btn_save_bg = QCheckBox()
        self.btn_save_bg.setText('save bg')
        self.btn_save_bg.setLayoutDirection(Qt.RightToLeft)
        
        self.acc = NoScrollSpinBox()
        self.acc.setValue(1)
        self.acc.setToolTip('Number of accumulations')
        self.acc.setMaximumWidth(40)
        
        self.lle_t_int_ms = LabeledLineEdit('Int Time (ms)')
        validator = QIntValidator(0, 1e6)
        self.lle_t_int_ms.line_edit.setValidator(validator)
        self.lle_t_int_ms.line_edit.setText("500")
        self.lle_t_int_ms.setFixedWidth(68)
        
        
        self.btn_read_cont = QPushButton('Read. Cont.')
        
        layer1 = QHBoxLayout()
        layer2 = QHBoxLayout()
        
        
        layer1.addWidget(self.btn_measure)
        layer1.addStretch()
        layer1.addWidget(self.lle_cur_temp)
        layer1.addWidget(self.lle_tgt_temp)
        
        
        
        layer2.addWidget(self.btn_cont_acq)
        
        layer2.addStretch()
        layer2.addWidget(self.btn_save)
        layer2.addWidget(self.btn_save_bg)
        
        layer2.addStretch()
        wrapper_save_btns = QVBoxLayout()
        wrapper_save_btns.setSpacing(0)
        wrapper_save_btns.addWidget(self.btn_save)
        wrapper_save_btns.addWidget(self.btn_save_bg)
        layer2.addWidget(self.lle_t_int_ms)
        layer2.addWidget(QLabel('Acc.'))
        layer2.addWidget(self.acc)
        
        self.layout.addLayout(layer0)
        self.layout.addLayout(layer1)
        self.layout.addLayout(layer2)


    def connect_toggle(self, checked):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        try:
            if checked:
                device_manager.connect_device("Andor Spectro")
            else:
                self.btn_read_cont.blockSignals(True)
                self.btn_read_cont.setChecked(False)
                self.btn_read_cont.blockSignals(False)
                self._stop_continuous_read()
                device_manager.disconnect_device("Andor Spectro")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Andor Spectro error",
                f"Failed to {'connect' if checked else 'disconnect'}: {exc}",
            )
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(not checked)
            self.btn_connect.blockSignals(False)
            return


    def start_measure(self, checked = False):
        if not checked or self.cont_reading:
            self._stop_continuous_read()
            self._abort_measure()
            self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Aborting spectrum acquisition.")
            return
        
        if self._thread is not None:
            self._on_measure_finished()
            print('Waiting for spectrometer')
            self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Waiting for spectrometer.")
            return
        
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("Andor Spectro")
        
        
        if device is None:  
            QMessageBox.warning(
                self,
                "Andor Spectro error",
                "Spectrometer not found.",
            )
            return
        
        
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Starting spectrum acquisition.")

        self.btn_measure.setText('Abort')
        
        if self.btn_save.isChecked():
            self.file_path = create_file_header(devices = [], meas_type = "Spectrum", sess_nb=self.main.session_number, meas_nb = self.main.meas_nb())
            
            with open(self.file_path,'a',encoding="utf-8") as file:
                file.write(device_manager.make_header())
        else:
            self.file_path = None
        
        
        if self.main.graph_spectrometer is None:
            self.main.graph_spectrometer = SpectrometerGraph(self.main, parent = self)
            self.main.graph_spectrometer.show()
        else:
            self.main.graph_spectrometer.raise_()
            
        
        device.camera.conf(
            **{
                "read_mode": "full_vertical_binning",
                "exposure_time": int(self.lle_t_int_ms.line_edit.text())/1000.0,
                "acq_mode": "accumulate" if self.acc.value() > 1 else "single_scan",
                "acc_N": self.acc.value()
            }
            )
        
        if self.btn_save_bg.isChecked():
            meas_fn = device.acquire_background
        else:
            meas_fn = device.read_spectrum
        
    
        self._thread = QThread()
        self._thread.setObjectName("Andor iDus Camera Measure Worker")
        self._worker = MeasureWorker(meas_fn)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.completed.connect(self._on_measure_done)
        self._worker.error.connect(self._on_measure_error)

        # cleanup when done
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._clear_refs) 
        self._thread.start()

    def _on_measure_done(self, val):
        self.val = val
        self.main.graph_spectrometer.update_val(self.val)
        self._on_measure_finished()
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Spectrum acquired.")
        if self.file_path is not None:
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
                
            with open(self.file_path, 'a') as f:
                f.write('\n')
                np.savetxt(
                        f,
                        np.column_stack(val),
                        delimiter="\t",
                        header="\t".join(columns),
                        comments="#",          
                        fmt=fmts,   
                    )
            try:
                dataset = Data_Set_Import(self.file_path)
                
            
                self.main.selected_files[self.main.plot_area_index].append(self.file_path)
                self.main.datasets[self.file_path] = dataset
                self.main.plot_area.manager.add(dataset)
                self.main.plot_area.add(self.file_path, dataset)
    
            except Exception as e:
                print(f'Error importing dataset: {self.file_path}.\n{e}')
                return
                
            self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Spectrum acquired and saved.")

    def _on_measure_finished(self):
        self.btn_measure.blockSignals(True)
        self.btn_measure.setChecked(False)
        self.btn_measure.setText('Acquire')
        self.btn_measure.blockSignals(False)
        
    def _clear_refs(self):
        self._thread = None
        self._worker = None
        

    def _abort_measure(self):
        if self._worker is not None:
            for sig, slot in ((self._worker.completed, self._on_measure_done),
                            (self._worker.error, self._on_measure_error)):
                try:
                    sig.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
                
        self._on_measure_error('Manual Abort')
        
        
    def _on_measure_error(self, message='Unspecified Error'):
        self._on_measure_finished()
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Measurement error: {message}")
        QMessageBox.critical(self, "Measurement error", message)      

     
    def on_continuous_toggled(self, checked):
        if checked:
            self._start_continuous_read()
        else:
            self._stop_continuous_read()
        
    def _start_continuous_read(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        
        device = device_manager.devices.get("Andor Spectro")
        
        
        if device is None:  
            QMessageBox.warning(
                self,
                "Andor Spectro error",
                "Spectrometer not found.",
            )
            self.btn_read_cont.blockSignals(True)
            self.btn_read_cont.setChecked(False)
            self.btn_read_cont.blockSignals(False)
            return
        
        if hasattr(self, '_cont_thread') and self._cont_thread is not None and self._cont_thread.isRunning():
            self._stop_continuous_read()
            return
        
        
        if self.main.graph_spectrometer is None:
            self.main.graph_spectrometer = SpectrometerGraph(self.main, parent = self)
            self.main.graph_spectrometer.show()
        else:
            self.main.graph_spectrometer.raise_()
            
        
        device.camera.conf(
            **{
                "read_mode": "full_vertical_binning",
                "exposure_time": int(self.lle_t_int_ms.line_edit.text())/1000.0,
                "acq_mode": "single_scan",
                "acc_N": 1
            }
            )
        
        
        
        self.btn_measure.blockSignals(True)
        self.btn_measure.setChecked(True)
        self.btn_measure.setText('Abort')
        self.btn_measure.blockSignals(False)
        
        self.cont_reading = True
        
        meas_fn = device.read_spectrum

        self._cont_thread = QThread()
        self._cont_thread.setObjectName("Andor Camera Continuous Read Worker")
        self._cont_worker = ContinuousReadWorker(meas_fn, interval_ms=50)
        self._cont_worker.moveToThread(self._cont_thread)

        self._cont_thread.started.connect(self._cont_worker.run)
        self._cont_worker.reading.connect(self._on_continuous_reading)
        self._cont_worker.error.connect(self._on_continuous_error)

        self._cont_worker.finished.connect(self._cont_thread.quit)
        self._cont_worker.finished.connect(self._cont_worker.deleteLater)
        self._cont_thread.finished.connect(self._cont_thread.deleteLater)

        self._cont_thread.finished.connect(self._clear_cont_refs)
        self._cont_thread.start()

    def _stop_continuous_read(self):
        self.cont_reading = False
        self.btn_cont_acq.blockSignals(True)
        self.btn_cont_acq.setChecked(False)
        self.btn_cont_acq.blockSignals(False)
        self.btn_measure.blockSignals(True)
        self.btn_measure.setChecked(False)
        self.btn_measure.setText('Acquire')
        self.btn_measure.blockSignals(False)
        if hasattr(self, '_cont_worker'):
            if self._cont_worker is not None:
                self._cont_worker.stop()
        
    def _on_continuous_reading(self, value):
        if self.main.graph_spectrometer is not None:
            self.main.graph_spectrometer.update_val(value)

    def _on_continuous_error(self, message):
        self._stop_continuous_read()
        QMessageBox.critical(self, "Measurement error", message)
        
    def _clear_cont_refs(self):
        self._cont_thread = None
        self._cont_worker = None

    def _graph_closed(self):
        self._stop_continuous_read()
        self.btn_cont_acq.blockSignals(True)
        self.btn_cont_acq.setChecked(False)
        self.btn_cont_acq.blockSignals(False)

    def change_target_temperature(self,temperature = None):
        if temperature is None:
            temperature = int(self.lle_tgt_temp.line_edit.text())

        device_manager = getattr(self.main, "device_manager", None)
        device = (
            device_manager.devices.get("Andor Spectro")
            if device_manager is not None
            else None
        )
        if device is None or device.camera is None:
            QMessageBox.critical(self, "Andor iDus Error", "Camera not found")    
            return
        try:
            setpoint = device.camera.temperature_setpoint
            setter = getattr(setpoint, "set", None)
            if callable(setter):
                setter(temperature)
            else:
                cmds.set(setpoint, temperature)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Andor iDus Error",
                f"Could not set camera temperature: {exc}",
            )
        
    def _start_temp_monitoring(self):
        if self._thread_temp is not None:
            return

        device_manager = getattr(self.main, "device_manager", None)
        device = (
            device_manager.devices.get("Andor Spectro")
            if device_manager is not None
            else None
        )
        if device is None or device.camera is None:
            return

        self._thread_temp = QThread(self)
        self._thread_temp.setObjectName("Andor Camera Temperature Worker")

        self._worker_temp = CameraTemperatureWorker(device, interval_ms=15000)
        self._worker_temp.moveToThread(self._thread_temp)

        self._thread_temp.started.connect(self._worker_temp.start)
        self._worker_temp.temperature.connect(self._on_temp_reading)
        self._worker_temp.error.connect(self._on_temp_error)

        self._worker_temp.finished.connect(
            self._thread_temp.quit,
            Qt.ConnectionType.DirectConnection,
        ) # QTimer weirdness was prevent thread shut down
        self._worker_temp.finished.connect(self._worker_temp.deleteLater)
        self._thread_temp.finished.connect(self._thread_temp.deleteLater)
        self._thread_temp.finished.connect(self._clear_temp_refs)

        self._thread_temp.start()

    def _request_stop_temp_monitoring(self):
        worker = self._worker_temp
        if worker is not None:
            worker.stop_requested.emit()

    def _on_temp_reading(self, value):
        self.lle_cur_temp.line_edit.setText(f"{value:g}")

    def _on_temp_error(self, message):
        self.main.statusBar().showMessage(f"Camera temperature read failed: {message}")

    def _clear_temp_refs(self):
        self._thread_temp = None
        self._worker_temp = None

    def _auto_temperature_fetch_toggle(self):
        if self._thread_temp is None:
            self._start_temp_monitoring()
        else:
            self._request_stop_temp_monitoring()

    def refresh_initial_values(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("Andor Spectro")
        if device is not None:
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(True)
            self.btn_connect.blockSignals(False)
            self._start_temp_monitoring()



class UI_AndorSpectro(DraggableFrame):
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window
        self.setFrameShape(QFrame.StyledPanel)
        
        self._thread = None
        self._worker = None
        
        self.val = None
        self._build()
        
        
    def _build(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(5)
        self.layout.setContentsMargins(5, 1, 5, 1)
        
        layer0 = QHBoxLayout()
        layer0.addWidget(QLabel('Andor Kymera'))
        layer0.addStretch()
        self.status_label = QLabel('Ready')
        self.status_label.setStyleSheet("color: green;")
        layer0.addWidget(self.status_label)
        
        layer1 = QHBoxLayout()
        
        grating_col_layout = QVBoxLayout()
        grating_col_layout.addWidget(QLabel('Grating'))
        self.grating = MyQComboBox() 
        # self.grating.setFixedWidth(80)
        self.grating.addItems(['G1 600L Blz650','pulsed','burst'])
        self.grating.currentIndexChanged.connect(lambda idx, value='change_grating': self.comm_spectro(value))
        
        grating_col_layout.addWidget(self.grating)
        layer1.addLayout(grating_col_layout)
        
        self.grating_focus = LabeledLineEdit("Focus") 
        self.grating_focus.setFixedWidth(30)
        self.grating_focus.line_edit.editingFinished.connect(lambda value='move_focus': self.comm_spectro(value))
        layer1.addWidget(self.grating_focus)
        layer1.addStretch()
        
        self.center_wl = LabeledLineEdit("Center Wl. (nm)") 
        self.center_wl.setFixedWidth(80)
        self.center_wl.line_edit.editingFinished.connect(lambda value='move_grating': self.comm_spectro(value))
        
        self.top_wl = LabeledLineEdit("Bot Wl.(nm)") 
        self.top_wl.line_edit.setReadOnly(True)
        self.top_wl.setFixedWidth(60)
        self.top_wl.setStyleSheet("QWidget {background: transparent}")
        self.bot_wl = LabeledLineEdit("Top Wl.(nm)") 
        self.bot_wl.setFixedWidth(60)
        self.bot_wl.setStyleSheet("QWidget {background: transparent}")
        self.bot_wl.line_edit.setReadOnly(True)
        
        
        layer1.addWidget(self.center_wl)
        layer1.addWidget(self.top_wl)
        layer1.addWidget(self.bot_wl)
        
        self.layout.addLayout(layer0)
        self.layout.addLayout(layer1)
        


    def comm_spectro(self, value = None,button = None):
        ok=0
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        
        device = device_manager.devices.get("Andor Spectro")
        
        
        if device is None:  
            QMessageBox.warning(
                self,
                "Andor Spectro error",
                "Spectrometer not found.",
            )
            if button is not None:
                if hasattr(button,'restore_previous_text'):
                    button.restore_previous_text()
            return
        
        
        comm_func = []
        kwargs = {}
        if value == 'move_grating':
            try:
                center_wl = max(min(float(self.center_wl.text()),2000),100)
            except:
                QMessageBox.critical(self,f"Invalid numeric value", f"Invalid numeric value for {self.center_wl.text()}")
                return
            
            comm_func.append(device.set_wavelength)
            kwargs = {'wl':center_wl}
            ok=1
            
        if value == 'change_grating':
            try:
                grating_idx = self.grating.currentIndex()+1
            except:
                QMessageBox.critical(self,f"Invalid numeric value", f"Invalid numeric value for {self.center_wl.text()}")
                return
            
            comm_func.append(device.set_grating)
            kwargs = {'grating_idx':grating_idx}
            ok=1
            
        if value == 'move_focus':
            try:
                focus = max(min(int(self.grating_focus.text()),2000),1)
            except:
                QMessageBox.critical(self,f"Invalid numeric value", f"Invalid numeric value for {self.center_wl.text()}")
                return
            
            comm_func.append(device.set_focus_mirror)
            kwargs = {'focus':focus}
            ok=1
            
        if not ok:
            print(f'Command {value} not implemented')
            return
        
        
        self.status_label.setText('Moving')
        self.status_label.setStyleSheet("color: orange;")
        
        self._thread = QThread()        
        self._thread.setObjectName("Andor Kymera Spectrometer Communication Worker")

        self._worker = CommWorker(device,comm_func)
        self._worker.moveToThread(self._thread)

        self._worker.kwargs = kwargs

        self._thread.started.connect(self._worker.run)
        self._worker.error.connect(self._on_comm_error)
        self._worker.completed.connect(self._on_comm_completed)

        # cleanup when done
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

    def _on_comm_error(self, message):
        QMessageBox.critical(self, "Comm. error", message)
        self.status_label.setText('Error')
        self.status_label.setStyleSheet("color: red;")
        
    def _on_comm_completed(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("Andor Spectro")
        if device is None:
            return
        try:
            self.refresh_initial_values()
        except Exception as e:
            print(f'Error getting wavelengths: {e}')
        finally:
            self.status_label.setText('Ready')
            self.status_label.setStyleSheet("color: green;")
            
    def get_kymera(self,device):
        if device is None:
            raise RuntimeError("Device is not connected. Cannot get kymera parameters.")
        
        wl, wl_l, wl_h = device.get_wavelength_window()
        focus = cmds.get(device.spectro.focus_mirror_step_pos)
        grating_idx = cmds.get(device.spectro.active_grating)
        
        return wl, wl_l, wl_h, focus, grating_idx
            
    def refresh_initial_values(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("Andor Spectro")
        if device is not None:
            wl, wl_l, wl_h, focus, grating_idx = self.get_kymera(device)
            
            self.center_wl.blockSignals(True)
            self.center_wl.line_edit.setText(f"{wl:g}")
            self.top_wl.line_edit.setText(f"{wl_l:g}")
            self.bot_wl.line_edit.setText(f"{wl_h:g}")
            self.center_wl.blockSignals(False)
            
            self.grating_focus.blockSignals(True)
            self.grating_focus.line_edit.setText(str(focus))
            self.grating_focus.blockSignals(False)
            
            self.grating.blockSignals(True)
            self.grating.setCurrentIndex(grating_idx-1)
            self.grating.blockSignals(False) 
        
        
        
class UI_Scan(DraggableFrame):
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window
        
        self.params_enabled = {}
        self.setFrameShape(QFrame.StyledPanel)
        
        self._pending_scan_update = None
        self._scan_update_timer = QTimer(self)
        self._scan_update_timer.setInterval(0)
        self._scan_update_timer.setSingleShot(True) 
        self._scan_update_timer.timeout.connect(self._flush_scan_update)
        
        self.val = None
        self._build()
        
    def _build(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(5)
        self.layout.setContentsMargins(5, 1, 5, 1)
        layer0 = QHBoxLayout()
        
        layer0.addWidget(QLabel('Scan'))
        layer0.addStretch()
        self.eta = QLabel('ETA: --:--:--')
        layer0.addWidget(self.eta)
        
        self.btn_measure = QPushButton('Start')        
        self.btn_measure.setCheckable(True)
        self.btn_measure.setStyleSheet("QPushButton:checked { background-color: red }"
                                       "QPushButton {background-color: darkGreen}")
        
        self.btn_measure.toggled.connect(self.start_scan)
        self.btn_measure.pressed.connect(self._pause_scan)
        
        layer1 = QHBoxLayout()
        
        layer1.addWidget(self.btn_measure)
        
        layer1.addStretch()
        layer1.addWidget(QLabel('Detection: '))
        
        self.qbox_scan_det = MyQComboBox()        
        self.qbox_scan_det.addItems(['MH150','DAQ','Spec'])
        layer1.addWidget(self.qbox_scan_det)
        
        layer2 = QHBoxLayout()
        
        layer2.addWidget(QLabel('Scan Parameters: '))
        
        layer3 = QHBoxLayout()
        
        self.scan_parameters = QTableWidget()
        layer3.addWidget(self.scan_parameters)
        self.scan_parameters.setMinimumHeight(1)
        self.scan_parameters.setStyleSheet("""
            QTableWidget::item {
                padding-left: 5px;
                padding-right: 5px;
                padding-top: 1px;
                padding-bottom: 1px;
            }
        """)
        self.scan_parameters.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.scan_parameters.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scan_parameters.setDragEnabled(1)
        self.scan_parameters.setAcceptDrops(1)
        self.scan_parameters.setDefaultDropAction(Qt.DropAction.CopyAction)
        
        self.scan_parameters.setColumnCount(4)
        self.scan_parameters.setHorizontalHeaderLabels(('Start','Stop','Step',''))
        
        self.scan_parameters.setRowCount(3)
        scan_params = ('AttoX','AttoY','AttoZ')
        scan_params_shorthand = ('x','y','z')
        # self.scan_parameters.setVerticalHeaderLabels(scan_params_shorthand)
        for i in range(self.scan_parameters.columnCount()-1):
            self.scan_parameters.horizontalHeader().setSectionResizeMode(i,QHeaderView.Stretch)
            
        self.scan_parameters.setColumnWidth(3,10)
        self.scan_parameters.horizontalHeader().setSectionResizeMode(3,QHeaderView.Fixed)
        
        for i, (param,param_sh) in enumerate(zip(scan_params,scan_params_shorthand)):
            row_header_item = QTableWidgetItem(param_sh)
            row_header_item.setToolTip(param)
            self.scan_parameters.setVerticalHeaderItem(i,row_header_item)
            
            self.params_enabled[param] = QTableWidgetItem()
            self.params_enabled[param].setTextAlignment(4)
            self.params_enabled[param].setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            self.scan_parameters.setItem(i,3,self.params_enabled[param])
            start_item = QTableWidgetItem()
            stop_item = QTableWidgetItem()
            step_item = QTableWidgetItem()
        # default scan param for dev
            start_item.setText("0")
            stop_item.setText("4")
            step_item.setText("0.25")
            self.scan_parameters.setItem(i,0,start_item)
            self.scan_parameters.setItem(i,1,stop_item)
            self.scan_parameters.setItem(i,2,step_item)
            
        # default enabled:
        self.params_enabled[scan_params[0]].setCheckState(Qt.Checked)
        self.params_enabled[scan_params[1]].setCheckState(Qt.Checked)
        self.params_enabled[scan_params[2]].setCheckState(Qt.Unchecked)
        
        resize_table_to_contents(self.scan_parameters)
        
        self.layout.addLayout(layer0)
        self.layout.addLayout(layer1)
        self.layout.addLayout(layer2)
        self.layout.addLayout(layer3)
        
        
    
    def get_scan_parameters(self):
        result = {}
        last_col = self.scan_parameters.columnCount() - 1

        for row in range(self.scan_parameters.rowCount()):
            header_item = self.scan_parameters.verticalHeaderItem(row)
            key = header_item.toolTip() if header_item else str(row)

            checkbox_item = self.scan_parameters.item(row, last_col)
            is_checked = checkbox_item.checkState() == Qt.Checked if checkbox_item else False

            if not is_checked:
                continue  # skip if not checked

            values = []
            for col in range(last_col):  
                item = self.scan_parameters.item(row, col)
                try:
                    values.append(float(item.text()))
                except (ValueError, AttributeError):
                    QMessageBox.critical(self, f"Error Scan Parameters",f"Bad input at: {(row, col)}")
                    return None
                
            if values[0]==values[1]:
                QMessageBox.critical(self, f"Error Scan Parameters",f"Stop cannot be the same as Start")
                return None
                
            if values[0]>values[1]:
                values[0], values[1] = values[1], values[0]
                
                
            result[key] = values

        return result
    
    
    def start_scan(self, checked = False):
        if not checked:
            if hasattr(self, '_scan_worker'):
            
                reply = QMessageBox.question(
                self.main,
                "Confirm Abort",
                "Are you sure you want to abort the scan?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)

                if reply == QMessageBox.StandardButton.No:
                    self._resume_scan()
                    return
                    
                    
                self._scan_worker.request_stop()
                self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Aborting scan.")
                return
            else:
                print('No scan worker found')
                
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Attemping to start scan.")
        self.btn_measure.setText('Abort')
        
        axes = self.get_scan_parameters()
        
        if axes == None:
            return
        
        device_manager = getattr(self.main,"device_manager")
        if device_manager is None:
            raise RuntimeError('Device Manager not found')
        
        device = None
        save_points = False
        if self.qbox_scan_det.currentText() == "MH150":
            device = device_manager.devices.get("MH150", None)
            value_idx, slice_idx = -1, slice(3)
            if len(axes)==1:
                value_idx, slice_idx = slice(-3,None), slice(3)
            meas_names = ['MH150.Counts Ch1(ph)','	MH150.Counts Ch2(ph)','	MH150.Counts Sum(ph)']
        elif self.qbox_scan_det.currentText() == "DAQ":
            device = device_manager.devices.get("DAQ", None)
            value_idx, slice_idx = -1, slice(3)
            if len(axes)==1:
                value_idx, slice_idx = slice(-3,None), slice(3)
            meas_names = ['DAQ6363.Counts Ch1(Cnt)','DAQ6363.Counts Ch2(Cnt)','DAQ6363.Counts Sum(Cnt)']
        elif self.qbox_scan_det.currentText() == "Spec":
            device = device_manager.devices.get("Andor Spectro", None)
            value_idx, slice_idx = 0, slice(-1)
            save_points = self.main.sidebar_measure.UI_AndorCamera.btn_save.isChecked()
            meas_names = ['IdusCam.Max Val(Cnt)','IdusCam.Max Wl(nm)','IdusCam.Integral(Cnt)']
        scan_device = device_manager.devices.get("nanopositionner", None)
        
        if scan_device is None or device is None: 
            raise ValueError(f"No nanopositionner or measurement device found. {scan_device}, {device}")
        
        try:
        
            self.main.scanner = Scanner(axes,[self.qbox_scan_det.currentText(),device], device = scan_device)
            
            move_fns = self.main.scanner.move_fns()
            measure_fn = self.main.scanner.meas_fns()
            
            missing = set(axes.keys()) - set(move_fns.keys()) # Check all scan axis ok
            if missing:
                raise ValueError(f"Missing move function for axes: {missing}")
        
            meas_nb = self.main.meas_nb()
            sess_nb=self.main.session_number
        
            file_path = create_file_header(devices = [], meas_type = "Map Scan", sess_nb=sess_nb, meas_nb = meas_nb)
            
            with open(file_path,'a',encoding="utf-8") as file:
                file.write(device_manager.make_header())
                file.write("\n#")
            
            
            
            self.graph_name =  time.strftime("%m/%d/%Y, %H:%M:%S")
            if len(axes) == 1:
                graph = ScanPlot1D(self.main,axes, name = self.graph_name)
                self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Starting 1D sweep.")
            else:
                graph = ScanPlot2D(self.main,dict(list(axes.items())[:2]), name = self.graph_name)
                self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Starting 2D scan.")
            graph.show()
            
            self.main.graphs_scan[self.graph_name] = graph
        except Exception as e:
            self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Scan could not start: {e}.")
            self._on_scan_finished()
            QMessageBox.warning(
                self,
                "Scan error",
                f"Scan could not start: {e}.",
            )
            return
        
        self._scan_thread = QThread()
        self._scan_thread.setObjectName("Scan Worker")
        self._scan_worker = ScanWorker(axes, move_fns, measure_fn, sess_nb=sess_nb, meas_nb = meas_nb, file_path = file_path, value_idx = value_idx, slice_idx = slice_idx,save_points = save_points,meas_names = meas_names)
        self._scan_worker.moveToThread(self._scan_thread)

        self._scan_thread.started.connect(self._scan_worker.run)
        self._scan_worker.point_measured.connect(self._on_point_measured)
        self._scan_worker.progress.connect(self._on_scan_progress)
        self._scan_worker.completed.connect(self._on_scan_completed)
        self._scan_worker.error.connect(self._on_scan_error)
        
        self._scan_worker.finished.connect(self._scan_thread.quit)
        self._scan_worker.finished.connect(self._scan_worker.deleteLater)
        self._scan_thread.finished.connect(self._scan_thread.deleteLater)
        self._scan_thread.finished.connect(self._clear_scan_refs)

        self._scan_thread.start()

    def _on_point_measured(self, idx, coords, value):
        worker = getattr(self, "_scan_worker", None)
        if worker is not None:
            self._pending_scan_update = (
                worker.data,
                value,
                coords,
            )
        self._scan_update_timer.start()

    def _flush_scan_update(self):
        if self._pending_scan_update is None:
            return

        data, value, coords = self._pending_scan_update
        graph = self.main.graphs_scan.get(self.graph_name)
        if graph is not None:
            graph.update_data(
                data,
                new_value=value,
                coords=coords,
            )

        self._pending_scan_update = None

    def _on_scan_progress(self, eta):
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] ETA: {eta}.")
        self.eta.setText('ETA: '+eta)

    def _on_scan_completed(self,completed = 0):
        self._flush_scan_update()
        self._on_scan_finished()
        self.eta.setText('ETA: Done')
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Scan complete.")
        print(f"Scan complete. {completed:.3f} s, {1000*completed/self._scan_worker.data.size:.3f} ms/point (size: {self._scan_worker.data.size}).")
        
    def _on_scan_finished(self):
        self._scan_update_timer.stop()
        self._pending_scan_update = None
        self.btn_measure.blockSignals(True)
        self.btn_measure.setChecked(False)
        self.btn_measure.setText('Start')
        self.btn_measure.blockSignals(False)
        self.main.scanner = None

    def _on_scan_error(self, message):
        self._on_scan_finished()
        self.main.statusBar().showMessage(f"[{datetime.now().strftime("%H:%M:%S")}] Scan stopped: {message}")
        if message == "Manual stop requested":
            return
        QMessageBox.critical(self, "Scan error", message)
        
    def _clear_scan_refs(self):
        self._scan_thread = None
        self._scan_worker = None

    def _pause_scan(self):
        if hasattr(self, '_scan_worker'):   
            worker =  getattr(self, '_scan_worker')
            if worker is not None:
                worker.request_pause()
            
    def _resume_scan(self):
        if hasattr(self, '_scan_worker'):
            worker = getattr(self, '_scan_worker')
            if worker is not None:
                worker.request_resume()

    def stop_scan(self):
        if hasattr(self, '_scan_worker'):
            worker = getattr(self, '_scan_worker')
            if worker is not None:
                worker.request_stop()
                   
class UI_Laser(DraggableFrame):
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window
        
        self.setFrameShape(QFrame.StyledPanel)
        
        
        self._build()
        
    def _build(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(5)
        self.layout.setContentsMargins(5, 1, 5, 1)
        
        layer0 = QHBoxLayout()
        layer0.addWidget(QLabel('Taiko PDL M1'))
        
        layer0.addStretch()
        
        
        self.is_error_checkbox = LightIndicator("Error",color_on = "#ff0000", color_off = "#5c0000")
        self.is_error_checkbox.setLayoutDirection(Qt.RightToLeft)
        self.is_error_checkbox.setEnabled(False)
        self.is_error_checkbox.setToolTip("Laser Driver Error Status")

        
        layer0.addWidget(self.is_error_checkbox)
        
        self.btn_connect = LightIndicator("Con.")
        self.btn_connect.setLayoutDirection(Qt.RightToLeft)
        self.btn_connect.setToolTip("Connect/Disconnect")
        
        self.btn_connect.toggled.connect(self.connect_toggle)
        layer0.addWidget(self.btn_connect)
        self.layout.addLayout(layer0)

        layer1 = QHBoxLayout()
        
        self.qtext_laser_power = RevertableLineEdit()       
        self.qtext_laser_power.editingFinished.connect(self._set_laser)
        self.qtext_laser_power.setFixedWidth(50)
        
        
        self.qtext_laser_power_out = QLabel('Out: 0.0 mW')
        
        self.btn_softlock = QPushButton('SoftLock')        
        self.btn_softlock.setCheckable(True)
        self.btn_softlock.setStyleSheet("QPushButton:checked {background-color : red; color: black}")      
        self.btn_softlock.toggled.connect(self._set_laser)
        
        
        
        layer2 = QHBoxLayout()
        
        
        self.qbox_laser_mode = MyQComboBox()        
        self.qbox_laser_mode.addItems(['cw','pulsed','burst'])
        self.qbox_laser_mode.currentTextChanged.connect(self._set_laser)
        
        
        self.qtext_laser_freq = RevertableLineEdit()       
        self.qtext_laser_freq.editingFinished.connect(self._set_laser)
        self.qtext_laser_freq.setFixedWidth(50)
        # self.qtext_laser_freq.document().contentsChanged.connect(self._set_laser)
        
        self.qtext_laser_lh_wl = QLabel('WL: 0.0 nm')
        self.qtext_laser_temperature = QLabel('Temp: 0.0 °C')
        
        
        layer1.addWidget(QLabel('Power: '))
        layer1.addWidget(self.qtext_laser_power)
        layer1.addWidget(QLabel('%'))

        layer1.addStretch()
        layer1.addWidget(self.qtext_laser_power_out)
        layer1.addStretch()


        layer1.addWidget(QLabel('Mode: '))
        layer1.addWidget(self.qbox_laser_mode)
        
        layer2.addWidget(self.btn_softlock)

        layer2.addStretch()
        
        layer2.addWidget(self.qtext_laser_lh_wl)
        
        layer2.addStretch()

        layer2.addWidget(self.qtext_laser_temperature)

        layer2.addStretch()

        layer2.addWidget(QLabel('Freq: '))
        layer2.addWidget(self.qtext_laser_freq)
        layer2.addWidget(QLabel('kHz'))
        
        self.layout.addLayout(layer1)
        self.layout.addLayout(layer2)
        

    def connect_toggle(self, checked):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        try:
            if checked:
                device_manager.connect_device("TaikoPDLM1")
                self.refresh_initial_values()
            else:
                device_manager.disconnect_device("TaikoPDLM1")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Taiko PDL M1 error",
                f"Failed to {'connect' if checked else 'disconnect'}: {exc}",
            )
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(not checked)
            self.btn_connect.blockSignals(False)
            return

        
        
    def _set_laser(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("TaikoPDLM1", None)
        if device is None:
            QMessageBox.warning(
                self,
                "Taiko PDL M1 error",
                "Taiko PDL M1 not found.",
            )
            return
        
        self._thread = QThread()
        self._thread.setObjectName("PicoQuant Laser TaikoPDLM1 Communication Worker")
        self._worker = CommWorker(device,self.set_laser)
        self._worker.moveToThread(self._thread)

        self._worker.kwargs = {
                                  "power"     : self.qtext_laser_power.text(),
                                  "softlock"  : self.btn_softlock.isChecked(),
                                  "mode"      : self.qbox_laser_mode.currentText(), 
                                  "freq"      : self.qtext_laser_freq.text()
                                  }

        self._thread.started.connect(self._worker.run)
        self._worker.error.connect(self._on_measure_error)
        self._worker.value_error.connect(self._on_value_error)

        # cleanup when done
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

    def _on_value_error(self, messages):
        for value in messages:
            QMessageBox.warning(self, f"Invalid numeric value", f"Invalid numeric value for {value}")

    def _on_measure_error(self, message):
        QMessageBox.critical(self, "Comm. error", message)
        
    def set_laser(self,device = None, power = None,  mode = None, softlock = None, freq = None):
        invalid_parameters = []
        if device is None:
            raise RuntimeError("Device is not connected. Cannot set laser parameters.")
        
        if power is not None and power != "":
            print(f"\nSetting CW power to {power}%...")
            try:
                pwr = int(float(power) * 10)
                cmds.set(device.cw_power_permille, pwr)
                print(f"CW power is now: {power}%")
            except ValueError:
                invalid_parameters.append('power '+power)
                
        if softlock is not None:
            cmds.set(device.softlock_en, softlock)
            if softlock:
                print(f"Laser softlock state : {cmds.get(device.softlock_en)}.")
        if freq is not None and freq != "":
            try:
                frq = int(float(freq) * 1000)
                cmds.set(device.pulse_burst_freq_Hz, frq)
                print(f"Frequency is now: {freq} kHz")
            except ValueError:
                invalid_parameters.append('freq '+freq)
        if mode is not None:
            cmds.set(device.laser_mode, mode)    
        return invalid_parameters
    
    def get_laser(self,device = None):
        if device is None:
            raise RuntimeError("Device is not connected. Cannot get laser parameters.")
        
        power = cmds.get(device.cw_power_permille) / 10
        softlock = cmds.get(device.softlock_en)
        mode = cmds.get(device.laser_mode)
        freq = cmds.get(device.pulse_burst_freq_Hz) / 1000
        temperature = cmds.get(device.temp_laser_head_C)
        lh_wl = cmds.get(device.laser_head_wavelength_nm)
        lh_power = int(cmds.get(device.cw_power_W) * 100000)/100
        is_error = device.get_error()
        
        return power, softlock, mode, freq, temperature,lh_wl, lh_power, is_error


    def refresh_initial_values(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("TaikoPDLM1")
        if device is not None:
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(True)
            self.btn_connect.blockSignals(False)
            power, softlock, mode, freq, temperature,lh_wl, lh_power, is_error = self.get_laser(device)
            
            self.btn_softlock.blockSignals(True)
            self.btn_softlock.setChecked(softlock)
            self.btn_softlock.blockSignals(False)
            
            self.qtext_laser_power.blockSignals(True)
            self.qtext_laser_power.setText(str(power))
            self.qtext_laser_power.blockSignals(False)
            
            self.qbox_laser_mode.blockSignals(True)
            self.qbox_laser_mode.setCurrentText(str(mode))
            self.qbox_laser_mode.blockSignals(False)
            
            self.qtext_laser_freq.blockSignals(True)            
            self.qtext_laser_freq.setText(str(freq))
            self.qtext_laser_freq.blockSignals(False)
            
            
            self.qtext_laser_temperature.setText("Temp: " + str(temperature) + " °C")
            self.qtext_laser_lh_wl.setText("WL: " + str(lh_wl) + " nm")
            self.qtext_laser_power_out.setText("Out: " + str(lh_power) + " mW")
            if is_error[0] != 0:
                self.is_error_checkbox.setToolTip("Laser Driver Error Status: Code " + str(is_error[0]) + " - " + is_error[1])
                self.is_error_checkbox.setChecked(True)
            else:
                self.is_error_checkbox.setChecked(False)    
        
class UI_NanoPos(DraggableFrame):
    def __init__(self, main_window, key):
        super().__init__(key=key)
        self.main = main_window

        self.setFrameShape(QFrame.StyledPanel)

        self.toggles_btns = {}
        self.cont_labels = {}
        self.enable_checks = {}
        self.ctrl_loop_checks = {}
        self.target_inputs = {}
        self.rng_inputs = {}
        self.moving_labels = {}
        self.read_voltage_labels = {}
        self.reference_labels = {}
        self.valid_checks = {}
        self.amplitude_labels = {}
        self.frequency_labels = {}
        self.amplitude_inputs = {}
        self.bkw_lim_labels = {}
        self.fwd_lim_labels = {}
        self.frequency_inputs = {}
        
        self._cont_thread = {}
        self._cont_worker = {}
        self._param_thread = {}
        self._param_worker = {}
        
        self._build()

    def _build(self):    
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(6)
        self.layout.setContentsMargins(5, 5, 5, 5)
        
        self.target_range_labels = {}
        
        header = QHBoxLayout()
        header.addWidget(QLabel("Position"))
        header.addStretch()

        
        btn_move_pan = QPushButton("MovePan")
        btn_move_pan.clicked.connect(self._open_move_panel)
        header.addWidget(btn_move_pan)
        
        self.btn_connect = LightIndicator("Con.")
        self.btn_connect.setLayoutDirection(Qt.RightToLeft)
        self.btn_connect.setToolTip("Connect/Disconnect")
        
        self.btn_connect.toggled.connect(self.connect_toggle)
        header.addStretch()
        header.addWidget(self.btn_connect)
        
        self.layout.addLayout(header)



        axes = {
            "X": 0,
            "Y": 2,
            "Z": 1,
        }

        for name, ax in axes.items():
            axis_frame = QFrame()
            axis_frame.setFrameShape(QFrame.StyledPanel)

            grid = QGridLayout(axis_frame)
            grid.setContentsMargins(8, 6, 8, 6)
            grid.setHorizontalSpacing(6)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            grid.setColumnStretch(2, 1)
            grid.setColumnStretch(3, 1)

            title = QLabel(f"{name} Axis")
            title.setStyleSheet("font-size: 12pt; font-weight: bold")
            grid.addWidget(title, 0, 0, 1, 2)

            # grid.addWidget(QLabel("Axis Model"), 0, 2)
            # model = QLineEdit("ECSx3030")
            # model.setReadOnly(True)
            # model.setFixedWidth(110)
            # grid.addWidget(model, 0, 3)

            enable = QPushButton("Enable")
            enable.setCheckable(True)
            self.enable_checks[ax] = enable
            grid.addWidget(enable, 0, 1)


            ctrl_loop = QPushButton("Ctrl loop")
            ctrl_loop.setCheckable(True)
            self.ctrl_loop_checks[ax] = ctrl_loop
            grid.addWidget(ctrl_loop, 0, 2)




            moving = QLabel("Moving")
            moving.setStyleSheet("color: gray")
            self.moving_labels[ax] = moving
            grid.addWidget(moving, 6, 3)

            grid.addWidget(QLabel("Target(µm)"), 2, 0)
            grid.addWidget(QLabel("Tgt. Rng.(nm)"), 2, 1)
            grid.addWidget(QLabel("Ampl.(V)"), 2, 2)
            grid.addWidget(QLabel("Freq.(Hz)"), 2, 3)

            target = RevertableLineEdit()
            target.setText("0")
            target.setFixedWidth(80)

            self.target_inputs[ax] = target
            grid.addWidget(target, 3, 0)

            rng = RevertableLineEdit()
            rng.setText("-")
            rng.setFixedWidth(80)
            self.rng_inputs[ax] = rng
            grid.addWidget(rng, 3, 1)

            in_range = LightIndicator()
            in_range.setFixedSize(22, 22)
            in_range.setEnabled(False)
            in_range.setToolTip("Axis target range")

            self.target_range_labels[ax] = in_range
            grid.addWidget(in_range, 3, 1, alignment=Qt.AlignRight | Qt.AlignVCenter)

            amplitude = RevertableLineEdit()
            amplitude.setText("-")
            amplitude.setFixedWidth(80)
            grid.addWidget(amplitude, 3, 2)
            self.amplitude_inputs[ax] = amplitude

            frequency = RevertableLineEdit()
            frequency.setText("-")
            grid.addWidget(frequency, 3, 3)
            self.frequency_inputs[ax] = frequency

            grid.addWidget(QLabel("Act. Pos(µm)"), 4, 0)
            grid.addWidget(QLabel("Ref Pos(µm)"), 4, 1)
            grid.addWidget(QLabel("Read Volt.(mV)"), 4, 2)
            

            fw_limit = LightIndicator("FWD lim")
            fw_limit.setEnabled(False)
            fw_limit.setToolTip("Axis forward limit reached")
            self.fwd_lim_labels[ax] = fw_limit
            grid.addWidget(fw_limit, 4, 3)
            
            bw_limit = LightIndicator("BKD lim")
            bw_limit.setEnabled(False)
            bw_limit.setToolTip("Axis backward limit reached")
            self.bkw_lim_labels[ax] = bw_limit
            grid.addWidget(bw_limit, 5, 3)

            actual = QLabel("-")
            actual.setFixedWidth(85)
            actual.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            actual.setFrameShape(QFrame.StyledPanel)
            self.cont_labels[ax] = actual
            grid.addWidget(actual, 5, 0)

            read = QCheckBox("Read Cont.")
            self.toggles_btns[ax] = read
            grid.addWidget(read, 6, 0)

            reference = QLabel("-")
            reference.setFrameShape(QFrame.StyledPanel)
            self.reference_labels[ax] = reference
            grid.addWidget(reference, 5, 1)

            read_voltage = QLabel("-")
            read_voltage.setFrameShape(QFrame.StyledPanel)
            self.read_voltage_labels[ax] = read_voltage
            grid.addWidget(read_voltage, 5, 2)

            
            
            valid = LightIndicator()
            valid.setFixedSize(22, 22)
            valid.setEnabled(False)
            valid.setToolTip("Axis reference position valid")

            self.valid_checks[ax] = valid
            grid.addWidget(valid, 5, 1, alignment=Qt.AlignRight | Qt.AlignVCenter)

            amplitude_label = QLabel("-")
            frequency_label = QLabel("-")
            self.amplitude_labels[ax] = amplitude_label
            self.frequency_labels[ax] = frequency_label


            update_reference = QCheckBox("Upd. Ref.")
            grid.addWidget(update_reference, 6, 1)
            
            read.toggled.connect(lambda checked, axis=ax : self.on_continuous_toggled(checked, axis))
            
            enable.toggled.connect(lambda checked, axis=ax : self.set_param(axis,"enable",value=checked))

            ctrl_loop.toggled.connect(lambda checked, axis=ax : self.set_param(axis,"control_loop",value=checked))

            target.editingFinished.connect(lambda ax=ax, field=target : self.set_param(ax,"target",text=field))

            rng.editingFinished.connect(lambda ax=ax,field=rng : self.set_param(ax,"target_range",text=field))

            amplitude.editingFinished.connect(lambda ax=ax, field=amplitude : self.set_param(ax,"amplitude",text=field))

            frequency.editingFinished.connect(lambda ax=ax, field=frequency : self.set_param(ax,"frequency",text=field))

            update_reference.toggled.connect(lambda checked, ax=ax : self.set_param(ax,"setControlReferenceAutoUpdate",value=checked))


            self.layout.addWidget(axis_frame)
            
        self.update_status()
        
        
    def connect_toggle(self, checked):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        try:
            if checked:
                device_manager.connect_device("nanopositionner")
                self.refresh_initial_values()
            else:
                for axis in tuple(self.toggles_btns):
                    toggle = self.toggles_btns[axis]
                    toggle.blockSignals(True)
                    toggle.setChecked(False)
                    toggle.blockSignals(False)
                    self._stop_continuous_read(axis)
                device_manager.disconnect_device("nanopositionner")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "NanoPositioner error",
                f"Failed to {'connect' if checked else 'disconnect'}: {exc}",
            )
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(not checked)
            self.btn_connect.blockSignals(False)
            return

    def set_param(self, axis, parameter, value=None, text=None):
        device = self.main.device_manager.devices.get("nanopositionner", None)

        if device is None:
            QMessageBox.critical(
                self,
                "NanoPositioner set_param error",
                "NanoPositioner is not connected.",
            )
            return

        if text is not None:
            if hasattr(text, "text"):
                value = text.text()
            else:
                value = text

        def execute():
            control = getattr(device, "control", None)
            move = getattr(device, "move", None)
            boolean_parameters = {
                "enable": (
                    control,
                    "setControlOutput",
                    lambda v: bool(v),
                ),
                "control_loop": (
                    control,
                    "setControlMove",
                    lambda v: bool(v),
                ),
                "setControlReferenceAutoUpdate": (
                    control,
                    "setControlReferenceAutoUpdate",
                    lambda v: bool(v),
                ),
            }

            numeric_parameters = {
                "target_range": (
                    control,
                    "setControlTargetRange",
                    lambda v: float(v),
                ),
                "amplitude": (
                    control,
                    "setControlAmplitude",
                    lambda v: int(round(float(v) * 1000)),
                ),
                "frequency": (
                    control,
                    "setControlFrequency",
                    lambda v: int(round(float(v) * 1000)),
                ),
            }

            if parameter == "target":
                position_nm = int(round(float(value) * 1000))
                enabled = control.getControlMove(axis)
                if not enabled:
                    print(f"Axis {axis} control loop is disabled.")
                    return
                move.setControlTargetPosition(
                    axis,
                    position_nm,
                )
                return

            if parameter == "control_loop":
                enable_loop = bool(value)

                if enable_loop:
                    current_position_nm = int(move.getPosition(axis))
                    move.setControlTargetPosition(axis, current_position_nm)
                    
                control.setControlMove(axis, enable_loop)
                return

            if parameter in boolean_parameters:
                owner, method_name, converter = (
                    boolean_parameters[parameter]
                )
            elif parameter in numeric_parameters:
                owner, method_name, converter = (
                    numeric_parameters[parameter]
                )
            else:
                raise ValueError(
                    f"Unknown NanoPositioner parameter: {parameter}"
                )

            method = getattr(owner, method_name, None)
            if not callable(method):
                raise AttributeError(
                    f"{owner.__class__.__name__} "
                    f"does not implement {method_name}"
                )

            method(axis, converter(value))

        thread = self._param_thread.get(axis)
        if thread is not None and thread.isRunning():
            QMessageBox.warning(
                self,
                "NanoPositioner busy",
                f"Axis {axis} already has a parameter update.",
            )
            return

        thread = QThread()
        thread.setObjectName(f"AttoCube Nanopositionner Set Parameter (axis {axis}) Worker")
        worker = SetParamWorker(execute)
        self._param_thread[axis] = thread
        self._param_worker[axis] = worker
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(
            lambda success, a=axis, p=parameter:
                self._on_param_completed(a, p)
        )
        worker.error.connect(
            lambda message, a=axis:
                self._on_param_error(a, message)
        )
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(
            lambda a=axis:
                self._clear_param_refs(a)
        )
        thread.start()

    def _on_param_completed(self, axis, parameter):
        try:
            snapshot = self._read_axis_snapshot(axis)
            self._apply_axis_snapshot(
                axis,
                snapshot,
                update_status=True,
            )
        except Exception as exc:
            self._on_param_error(
                axis,
                f"Parameter update succeeded, but refresh failed: {exc}",
            )

    def _on_param_error(self, axis, message):
        QMessageBox.critical(
            self,
            "NanoPositioner control error",
            message,
        )
        snapshot = self._read_axis_snapshot(axis)
        self._apply_axis_snapshot(
            axis,
            snapshot,
            update_status=True,
        )

    def _clear_param_refs(self, axis):
        self._param_thread[axis] = None
        self._param_worker[axis] = None
        

    def on_continuous_toggled(self, checked, axis):
        if checked:
            self._start_continuous_read(axis)
        else:
            self._stop_continuous_read(axis)

    def _open_move_panel(self):
        if not self.main.move_panel_is_open:
            self.MovePan = MovePanel(self.main)
            self.MovePan.show()
            self.main.move_panel_is_open = True
        else:
            try:
                self.MovePan.raise_()
            except RuntimeError:
                pass

    def _start_continuous_read(self, ax):
        thread = self._cont_thread.get("all")
        if thread is not None:
            try:
                if thread.isRunning():
                    return
            except RuntimeError:
                pass

        def measure_fn():
            enabled_axes = [
                axis
                for axis, toggle in self.toggles_btns.items()
                if toggle.isChecked()
            ]

            if not enabled_axes:
                return {}

            amc = self.main.device_manager.devices.get(
                "nanopositionner",
                None,
            )
            if amc is None:
                return {}

            method = getattr(amc.control, "getPositionsAndVoltages", None)
            if not callable(method):
                return {
                    axis: self._read_axis_snapshot(
                        axis,
                        parameters={"position", "voltage"},
                    )
                    for axis in enabled_axes
                }

            values = self._rpc_value(method())
            if not isinstance(values, (tuple, list)) or len(values) < 6:
                return {}

            result = {}
            for axis in enabled_axes:
                snapshot = {
                    "position": values[axis],
                    "voltage": values[axis + 3],
                }
                status = self._read_axis_status(
                    axes=[axis],
                    parameters={
                        "connected",
                        "enabled",
                        "moving",
                        "in_target_range",
                        "eot_forward",
                        "eot_backward",
                    },
                )
                result[axis] = snapshot, status

            return result

        self._cont_thread["all"] = QThread()
        self._cont_thread["all"].setObjectName(f"AttoCube Nanopositionner Continuous Read All Worker")
        self._cont_worker["all"] = ContinuousReadWorker(measure_fn,interval_ms=200,)
        self._cont_worker["all"].moveToThread(self._cont_thread["all"])

        self._cont_thread["all"].started.connect(self._cont_worker["all"].run)
        self._cont_worker["all"].reading.connect(self._on_continuous_batch_reading)
        self._cont_worker["all"].finished.connect(self._cont_thread["all"].quit)
        self._cont_thread["all"].start()


    def _on_continuous_batch_reading(self, readings):
        for axis, (snapshot, status) in readings.items():
            self._apply_axis_snapshot(
                axis,
                snapshot,
                update_status=False,
            )
            self.update_status(status, axes=[axis])

    def _stop_continuous_read(self, ax):
        toggle = self.toggles_btns.get(ax)
        if toggle is not None:
            toggle.blockSignals(True)
            toggle.setChecked(False)
            toggle.blockSignals(False)

        any_enabled = any(
            item.isChecked()
            for item in self.toggles_btns.values()
        )

        if not any_enabled:
            worker = self._cont_worker.get("all")
            if worker is not None:
                worker.stop()


    def _clear_cont_refs(self, ax):
        self._cont_thread[ax] = None
        self._cont_worker[ax] = None
        
    def _read_axis_status(self, axes=None, parameters=None):
        amc = self.main.device_manager.devices.get(
            "nanopositionner",
            None,
        )
        if amc is None:
            return None

        if axes is None:
            axes = [0, 1, 2]

        status_owner = getattr(amc, "status", None)
        method = getattr(
            status_owner,
            "getFullCombinedStatus",
            None,
        )

        if not callable(method):
            return None

        result = {}

        for axis in axes:
            try:
                status_text = str(
                    self._rpc_value(method(axis))
                ).lower()

                connected = "positioner not connected" not in status_text
                enabled = "output not enabled" not in status_text
                moving = "moving" in status_text
                in_target_range = "in target range" in status_text
                eot_forward = "forward limit reached" in status_text
                eot_backward = "backward limit reached" in status_text
                grounded = "grounded" in status_text

                flags = {
                    "connected": connected,
                    "enabled": enabled,
                    "moving": moving,
                    "in_target_range": in_target_range,
                    "eot_forward": eot_forward,
                    "eot_backward": eot_backward,
                    "grounded": grounded,
                }

                # Preserve support for parameter filtering.
                if parameters is not None:
                    flags = {
                        name: value
                        for name, value in flags.items()
                        if name in parameters
                    }

                result[axis] = flags

            except Exception as exc:
                print(
                    f"Axis {axis} combined status failed: {exc}"
                )
                result[axis] = {
                    "connected": False,
                    "enabled": False,
                    "moving": False,
                    "in_target_range": False,
                    "eot_forward": False,
                    "eot_backward": False,
                    "grounded": False,
                }

        return result
    
    def _read_positions_and_voltages(self, ax):
        amc = self.main.device_manager.devices.get(
            "nanopositionner",
            None,
        )
        if amc is None:
            return None, None

        control = getattr(amc, "control", None)
        method = getattr(
            control,
            "getPositionsAndVoltages",
            None,
        )
        if not callable(method):
            return None, None

        try:
            values = self._rpc_value(method())

            if not isinstance(values, (tuple, list)):
                return None, None

            if len(values) < 6:
                return None, None

            position = values[ax]
            voltage = values[ax + 3]

            return position, voltage
        except Exception as exc:
            print(
                f"Axis {ax} batch position/voltage "
                f"read failed: {exc}"
            )
            return None, None
    
    def update_status(self, status=None,axes=None):
        if status is None:
            try:
                status = self._read_axis_status(axes=axes)
            except Exception as exc:
                print(f"Could not read NanoPositioner status: {exc}")
                return

        if status is None:
            return

        for axis, flags in status.items():
            label = self.moving_labels.get(axis)
            if label is None:
                continue

            if not flags["connected"]:
                label.setText("Disconnected")
                label.setStyleSheet("color: red")
            elif flags["moving"]:
                label.setText("Moving")
                label.setStyleSheet("color: orange")
            elif flags["in_target_range"]:
                label.setText("In Range")
                label.setStyleSheet("color: green")
            else:
                label.setText("Connected")
                label.setStyleSheet("color: green")

            enable = self.enable_checks.get(axis)
            if enable is not None:
                enable.blockSignals(True)
                enable.setChecked(bool(flags["enabled"]))
                enable.blockSignals(False)

            target_state = getattr(
                self,
                "target_range_labels",
                {},
            ).get(axis)
            
            if target_state is not None:
                in_range = bool(flags["in_target_range"])

                target_state.blockSignals(True)
                target_state.setChecked(in_range)
                target_state.blockSignals(False)

                target_state.setToolTip(
                    "In target range"
                    if in_range
                    else "Outside target range"
                )
                
            if flags["eot_forward"]:
                self.fwd_lim_labels[axis].setChecked(True)
                self.fwd_lim_labels[axis].setToolTip("Forward end of travel reached")

            if flags["eot_backward"]:
                self.bkw_lim_labels[axis].setChecked(True)
                self.bkw_lim_labels[axis].setToolTip("Backward end of travel reached")

    def _set_axis_enabled(self, axis, enabled):
        try:
            device = self.main.device_manager.devices.get("nanopositionner", None)
            device.control.setControlOutput(axis, enabled)
            self.update_status(axes=[axis])
        except Exception as exc:
            QMessageBox.critical(
                self,
                "NanoPositioner control error",
                str(exc),
            )

    def _set_control_loop(self, axis, enabled):
        try:
            device = self.main.device_manager.devices.get("nanopositionner", None)
            device.control.setControlMove(axis, enabled)
            self.update_status(axes=[axis])
        except Exception as exc:
            QMessageBox.critical(
                self,
                "NanoPositioner control error",
                str(exc),
            )

    def _rpc_value(self, value):
        """Unwrap normal values and reject AMC JSON-RPC error dictionaries."""
        if isinstance(value, dict):
            if "code" in value:
                raise RuntimeError(
                    f"AMC error {value.get('code')}: "
                    f"{value.get('message', 'Unknown error')}"
                )
            if "result" in value:
                return value["result"]
        return value

    def _try_axis_methods(self, owner_name, name, axis):
        owner = getattr(
            self.main.device_manager.devices.get("nanopositionner", None),
            owner_name,
            None,
        )
        if owner is None:
            print(f"Axis {axis} owner {owner_name} not found")
            return None

        method = getattr(owner, name, None)
        if not callable(method):
            print(f"Axis {axis} method {owner_name}.{name} not found or not callable")
            return None

        try:
            value = method(axis)
            if isinstance(value, dict) and "code" in value:
                try:
                    value = method()
                except Exception:
                    return None

            return self._rpc_value(value)
        except (AttributeError, RuntimeError, Exception):
            print(f"Axis {axis} method {owner_name}.{name} failed")
        return None

    def refresh_initial_values(self):
        device = self.main.device_manager.devices.get("nanopositionner", None)
        if device is None:
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(False)
            self.btn_connect.blockSignals(False)
            return

        self.btn_connect.blockSignals(True)
        self.btn_connect.setChecked(True)
        self.btn_connect.blockSignals(False)
        
        for axis in (0, 1, 2):
            snapshot = self._read_axis_snapshot(axis)
            self._apply_axis_snapshot(axis, snapshot)

        self.update_status()
        
    def _read_axis_snapshot(self, ax, parameters=None):
        if parameters is None:
            parameters = {
                "position",
                "target",
                "target_range",
                "amplitude",
                "frequency",
                "reference",
                "voltage",
                "enabled",
                "control_loop",
                "is_referenced",
            }

        snapshot = {}

        if {"position", "voltage"}.issubset(parameters):
            position, voltage = (
                self._read_positions_and_voltages(ax)
            )

            if "position" in parameters:
                snapshot["position"] = position
            if "voltage" in parameters:
                snapshot["voltage"] = voltage

            parameters = set(parameters) - {
                "position",
                "voltage",
            }

        parameter_methods = {
            "position": ("move", "getPosition"),
            "target": ("move", "getControlTargetPosition"),
            "target_range": ("control", "getControlTargetRange"),
            "amplitude": ("control", "getControlAmplitude"),
            "frequency": ("control", "getControlFrequency"),
            "reference": ("control", "getReferencePosition"),
            "voltage": ("control", "getCurrentOutputVoltage"),
            "enabled": ("control", "getControlOutput"),
            "control_loop": ("control", "getControlMove"),
            "is_referenced": ("status", "getStatusReference"),
        }

        for parameter in parameters:
            owner_name, method_name = parameter_methods[parameter]
            snapshot[parameter] = self._try_axis_methods(
                owner_name,
                method_name,
                ax,
            )

        return snapshot
    
    def _apply_axis_snapshot(
        self,
        ax,
        snapshot,
        update_status=True,
    ):
        position = snapshot.get("position")
        if position is not None:
            position_um = int(position) / 1000
            self.cont_labels[ax].setText(
                f"{float(position_um):g}"
            )

        target = snapshot.get("target")
        if target is not None:
            target_um = int(target) / 1000
            self.target_inputs[ax].blockSignals(True)
            self.target_inputs[ax].setText(
                f"{float(target_um):g}"
            )
            self.target_inputs[ax].blockSignals(False)

        target_range = snapshot.get("target_range")
        if target_range is not None:
            self.rng_inputs[ax].blockSignals(True)
            self.rng_inputs[ax].setText(
                str(self._rpc_value(target_range))
            )
            self.rng_inputs[ax].blockSignals(False)

        amplitude = snapshot.get("amplitude")
        if amplitude is not None:
            amplitude_v = int(amplitude) / 1000
            self.amplitude_inputs[ax].blockSignals(True)
            self.amplitude_inputs[ax].setText(
                f"{float(amplitude_v):g}"
            )
            self.amplitude_inputs[ax].blockSignals(False)

        frequency = snapshot.get("frequency")
        if frequency is not None:
            frequency_hz = int(frequency) / 1000
            self.frequency_inputs[ax].blockSignals(True)
            self.frequency_inputs[ax].setText(
                f"{float(frequency_hz):g}"
            )
            self.frequency_inputs[ax].blockSignals(False)

        reference = snapshot.get("reference")
        if reference is not None:
            reference_um = int(reference) / 1000
            self.reference_labels[ax].setText(
                f"{float(reference_um):g}"
            )

        is_referenced = snapshot.get("is_referenced")
        if is_referenced is not None:
            valid = self.valid_checks[ax]
            valid.blockSignals(True)
            valid.setChecked(bool(is_referenced))
            valid.blockSignals(False)

        voltage = snapshot.get("voltage")
        if voltage is not None:
            voltage_mv = int(voltage) / 1000
            self.read_voltage_labels[ax].setText(
                f"{float(voltage_mv):g}"
            )

        enabled = snapshot.get("enabled")
        if enabled is not None:
            self.enable_checks[ax].blockSignals(True)
            self.enable_checks[ax].setChecked(bool(enabled))
            self.enable_checks[ax].blockSignals(False)

        control_loop = snapshot.get("control_loop")
        if control_loop is not None:
            self.ctrl_loop_checks[ax].blockSignals(True)
            self.ctrl_loop_checks[ax].setChecked(
                bool(control_loop)
            )
            self.ctrl_loop_checks[ax].blockSignals(False)

        if update_status:
            self.update_status(axes=[ax])
            
class UI_FilterWheel(DraggableFrame):
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window
        
        self._esp300_queue = deque()
        self._esp300_busy = False
        self._esp300_thread = None
        self._esp300_worker = None
        
        self.setFrameShape(QFrame.StyledPanel)
        self.axis_pos_labels = []
        self._build()
        
    def _build(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(5)
        self.layout.setContentsMargins(5, 1, 5, 1)
        
        
        layer0 = QHBoxLayout()
        layer0.addWidget(QLabel('FilterWheel'))
        
        layer0.addStretch()
        
        self.btn_connect = LightIndicator("Con.")
        self.btn_connect.setLayoutDirection(Qt.RightToLeft)
        self.btn_connect.setToolTip("Connect/Disconnect")
        
        self.btn_connect.toggled.connect(self.connect_toggle)
        layer0.addWidget(self.btn_connect)
        self.layout.addLayout(layer0)
        layer1 = QHBoxLayout()
        
        self.btn_toggle_apd = QPushButton('APD')        
        self.btn_toggle_apd.setStyleSheet("QPushButton:checked {background-color : red; color: black}")      
        self.btn_toggle_apd.setCheckable(True)
        self.btn_toggle_apd.clicked.connect(lambda checked: self.filter_wheel_send_cmd(command = 'apd'))
        layer1.addWidget(self.btn_toggle_apd)
        
        layer1.addStretch()
        
        self.btn_toggle_wlight = QPushButton('Light')        
        self.btn_toggle_wlight.setCheckable(True)
        self.btn_toggle_wlight.setStyleSheet("QPushButton:checked {background-color : red; color: black}")      
        self.btn_toggle_wlight.clicked.connect(lambda checked: self.filter_wheel_send_cmd(command = 'white_light'))
        layer1.addWidget(self.btn_toggle_wlight)
        
        
        layer2 = QHBoxLayout()
        
        config = configparser.ConfigParser()
        config.read(r"data\settings\instruments_configs\filterwheel.ini")
        
        layer2.addWidget(QLabel('Filter Wheel: '))
        
        self.filter_wheel = MyQComboBox()        
        self.filter_wheel.setMaxVisibleItems(16)
        for k,v in config.items("Filters"):
            self.filter_wheel.addItem(k,v)    
            
            
        self.filter_wheel.currentIndexChanged.connect(lambda : self.filter_wheel_send_cmd(command = 'filterwheel'))
        layer2.addWidget(self.filter_wheel)
        
        layer2.addStretch()
        
        layer3 = QHBoxLayout()
        
        layer3.addWidget(QLabel('Filter: '))
        
        self.filter_notch = MyQComboBox()        
        
        for k,v in config.items("Notch"):
            self.filter_notch.addItem(k,v)    
            
        self.filter_notch.currentIndexChanged.connect(lambda index : self.esp300_send_cmds(2,self.filter_notch.itemData(index)) if index != -1 else None)
        layer3.addWidget(self.filter_notch)
        
        filter_pos = QLabel("0.0")
        filter_pos.setFixedWidth(50)
        self.axis_pos_labels.append(filter_pos)
        layer3.addWidget(filter_pos)
        layer3.addStretch()
        
        layer3.addWidget(QLabel('Detection: '))
        self.detection_path = MyQComboBox()   
        
        for k,v in config.items("Detection"):
            self.detection_path.addItem(k,v)     
            
        self.detection_path.currentIndexChanged.connect(lambda index : self.esp300_send_cmds(3,self.filter_notch.itemData(index)) if index != -1 else None)
        layer3.addWidget(self.detection_path)
        
        detection_pos = QLabel("0.0")
        detection_pos.setFixedWidth(50)
        self.axis_pos_labels.append(detection_pos)
        layer3.addWidget(detection_pos)
        
        
        
        self.layout.addLayout(layer1)
        self.layout.addLayout(layer2)
        self.layout.addLayout(layer3)
        

    def connect_toggle(self, checked):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        try:
            if checked:
                device_manager.connect_device("ESP300")
            else:
                device_manager.disconnect_device("ESP300")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "ESP300 error",
                f"Failed to {'connect' if checked else 'disconnect'}: {exc}",
            )
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(not checked)
            self.btn_connect.blockSignals(False)
            return

    
    def esp300_send_cmds(self,axis,target_pos):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("ESP300", None)
        if device is None:
            QMessageBox.warning(
                self,
                "ESP300 error",
                "ESP300 not found.",
            )
            return
        
        self._esp300_queue.append((device, axis, target_pos))
        self._start_next_esp300_command()
        
    def _start_next_esp300_command(self):
        if self._esp300_busy or not self._esp300_queue:
            return
        
        device, axis, target_pos = self._esp300_queue.popleft()
        self._esp300_busy = True
        
        self._esp300_thread = QThread()
        self._esp300_thread.setObjectName(f"ESP300 Visa Communication Worker")
        self._esp300_worker = VisaWorker(
            device.device_visa,
            axis,
            target_pos,
        )
        self._esp300_worker.moveToThread(self._esp300_thread)

        self._esp300_thread.started.connect(self._esp300_worker.run)
        self._esp300_worker.error.connect(self._on_error)
        self._esp300_worker.curr_val.connect(lambda value, a=axis - 2:self._value_update(value, a))

        self._esp300_worker.finished.connect(self._esp300_thread.quit)
        self._esp300_worker.finished.connect(self._esp300_worker.deleteLater)
        self._esp300_thread.finished.connect(self._esp300_thread.deleteLater)
        self._esp300_thread.finished.connect(self._esp300_command_finished)

        self._esp300_thread.start()
        
    def _esp300_command_finished(self):
        self._esp300_busy = False
        self._esp300_thread = None
        self._esp300_worker = None
        self._start_next_esp300_command()
        
    def _value_update(self,value,axis):
        self.axis_pos_labels[axis].setText(f"{value:.2g}")
    
    def _on_error(self, messages):
        QMessageBox.warning(self, f"ESP300 visa error", f"Error: {messages}")

    def _clear_cont_refs(self):
        self._cont_thread = None
        self._cont_worker = None
        
    def filter_wheel_send_cmd(self,command):
        device_manager = getattr(self.main,"device_manager",None)
        if device_manager is None:
            print("Device Manager not found")
            print('Could not toggle power APDs')
            return
        
        
        device = device_manager.devices.get("FilterWheel", None)
        if device is None:
            QMessageBox.warning(
                self,
                "FilterWheel error",
                "FilterWheel not found.",
            )
            return
        
        previous_apd = getattr(self, "_apd_state", False)
        previous_light = getattr(self, "_white_light_state", False)
        previous_filter = getattr(self, "_filter_wheel_index", 0)
        
        
        try:
            with serial.Serial(port=device.port, baudrate=device.baudrate, timeout=1) as ser:
                if command == 'apd':
                    self.power_apds(ser)
                    self._apd_state = self.btn_toggle_apd.isChecked()
                elif command == 'white_light':
                    self.power_whitelight(ser)
                    self._white_light_state = self.btn_toggle_wlight.isChecked()
                elif command == "filterwheel":
                    self.set_filterwheel(ser,device)
                    self._filter_wheel_index = self.filter_wheel.currentIndex()
        except Exception as e:
            if command == "apd":
                self.btn_toggle_apd.blockSignals(True)
                self.btn_toggle_apd.setChecked(previous_apd)
                self.btn_toggle_apd.blockSignals(False)
                self._apd_state = previous_apd

            elif command == "white_light":
                self.btn_toggle_wlight.blockSignals(True)
                self.btn_toggle_wlight.setChecked(previous_light)
                self.btn_toggle_wlight.blockSignals(False)
                self._white_light_state = previous_light

            elif command == "filterwheel":
                self.filter_wheel.blockSignals(True)
                self.filter_wheel.setCurrentIndex(previous_filter)
                self.filter_wheel.blockSignals(False)
                self._filter_wheel_index = previous_filter

            print(f"Serial communication for command {command} failed with error: {e}")
        
        
    def power_apds(self,ser):
        if self.btn_toggle_apd.isChecked():
            if self.btn_toggle_wlight.isChecked():
                QMessageBox.warning(
                    self,
                    "APD error",
                    "Cannot power on APDs when white light is on.",
                )
                raise ValueError("APD supply cannot be on when white light is on")
        
        self._power_whitelight(ser,False)
        time.sleep(0.1)
        self._power_apds(ser, self.btn_toggle_apd.isChecked())
        
        return
    
    def power_whitelight(self,ser):
        if self.btn_toggle_apd.isChecked():
            if self.btn_toggle_wlight.isChecked():
                QMessageBox.warning(
                    self,
                    "White light error",
                    "Cannot power on white light when APDs are on.",
                )
                raise ValueError("White light supply cannot be on when APDs are on")
        
        self._power_apds(ser,False)
        time.sleep(0.1)
        self._power_whitelight(ser, self.btn_toggle_wlight.isChecked())
        
        return
        

    def set_filterwheel(self,ser,device):
        if self.btn_toggle_apd.isChecked():
            QMessageBox.warning(
                self,
                "Filter Wheel error",
                "Cannot change filterwheel slot when APDs are on.",
            )
            raise ValueError("Cannot change filterwheel slot when APDs are on.")
        
        
        slot = int(self.filter_wheel.currentIndex())
        def _wait_motion_complete(timeout_s):
            t0 = time.monotonic()
            silent = 0
            while time.monotonic() - t0 < timeout_s:
                resp = self._send_cmd(ser, "SC", delay=0.1)
                if "0009" in resp:
                    return True
                silent = silent + 1 if not resp else 0
                if silent >= 20:
                    raise TimeoutError("Filter wheel driver stopped responding.")
            raise TimeoutError("Filter wheel motion did not complete within %.0f s." % timeout_s)
        
        slot = int(slot)
        if slot == 15:
            slot = 0.5
        if not 0 <= slot <= 14:
            raise ValueError("Invalid wheel slot: %r (must be 0-14)" % slot)
        offset = device.offset
        target_steps = int(-(slot + offset) * device.steps)
        
        self._power_apds(ser,False)
        time.sleep(0.1)
        self._seek_home_precise(ser)
        self._send_cmd(ser, "VE1.0")
        self._send_cmd(ser, "FP%d" % target_steps)
        time.sleep(0.2)
        _wait_motion_complete(device.timeout)
                

    
    def _send_cmd(self, drive, command, delay=0.05):
        drive.write(f"{command}\r".encode('ascii'))
        time.sleep(delay)
        return drive.read_until(b'\r').decode('ascii').strip()

    def _power_apds(self, drive, state):
        cmd = "IL1" if state else "IH1"
        self._send_cmd(drive, cmd)
        time.sleep(0.1)
        self._send_cmd(drive, cmd) 

    def _power_whitelight(self, drive, state):
        if state:
            self._send_cmd(drive, "IL2")
        else:
            self._send_cmd(drive, "IH2")

    def _seek_home_precise(self, drive):
        
        self._send_cmd(drive, "SK")
        time.sleep(0.1)
        self._send_cmd(drive, "VE1.0")
        self._send_cmd(drive, "SH6L")
        time.sleep(0.1)
        self._send_cmd(drive, "SP0")
        time.sleep(0.01)
        
        while True:
            bits = self._send_cmd(drive, "IS").replace("IS=", "")
            if len(bits) >= 4 and bits[3] == '0':
                break
            self._send_cmd(drive, "DI10")
            self._send_cmd(drive, "FL")
            time.sleep(0.01)
            
        self._send_cmd(drive, "SP0")
        time.sleep(0.1)

    def refresh_initial_values(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("ESP300")
        if device is not None:
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(True)
            self.btn_connect.blockSignals(False)
            
            self.btn_toggle_wlight.setChecked(False)
            # self.filter_wheel.setCurrentIndex(0)
            
            # self.filter_wheel_send_cmd('white_light')
            # self.filter_wheel_send_cmd('filterwheel')
            
            # notch_index = self.filter_notch.currentIndex()
            # if notch_index == 0:
            #     notch_position = self.filter_notch.itemData(notch_index)
            #     self.esp300_send_cmds(2, notch_position)
            # else:
            #     self.filter_notch.setCurrentIndex(0)
                
            # det_path_index = self.detection_path.currentIndex()
            # if det_path_index == 0:
            #     det_path_position = self.detection_path.itemData(det_path_index)
            #     self.esp300_send_cmds(3, det_path_position)
            # else:
            #     self.detection_path.setCurrentIndex(0)
                                   
class UI_PowerMeter(DraggableFrame):
    def __init__(self,main_window,key):
        super().__init__(key=key)
        self.main = main_window
        
        self.setFrameShape(QFrame.StyledPanel)
        
        
        self._build()
        
    def _build(self):
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(5)
        self.layout.setContentsMargins(5, 1, 5, 1)
        
        layer0 = QHBoxLayout()
        layer0.addWidget(QLabel('Thorlabs PM100A'))
        
        layer0.addStretch()
        
        
        self.btn_connect = LightIndicator("Con.")
        self.btn_connect.setLayoutDirection(Qt.RightToLeft)
        self.btn_connect.setToolTip("Connect/Disconnect")
        
        self.btn_connect.toggled.connect(self.connect_toggle)
        layer0.addWidget(self.btn_connect)
        self.layout.addLayout(layer0)

        layer1 = QHBoxLayout()
        
        self.wavelength = RevertableLineEdit()       
        self.wavelength.editingFinished.connect(self._set_powermeter)
        self.wavelength.setFixedWidth(50)
        
        
        self.range = QLabel('Range: ------ W')
        
        self.btn_autorange = QPushButton('Autorange')        
        self.btn_autorange.setCheckable(True)
        self.btn_autorange.setStyleSheet("QPushButton:checked {background-color : green; color: black}")      
        self.btn_autorange.toggled.connect(self._set_powermeter)
        
        
        
        layer2 = QHBoxLayout()
        
        self.power = QLabel('Power: ------ W')
      

        self.btn_update = QPushButton('Update')        
        self.btn_update.clicked.connect(self.refresh_initial_values)
        
        self.attenuation = LabeledLineEdit("Attenuation")       
        self.attenuation.line_edit.editingFinished.connect(self._set_powermeter)
        
        self.btn_read_cont = QCheckBox("Cont.")
        self.btn_read_cont.toggled.connect(self.on_continuous_toggled)

        self.btn_power_graph = QCheckBox("Graph")
        self.btn_power_graph.toggled.connect(self.power_graph_toggle)

        
        
        
        layer1.addWidget(QLabel('WL: '))
        layer1.addWidget(self.wavelength)
        layer1.addWidget(QLabel('nm'))

        layer1.addStretch()
        layer1.addWidget(self.btn_autorange)
        layer1.addWidget(self.range)
        layer1.addStretch()


        
        layer2.addWidget(self.power)
        layer2.addWidget(self.btn_update)

        layer2.addWidget(self.btn_read_cont)
        layer2.addWidget(self.btn_power_graph)
        
        layer2.addStretch()
        
        layer2.addWidget(self.attenuation)
        

        self.layout.addLayout(layer1)
        self.layout.addLayout(layer2)
        

    def connect_toggle(self, checked):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )

        try:
            if checked:
                device_manager.connect_device("PM100A")
                self.refresh_initial_values()
            else:
                self.btn_read_cont.blockSignals(True)
                self.btn_read_cont.setChecked(False)
                self.btn_read_cont.blockSignals(False)

                self._stop_continuous_read()
                device_manager.disconnect_device("PM100A")
        except Exception as exc:
            QMessageBox.critical(
                self,
                "PM100A error",
                f"Failed to {'connect' if checked else 'disconnect'}: {exc}",
            )

            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(not checked)
            self.btn_connect.blockSignals(False)

    def on_continuous_toggled(self, checked):
        if checked:
            self._start_continuous_read()
            if getattr(self.main, "graph_power_graph", None):
                self.main.graph_power_graph.graph.resume()
        else:
            self._stop_continuous_read()
            if getattr(self.main, "graph_power_graph", None):
                self.main.graph_power_graph.graph.pause()

    def power_graph_toggle(self, checked):
        if checked:
            self.main.graph_power_graph = RateGraph(self.main,parent = self,title="PM100A Power",ylabel="Power (W)",channels = (0,), total = False)
            self.main.graph_power_graph.show()
        else:
            if getattr(self.main, "graph_power_graph", None):
                self.main.graph_power_graph.close()
                self.main.graph_power_graph = None

    def read_power_only(self, device=None):
        """Read only the PM100A power value."""
        if device is None:
            raise RuntimeError(
                "PM100A is not connected."
            )

        if hasattr(device, "read_w"):
            return float(device.read_w())

        return  0.0

    def _start_continuous_read(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )

        if device_manager is None:
            return

        device = device_manager.devices.get(
            "PM100A",
            None,
        )

        if device is None:
            QMessageBox.warning(
                self,
                "PM100A error",
                "PM100A not found.",
            )
            self.btn_read_cont.blockSignals(True)
            self.btn_read_cont.setChecked(False)
            self.btn_read_cont.blockSignals(False)
            return

        if (
            hasattr(self, "_cont_thread")
            and self._cont_thread is not None
            and self._cont_thread.isRunning()
        ):
            return

        self._cont_thread = QThread()
        self._cont_thread.setObjectName(f"PowerMeter TL PM100A Continuous Read Worker")
        self._cont_worker = ContinuousReadWorker(
            lambda: self.read_power_only(device),
            interval_ms=500,
        )
        self._cont_worker.moveToThread(self._cont_thread)

        self._cont_thread.started.connect(self._cont_worker.run)
        self._cont_worker.reading.connect(self._on_continuous_reading)
        self._cont_worker.error.connect(self._on_continuous_error)

        self._cont_worker.finished.connect(self._cont_thread.quit)
        self._cont_worker.finished.connect(self._cont_worker.deleteLater)
        self._cont_thread.finished.connect(self._cont_thread.deleteLater)
        self._cont_thread.finished.connect(self._clear_cont_refs)

        self._cont_thread.start()

    def _stop_continuous_read(self):
        worker = getattr(
            self,
            "_cont_worker",
            None,
        )

        if worker is not None:
            worker.stop()

    def _on_continuous_reading(self, value):
        power = float(value)
        self.power.setText(
            f"Power: {power:.2e} W"
        )

        graph = getattr(
            self.main,
            "graph_power_graph",
            None,
        )

        if (
            self.btn_power_graph.isChecked()
            and graph is not None
        ):
            graph.add_data(power)

    def _on_continuous_error(self, message):
        QMessageBox.critical(
            self,
            "PM100A read error",
            message,
        )

        self.btn_read_cont.blockSignals(True)
        self.btn_read_cont.setChecked(False)
        self.btn_read_cont.blockSignals(False)

    def _clear_cont_refs(self):
        self._cont_thread = None
        self._cont_worker = None
        
    def _graph_closed(self):
        self.btn_power_graph.blockSignals(True)
        self.btn_power_graph.setChecked(False)
        self.btn_power_graph.blockSignals(False)

        self.main.graph_power_graph = None
        
        
    def _set_powermeter(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("PM100A", None)
        if device is None:
            QMessageBox.warning(
                self,
                "PM100A error",
                "PM100A not found.",
            )
            return
        
        self._thread = QThread()
        self._thread.setObjectName(f"PowerMeter TL PM100A Communication Worker")
        self._worker = CommWorker(device,self.set_powermeter)
        self._worker.moveToThread(self._thread)

        self._worker.kwargs = {
                                  "wavelength"  : self.wavelength.text(),
                                  "user_attenuation"      : self.attenuation.text(), 
                                  "power_auto_range"      : self.btn_autorange.isChecked()
                                  }

        self._thread.started.connect(self._worker.run)
        self._worker.error.connect(self._on_measure_error)
        self._worker.value_error.connect(self._on_value_error)

        self._worker.finished.connect(self.refresh_initial_values)
        
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

        

    def _on_value_error(self, messages):
        for value in messages:
            QMessageBox.warning(self, f"Invalid numeric value", f"Invalid numeric value for {value}")

    def _on_measure_error(self, message):
        QMessageBox.critical(self, "Comm. error", message)
        
    def set_powermeter(self,device = None, wavelength = None,  user_attenuation = None, power_auto_range = None):
        invalid_parameters = []
        if device is None:
            raise RuntimeError("Device is not connected. Cannot set powermeter parameters.")
        device.configure(wl=wavelength, p_auto = power_auto_range, att = user_attenuation)
    
    def get_powermeter(self,device = None):
        if device is None:
            raise RuntimeError("Device is not connected. Cannot get laser parameters.")
        
        user_attenuation = device.user_attenuation()
        wavelength = device.get_wavelength()
        power_auto_range = device.get_current_autorange()
        power_range = device.get_current_range()
        readval = device.read_w()
        
        return user_attenuation, wavelength, power_auto_range, power_range, readval


    def refresh_initial_values(self):
        device_manager = getattr(
            self.main,
            "device_manager",
            None,
        )
        device = device_manager.devices.get("PM100A")
        if device is not None:
            self.btn_connect.blockSignals(True)
            self.btn_connect.setChecked(True)
            self.btn_connect.blockSignals(False)
            user_attenuation, wavelength, power_auto_range, power_range, readval = self.get_powermeter(device)
            
            self.btn_autorange.blockSignals(True)
            self.btn_autorange.setChecked(power_auto_range)
            self.btn_autorange.blockSignals(False)
            
            self.wavelength.blockSignals(True)
            self.wavelength.setText(str(wavelength))
            self.wavelength.blockSignals(False)
            
            self.range.blockSignals(True)
            self.range.setText(f"Range: {power_range:.2E} W")
            self.range.blockSignals(False)
            
            self.attenuation.blockSignals(True)            
            self.attenuation.line_edit.setText(str(user_attenuation))
            self.attenuation.blockSignals(False)
            
            
            self.power.setText(f"Power: {readval:.2E} W")
                
    
    