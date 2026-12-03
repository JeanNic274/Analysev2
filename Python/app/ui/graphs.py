import sys
from sys import float_info
import os
import time

def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()
    
temp_msg("importing numpy")
import numpy as np

temp_msg("importing PySide6")
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QSizePolicy, QInputDialog, QLabel, QFrame
from PySide6 import QtGui
from PySide6.QtCore import QTimer

temp_msg("importing matplotlib")
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1 import make_axes_locatable

temp_msg("importing map funcs")
from Python.app.Plotting.map import MultiSlider, build_colormap_from_handles
from Python.app.ui.tools import HistoryInputDialog

plt.rcParams.update({
    "font.size": 16,
    "legend.fontsize": 11,
})

class BasePlot(QWidget):
    def __init__(self, main_window, buttons = [],xlim = None,yaxis = None, xaxis = None, title = "",ylab = "", xlab = "",n_lines = 1):
        super().__init__()
        self.main = main_window

        self.start_time = time.time()
        self.paused = False
        self.pause_started_at = None
        self.total_paused_duration = 0.0
        
        self.buttons = buttons

        self.vlines = []
        self.hlines = []

        self.color = ['red','blue','orange']
        self.title = title
        self.xlim = xlim
        self.ylim = None
        self.xlab = xlab
        self.ylab = ylab
        self.xaxis = xaxis
        self.yaxis = yaxis
        self.n_lines = n_lines
        

        sizePolicy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setSizePolicy(sizePolicy)

        self._build()

    def _build(self):
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        # -----------------
        # Left: button panel
        # -----------------
        self.button_layout = QVBoxLayout()
        self.button_layout.setContentsMargins(5, 10, 5, 10)
        self.button_layout.setSpacing(5)
        if True:
            btn_get_info = QPushButton("Get Info")
            btn_get_info.setMinimumWidth(100)
            btn_get_info.clicked.connect(self._get_info)
            self.button_layout.addWidget(btn_get_info)
        if 'axvline' in self.buttons:
            btn_axvline = QPushButton("Ax V Line")
            btn_axvline.clicked.connect(self.axvline)
            self.button_layout.addWidget(btn_axvline)
        if 'axhline' in self.buttons:
            btn_axhline = QPushButton("Ax H Line")
            btn_axhline.clicked.connect(self.axhline)
            self.button_layout.addWidget(btn_axhline)
        if 'clear' in self.buttons:
            btn_clear = QPushButton("Clear")
            btn_clear.clicked.connect(self.clear_plot)
            self.button_layout.addWidget(btn_clear)

        self.button_layout.addStretch()

        # -----------------
        # Middle: matplotlib
        # -----------------
        graph_layout = QVBoxLayout()
        with plt.style.context('dark_background'):
            self.figure = Figure()
            self.canvas = FigureCanvas(self.figure)
            self.canvas.mpl_connect("button_press_event",self._on_plot_double_click)
            self.toolbar = NavigationToolbar(self.canvas, self)
            self.ax = self.figure.add_subplot(111)
            self.ax.margins(0,0.01)
    
            self.gen_axis() 
        
            self.figure.set_layout_engine('tight')
        
        #--------------------------------------------------------#
        
        graph_layout.addWidget(self.toolbar)
        graph_layout.addWidget(self.canvas)

        self.main_layout.addLayout(self.button_layout)
        self.main_layout.addLayout(graph_layout, 1)
            
    def _get_info(self):
        text, ok = HistoryInputDialog.getText(self,"Info", "Enter attribute name")
        if not ok:
            return
        obj = self
        for attr in text.split("."):
            obj = getattr(obj, attr)
        print(attr,obj)
        

    def axhline(self):
        text, ok = HistoryInputDialog.getText(self,"AxHLine", "Enter y coordinates separated by commas:")

        if not ok:
            return

        # Remove existing lines
        for line in self.hlines:
            line.remove()

        self.hlines.clear()

        if not text.strip():
            self._refresh()
            return

        try:
            y_values = [
                float(y.strip())
                for y in text.split(',')
                if y.strip()
            ]
        except ValueError:
            return
        for y in y_values:
            self.hlines.append(self.ax.axhline(y,color='yellow',alpha=0.7,zorder=-10))
        self._refresh()     
         
    def axvline(self):
        text, ok = HistoryInputDialog.getText(self,"AxVLine", "Enter x coordinates separated by commas:")

        if not ok:
            return

        # Remove existing lines
        for line in self.vlines:
            line.remove()

        self.vlines.clear()

        if not text.strip():
            self._refresh()
            return

        try:
            x_values = [
                float(x.strip())
                for x in text.split(',')
                if x.strip()
            ]
        except ValueError:
            return
        for x in x_values:
            self.vlines.append(self.ax.axvline(x,color='yellow',alpha=0.7,zorder=-10))
        self._refresh()      

    def _on_plot_double_click(self, event):
        if event.dblclick and event.inaxes == self.ax:
            text, ok = HistoryInputDialog.getText(self,"Add Text","Enter text:")

            if not ok or not text:
                return
            self.toggles['annotations'].append([event.xdata,event.ydata,text])
            self.ax.text(event.xdata,event.ydata,text)
            self.canvas.draw_idle()
            

    def _refresh(self):
        self.ax.relim()
        # if not self.xlim:
        self.ax.autoscale(enable=True, axis='x')
        # if not self.ylim:
        self.ax.autoscale(enable=True, axis='y')
        self.ax.autoscale_view()
        self.canvas.draw()
        self.canvas.flush_events()

  
    def add_data(self,ydatas=[]):
        t = time.time() - self.start_time - self.total_paused_duration
        for line,ydata in zip(self.lines,ydatas):
            line.set_data(np.append(line.get_xdata(),t),np.append(line.get_ydata(),ydata))
        self._refresh()
        
    def update_data(self,ydatas=None,xdatas=None, new_value = None):
        if ydatas is not None:
            for line,ydata in zip(self.lines,ydatas):
                line.set_ydata(ydata)
        if xdatas is not None:
            for line,xdata in zip(self.lines,xdatas):
                line.set_xdata(xdata)
            
        self._refresh()
        
    def gen_axis(self):
        self.lines = []
        self.ax.set_ylabel(self.ylab)
        self.ax.set_xlabel(self.xlab)
        self.ax.set_ylim(0,10)
        for idx in range(self.n_lines):
            line, = self.ax.plot([],[],color=self.color[idx])
            self.lines.append(line)
            
    def clear_plot(self):
        for line in self.lines:
            line.set_data([],[])
        self._refresh()
        
    def pause(self):
        if not self.paused:
            self.paused = True
            self.pause_started_at = time.time()

    def resume(self):
        if self.paused:
            self.paused = False
            self.total_paused_duration += time.time() - self.pause_started_at
            self.pause_started_at = None
        

class BaseMap(QWidget):
    def __init__(self, main_window, buttons = [],xlim = None,yaxis = None, xaxis = None, title = "",ylab = "", xlab = ""):
        super().__init__()
        self.main = main_window


        self.buttons = buttons

        self.vlines = []
        self.hlines = []


        self.title = title
        self.xlim = xlim
        self.ylim = None
        self.xlab = xlab
        self.ylab = ylab
        self.xaxis = xaxis
        self.yaxis = yaxis

        self.data_min = np.inf
        self.data_max = -np.inf


        self._pending_map_update = None
        self._map_update_timer = QTimer(self)
        self._map_update_timer.setInterval(33)  # ~30 FPS
        self._map_update_timer.timeout.connect(
            self._flush_map_update
        )


        sizePolicy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setSizePolicy(sizePolicy)

        self._build()

    def _build(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # -----------------
        # Left: button panel
        # -----------------
        button_layout = QVBoxLayout()
        button_layout.setContentsMargins(4, 4, 4, 4)
        button_layout.setSpacing(5)
        if True:
            btn_get_info = QPushButton("Get Info")
            btn_get_info.setFixedWidth(100)
            btn_get_info.clicked.connect(self._get_info)
            button_layout.addWidget(btn_get_info)
        if 'axvline' in self.buttons:
            btn_axvline = QPushButton("Ax V Line")
            btn_axvline.clicked.connect(self.axvline)
            button_layout.addWidget(btn_axvline)
        if 'axhline' in self.buttons:
            btn_axhline = QPushButton("Ax H Line")
            btn_axhline.clicked.connect(self.axhline)
            button_layout.addWidget(btn_axhline)

        button_layout.addStretch()

        graph_layout = QVBoxLayout()
        with plt.style.context('dark_background'):
            self.figure = Figure()
            self.canvas = FigureCanvas(self.figure)
            self.canvas.mpl_connect("button_press_event",self._on_plot_double_click)
            self.toolbar = NavigationToolbar(self.canvas, self)
            self.ax = self.figure.add_subplot(111)
            self.ax.margins(0,0.01)
    
        
            self.figure.set_layout_engine('tight')
            self._bg = self.canvas.copy_from_bbox(self.ax.bbox) 
            
            
        #--------------------------------------------------------#
        
            graph_layout.addWidget(self.toolbar)
            graph_layout.addWidget(self.canvas)

            main_layout.addLayout(button_layout)
            main_layout.addLayout(graph_layout, 1)
            
            self.slider_layout = QVBoxLayout()
            self.slider_layout.setContentsMargins(0,2,0,2)
            self.slider = MultiSlider()


            self.slider.valuesChanged.connect(self.slider_changed)

            self.slider_layout.addWidget(self.slider)
            main_layout.addLayout(self.slider_layout)
            self.gen_axis() 
            
    def _get_info(self):
        text, ok = HistoryInputDialog.getText(self,"Info", "Enter attribute name")
        if not ok:
            return
        obj = self
        for attr in text.split("."):
            obj = getattr(obj, attr)
        print(attr,obj)
        

    def axhline(self):
        text, ok = HistoryInputDialog.getText(self,"AxHLine", "Enter y coordinates separated by commas:")

        if not ok:
            return

        # Remove existing lines
        for line in self.hlines:
            line.remove()

        self.hlines.clear()

        if not text.strip():
            self._refresh()
            return

        try:
            y_values = [
                float(y.strip())
                for y in text.split(',')
                if y.strip()
            ]
        except ValueError:
            return
        for y in y_values:
            self.hlines.append(self.ax.axhline(y,color='yellow',alpha=0.7,zorder=-10))
        self._refresh()     
         
    def axvline(self):
        text, ok = HistoryInputDialog.getText(self,"AxVLine", "Enter x coordinates separated by commas:")

        if not ok:
            return

        # Remove existing lines
        for line in self.vlines:
            line.remove()

        self.vlines.clear()

        if not text.strip():
            self._refresh()
            return

        try:
            x_values = [
                float(x.strip())
                for x in text.split(',')
                if x.strip()
            ]
        except ValueError:
            return
        for x in x_values:
            self.vlines.append(self.ax.axvline(x,color='yellow',alpha=0.7,zorder=-10))
        self._refresh()      

    def _on_plot_double_click(self, event):
        if event.dblclick and event.inaxes == self.ax:
            text, ok = HistoryInputDialog.getText(self,"Add Text","Enter text:")

            if not ok or not text:
                return
            self.toggles['annotations'].append([event.xdata,event.ydata,text])
            self.ax.text(event.xdata,event.ydata,text)
            self.canvas.draw_idle()
            

    def _refresh(self):
        self.ax.autoscale_view()
        self.canvas.draw()
        self.canvas.flush_events()

  
    def update_data(self, data,new_value,coords = None):
        
        self._pending_map_update = (data, new_value)

        if not self._map_update_timer.isActive():
            self._map_update_timer.start()
        return
        
    def _flush_map_update(self):
        if self._pending_map_update is None:
            return

        data, new_value = self._pending_map_update
        self._pending_map_update = None

        prefix = tuple([0] * (data.ndim - 2))
        self.image.set_data(data[prefix])

        if new_value is not None and not np.isnan(new_value):
            if new_value < self.data_min:
                self.data_min = new_value
                self._update_slider_range()

            if new_value > self.data_max:
                self.data_max = new_value
                self._update_slider_range()

        self._blit_map() 

    def _update_slider_range(self):
        if not np.isfinite(self.data_min) or not np.isfinite(self.data_max):
            return
        
        if self.data_min == self.data_max:
            padding = max(abs(self.data_min) * 0.01, 1e-6)
            self.data_min -= padding
            self.data_max += padding
        self.slider.blockSignals(True)
        self.slider.setRange(
            self.data_min,
            self.data_max,
        )
        self.slider.setValues({
            "#440154": self.data_min,
            "#21918c": self.data_min + 0.5 * (
                self.data_max - self.data_min
            ),
            "#FDE725": self.data_max,
        })
        self.slider.blockSignals(False)


    def slider_changed(self,values_dict):
        if len(values_dict) < 2:
            return  # need at least 2 stops for a valid gradient

        sorted_items = sorted(values_dict.items(), key=lambda kv: kv[1])
        handle_min = sorted_items[0][1]
        handle_max = sorted_items[-1][1]

        cmap, vmin, vmax = build_colormap_from_handles(
            values_dict,
            vmin=handle_min,
            vmax=handle_max
        )

        self.image.set_cmap(cmap)
        self.image.set_clim(vmin=vmin, vmax=vmax)

        if self.colorbar is not None:
            self.colorbar.update_normal(self.image)

        self.canvas.draw_idle()
        

class SpectrometerGraph(QWidget):
    def __init__(self,main_window):
        super().__init__()
        self.main = main_window
        self.setWindowTitle('Spectrometer')
        
        settings_obj = self.main.settings.value("SpectrometerGraph/windowGeometry",None)
        
        if settings_obj is not None:
            self.restoreGeometry(settings_obj)
            
        self.launch()

    def launch(self): 
        layout = QVBoxLayout(self)
        
        buttons = [ 'axvline', 'axhline']
        yaxis = 'count'
        xlim = (420,550)
        xlab,ylab = ('Wavelength (nm)', 'Counts')
        self.graph = BasePlot(self,buttons = buttons, yaxis = yaxis, xlim = xlim, ylab = ylab, xlab = xlab)
        
        
        self.graph._refresh()
        
        layout.addWidget(self.graph)
        
    def update_val(self,val):
        self.graph.update_data(xdatas=[val[0]],ydatas=[val[2]])
        
    def closeEvent(self, event):
        self.main.settings.setValue("SpectrometerGraph/windowGeometry", self.saveGeometry())
        self.main.graph_spectrometer = None
        event.accept()
         
        
class RateGraph(QWidget):
    def __init__(self,main_window):
        super().__init__()
        self.main = main_window
        self.setWindowTitle('Rate Graph')
        
        self.settings_path = os.path.join('data','settings', "settingsFileRateGraph.ini")
        
        self.values = {'Ch1. Count: ':0,'Ch1. Max: ':0,'Ch2. Count: ':0,'Ch2. Max: ':0,'Delta: ':0}
        self.added_widgets = {}
        
        settings_obj = self.main.settings.value('RateGraph/windowGeometry',None)
        
        if settings_obj is not None:
            self.restoreGeometry(settings_obj)
            
        self.launch()

    def launch(self): 
        layout = QVBoxLayout(self)
        
        buttons = [ 'axvline', 'axhline', 'clear']
        yaxis = 'count'
        xlim = (420,550)
        xlab,ylab = ('Time (s)', 'Counts')
        self.graph = BasePlot(self,buttons = buttons, yaxis = yaxis, xlim = xlim, ylab = ylab, xlab = xlab,n_lines = 3)
        
        self.graph.lines[0].set_label('Ch. 1')
        self.graph.lines[1].set_label('Ch. 2')
        self.graph.lines[2].set_label('Total')
        self.graph.ax.legend(loc= 'upper left')
        
        font = QtGui.QFont()
        font.setPointSize(14)
        skip=True
        for k,v in self.values.items():
            label = QLabel(k+f" {v}")
            label.setFrameShape(QFrame.StyledPanel)
            label.setFixedHeight(35)
            label.setFont(font)
            self.graph.button_layout.addWidget(label)
            self.added_widgets[k] = label
            if not skip:
                line =  QFrame()
                line.setFrameShape(QFrame.HLine)
                # line.setFrameShadow(QFrame.Sunken)
                line.setStyleSheet(" border: 5px solid white ")
                self.graph.button_layout.addWidget(line)
                skip=True
            else:
                skip=False
            
        
        self.label_ratio = QLabel('Ratio: '+f" {0}")
        self.label_ratio.setFrameShape(QFrame.StyledPanel)
        self.label_ratio.setFixedWidth(180)
        self.label_ratio.setFixedHeight(35)
        self.label_ratio.setFont(font)
        self.graph.button_layout.addWidget(self.label_ratio)
        
        self.graph._refresh()
        
        layout.addWidget(self.graph)
        
    def _update(self):
        for k,v in self.values.items():
            self.added_widgets[k].setText(k+f" {v:,}")
        self.label_ratio.setText('Ratio: '+f"{self.values['Ch1. Count: ']/self.values['Ch2. Count: ']:.3g}")
                
        
        
    def add_data(self,value):
        self.values['Ch1. Max: '] = max(value[0],self.values['Ch1. Max: '])
        self.values['Ch2. Max: '] = max(value[1],self.values['Ch2. Max: '])
        self.values['Ch1. Count: '] = value[0]
        self.values['Ch2. Count: '] = value[1]
        self.values['Delta: '] = value[1]-value[0]
        self.graph.add_data(ydatas = value)
        self._update()
        
    def closeEvent(self, event):
        self.main.settings.setValue("RateGraph/windowGeometry", self.saveGeometry())
        self.main.sidebar_measure.graph_rate_graph = None
        self.main.sidebar_measure.UI_MH150.btn_rate_graph.setChecked(False)
        event.accept()


class ScanPlot1D(BasePlot):
    def __init__(self,main_window,axes, name = None):
        self.name = name
        self.buttons = [ 'axvline', 'axhline', 'clear']
        self.x_lab = "f (μm)"
        self.y_lab = "Counts/s"
        self.axes = axes
        self.axes_key = next(iter(axes))
        super().__init__(main_window,n_lines=3)
        
        
        self.xaxis = 'x'
        self.yaxis = 'count'


    def gen_axis(self):
        self.lines = []
        self.ax.set_ylabel(self.ylab)
        self.ax.set_xlabel(self.xlab)
        X = np.arange(self.axes[self.axes_key][0],self.axes[self.axes_key][1],self.axes[self.axes_key][1])
        Y= np.full_like(X,fill_value=np.nan)
        for idx in range(self.n_lines):
            line, = self.ax.plot(X,Y,color=self.color[idx])
            self.lines.append(line)
            
            
    
    def update_data(self,ydatas=None, new_value = None,coords = None):
        for line,ydata in zip(self.lines,new_value):
            line.set_data(np.append(line.get_xdata(),coords[self.axes_key]),np.append(line.get_ydata(),ydata))
            
        self._refresh()
        
    def closeEvent(self, event):
        self.main.graphs_scan[self.name] = None
        return super().closeEvent(event)
        
        
class ScanPlot2D(BaseMap):
    def __init__(self,main_window,axes, name = None):
        self.name = name
        self.buttons = [ 'axvline', 'axhline', 'clear']
        self.x_lab = "x (μm)"
        self.y_lab = "y (μm)"
        self.z_lab = "Counts/s"
        self.xmin = axes[list(axes.keys())[0]][0]
        self.xmax = axes[list(axes.keys())[0]][1]
        self.ymin = axes[list(axes.keys())[1]][0]
        self.ymax = axes[list(axes.keys())[1]][1]
        
        super().__init__(main_window)
        
        
        self.xaxis = 'x'
        self.yaxis = 'y'
        self.zaxis = 'count'


    def gen_axis(self):
        self.image = self.ax.imshow([[1,1],[1,1]],extent = (self.xmin,self.xmax,self.ymin,self.ymax), cmap='viridis', origin='lower')
        self.ax.set_aspect('equal')
        self.ax.set_ylabel(self.y_lab)
        self.ax.set_xlabel(self.x_lab)
        self.ax.set_xlim(self.xmin,self.xmax)
        self.ax.set_ylim(self.ymin,self.ymax)
        divider = make_axes_locatable(self.ax)
        cax = divider.append_axes("right", size="5%", pad=0.05)
        self.colorbar = self.figure.colorbar(self.image, cax=cax)
        self.slider.setValues({
            '#440154': 100,
            '#21918c': 80,
            '#FDE725': 60,
            
        })
        self.image.set_animated(True)

        self.canvas.draw()
        self._map_background = self.canvas.copy_from_bbox(
            self.ax.bbox
        )

        self.canvas.mpl_connect(
            "draw_event",
            self._on_canvas_draw,
        )
        
    def _blit_map(self):
        if not hasattr(self, "_map_background"):
            self.canvas.draw_idle()
            return

        self.canvas.restore_region(self._map_background)
        self.ax.draw_artist(self.image)

        self.canvas.blit(self.ax.bbox)
        self.canvas.flush_events()

    def _on_canvas_draw(self, event):
        self._map_background = self.canvas.copy_from_bbox(
            self.ax.bbox
        )
        
    def closeEvent(self, event):
        self.main.graphs_scan[self.name] = None
        return super().closeEvent(event)