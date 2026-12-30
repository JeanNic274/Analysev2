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
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QSizePolicy, QInputDialog, QLabel, QFrame, QCheckBox, QDoubleSpinBox, QFormLayout, QComboBox
from PySide6 import QtGui
from PySide6.QtCore import QTimer

temp_msg("importing matplotlib")
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
from matplotlib import ticker
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1 import make_axes_locatable

temp_msg("importing map funcs")
from Python.app.Plotting.map import MultiSlider, build_colormap_from_handles, DraggableCursor
from Python.app.ui.tools import HistoryInputDialog, StackedPairHBoxLayout, LabeledLineEdit

plt.rcParams.update({
    "font.size": 16,
    "legend.fontsize": 11,
})

class BasePlot(QWidget):
    def __init__(self, main_window, buttons = [],xlim = None,yaxis = None, xaxis = None, title = "",ylab = "", xlab = "",n_lines = 1,orientation = 'H'):
        super().__init__()
        self.main = main_window
        self.orientation = orientation
        
        self.start_time = time.monotonic()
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
        self.cursors = []
        

        sizePolicy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setSizePolicy(sizePolicy)

        self._build()

    def _build(self):
        if self.orientation=='V':
            self.main_layout = QVBoxLayout(self)
            self.button_layout = StackedPairHBoxLayout()
        elif self.orientation == 'H':
            self.main_layout = QHBoxLayout(self)
            self.button_layout = QVBoxLayout()
        else:
            self.main_layout = QHBoxLayout(self)
            self.button_layout = QVBoxLayout()
            
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        self.button_layout.setContentsMargins(5, 5, 5, 5)
        self.button_layout.setSpacing(1)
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

        self.button_layout.addWidget(QWidget())
        self.button_layout.addStretch()

        self.cursor_selector = QComboBox()
        self.cursor_selector.setFixedWidth(100)
        self.cursor_selector.currentIndexChanged.connect(
            self._select_cursor
        )
        self.button_layout.addWidget(QLabel("Cursors"))
        self.button_layout.addWidget(self.cursor_selector)

        btn_add_cursor = QPushButton("Add Cursor")
        btn_add_cursor.clicked.connect(self.add_cursor)
        self.button_layout.addWidget(btn_add_cursor)

        self.cursor_visible = QCheckBox("Visible")
        self.cursor_visible.setChecked(True)
        self.cursor_visible.setEnabled(False)
        self.cursor_visible.toggled.connect(
            self._set_selected_cursor_visible
        )
        self.button_layout.addWidget(self.cursor_visible)

        self.cursor_x = LabeledLineEdit("X: ",horizontal=True)
        self.cursor_x.setFixedWidth(100)
        self.cursor_y = LabeledLineEdit("Y: ",horizontal=True)
        self.cursor_y.setFixedWidth(100)

        self.cursor_x.line_edit.editingFinished.connect(self._set_cursor_x)
        self.cursor_y.line_edit.editingFinished.connect(self._set_cursor_y)

        self.button_layout.addWidget(self.cursor_x)
        self.button_layout.addWidget(self.cursor_y)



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

    def add_cursor(self):
        x = sum(self.ax.get_xlim()) / 2
        y = sum(self.ax.get_ylim()) / 2

        cursor = DraggableCursor(
            self.ax,
            x_init=x,
            y_init=y,
            color="yellow",
            on_changed=self._cursor_moved,
        )
        self.cursors.append(cursor)

        self.cursor_selector.addItem(f"Cursor {len(self.cursors)}")
        self.cursor_selector.setCurrentIndex(len(self.cursors) - 1)
        self._select_cursor(len(self.cursors) - 1)

        self.canvas.draw_idle()

    def _selected_cursor(self):
        index = self.cursor_selector.currentIndex()
        if 0 <= index < len(self.cursors):
            return self.cursors[index]
        return None

    def _select_cursor(self, index):
        cursor = self.cursors[index] if 0 <= index < len(self.cursors) else None

        enabled = cursor is not None
        self.cursor_visible.setEnabled(enabled)
        self.cursor_x.setEnabled(enabled)
        self.cursor_y.setEnabled(enabled)

        if cursor is None:
            return

        self.cursor_visible.blockSignals(True)
        self.cursor_visible.setChecked(cursor.line1.get_visible())
        self.cursor_visible.blockSignals(False)
        self._update_cursor_fields(cursor)

    def _update_cursor_fields(self, cursor):
        x = cursor.line1.get_xdata()[0]
        y = cursor.line2.get_ydata()[0]

        self.cursor_x.blockSignals(True)
        self.cursor_y.blockSignals(True)
        self.cursor_x.line_edit.setText(f"{x:.2f}")
        self.cursor_y.line_edit.setText(f"{y:.2f}")
        self.cursor_x.blockSignals(False)
        self.cursor_y.blockSignals(False)

    def _cursor_moved(self, cursor):
        if cursor is self._selected_cursor():
            self._update_cursor_fields(cursor)

    def _set_selected_cursor_visible(self, visible):
        cursor = self._selected_cursor()
        if cursor is not None:
            cursor.set_visible(visible)

    def _set_cursor_x(self):
        x = self.cursor_x.line_edit.text()
        cursor = self._selected_cursor()
        if cursor is not None:
            cursor.set_position(x=x)

    def _set_cursor_y(self):
        y = self.cursor_y.line_edit.text()
        cursor = self._selected_cursor()
        if cursor is not None:
            cursor.set_position(y=y)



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
        self.ax.autoscale(enable=True, axis="x")
        self.ax.autoscale(enable=True, axis="y")
        self.ax.autoscale_view()
        self.canvas.draw_idle()

  
    def add_data(self,ydatas=[]):
        t = time.monotonic() - self.start_time - self.total_paused_duration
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
        self.ax.xaxis.set_major_locator(ticker.MultipleLocator(10))
        self.ax.xaxis.set_minor_locator(ticker.MultipleLocator(5))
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
            self.pause_started_at = time.monotonic()

    def resume(self):
        if self.paused:
            self.paused = False
            self.total_paused_duration += time.monotonic() - self.pause_started_at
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
        self._map_update_timer.setInterval(33)  # approx 30 fps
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
            self.ax.margins(0.01,0.01)
    
        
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
        values = {
            "#440154": self.data_min,
            "#21918c": self.data_min + 0.5 * (
                self.data_max - self.data_min
            ),
            "#FDE725": self.data_max,
        }
        self.slider.setValues(values)
        self.slider.blockSignals(False)
        self.slider_changed(values)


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
            
        self.canvas.draw()
        self._map_background = self.canvas.copy_from_bbox(self.ax.bbox)
        

class SpectrometerGraph(QWidget):
    def __init__(self,main_window,parent = None):
        super().__init__()
        self.main = main_window
        self.parent = parent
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
        self.graph = BasePlot(self,buttons = buttons, yaxis = yaxis, xlim = xlim, ylab = ylab, xlab = xlab,orientation = 'V')
        
        
        self.graph._refresh()
        
        layout.addWidget(self.graph)
        
    def update_val(self,val):
        val_idx=2
        if len(val)>3:
            val_idx=4
        self.graph.update_data(xdatas=[val[1]],ydatas=[val[val_idx]])
        
    def closeEvent(self, event):
        self.main.settings.setValue("SpectrometerGraph/windowGeometry", self.saveGeometry())
        self.main.graph_spectrometer = None
        if getattr(self,"parent") is not None:
            try:
                self.parent._graph_closed()
            except Exception as e:
                pass
        event.accept()

class RateGraph(QWidget):
    def __init__(self,main_window,parent,title="Rate Graph",ylabel="Counts",channels=(3, 4), total = True):
        super().__init__()
        self.main = main_window
        self.parent = parent
        self.title = title
        self.ylabel = ylabel
        self.channels = tuple(channels)
        self.setWindowTitle(title)
        self.include_total = total

        self.settings_path = os.path.join(
            "data",
            "settings",
            "settingsFileRateGraph.ini",
        )

        self.values = {
            f"Ch{i + 1}. Count: ": 0
            for i in range(len(self.channels))
        }
        self.values.update({
            f"Ch{i + 1}. Max: ": 0
            for i in range(len(self.channels))
        })
        self.values["Total: "] = 0
        self.values["Delta: "] = 0
        self.added_widgets = {}

        settings_obj = self.main.settings.value(
            "RateGraph/windowGeometry",
            None,
        )

        if settings_obj is not None:
            self.restoreGeometry(settings_obj)

        self.launch()

    def launch(self):
        layout = QVBoxLayout(self)

        buttons = ["axvline", "axhline", "clear"]
        xlab, ylab = ("Time (s)", self.ylabel)
        
        n_lines = len(self.channels)
        if self.include_total:
            n_lines += 1
            
        self.graph = BasePlot(
            self,
            buttons=buttons,
            yaxis="count",
            xlim=(420, 550),
            ylab=ylab,
            xlab=xlab,
            n_lines=n_lines,
        )

        for index, channel in enumerate(self.channels):
            self.graph.lines[index].set_label(f"Ch. {channel + 1}")

        if self.include_total:
            self.graph.lines[-1].set_label("Total")

        self.graph.lines[-1].set_label("Total")
        self.graph.ax.legend(loc="upper left")
        self.graph.figure.suptitle(self.title)

        font = QtGui.QFont()
        font.setPointSize(14)

        for index in range(len(self.channels)):
            count_label = QLabel(
                f"Ch{index + 1}. Count:  0"
            )
            count_label.setFrameShape(QFrame.StyledPanel)
            count_label.setFixedHeight(35)
            count_label.setFont(font)
            self.graph.button_layout.addWidget(count_label)
            self.added_widgets[f"Ch{index + 1}. Count: "] = count_label

            max_label = QLabel(
                f"Ch{index + 1}. Max:  0"
            )
            max_label.setFrameShape(QFrame.StyledPanel)
            max_label.setFixedHeight(35)
            max_label.setFont(font)
            self.graph.button_layout.addWidget(max_label)
            self.added_widgets[f"Ch{index + 1}. Max: "] = max_label

        if len(self.channels) >= 2:
            self.label_ratio = QLabel("Ratio: 0")
        else:
            self.label_ratio = QLabel("Ratio: N/A")

        self.label_ratio.setFrameShape(QFrame.StyledPanel)
        self.label_ratio.setFixedWidth(180)
        self.label_ratio.setFixedHeight(35)
        self.label_ratio.setFont(font)
        self.graph.button_layout.addWidget(self.label_ratio)

        self.graph._refresh()
        layout.addWidget(self.graph)

    def _update(self):
        for key, value in self.values.items():
            label = self.added_widgets.get(key)
            if label is not None:
                label.setText(f"{key}{value:.3e}")

        if len(self.channels) >= 2:
            first = self.values[
                f"Ch1. Count: "
            ]
            second = self.values[
                f"Ch2. Count: "
            ]

            if second:
                ratio = first / second
                self.label_ratio.setText(
                    f"Ratio: {ratio:.3g}"
                )
            else:
                self.label_ratio.setText("Ratio: inf")
        else:
            self.label_ratio.setText("Ratio: N/A")

    def add_data(self, value):
        if isinstance(value, (int, float, np.number)):
            channel_values = (float(value),)
        else:
            value = tuple(float(item) for item in value)

            if len(value) == len(self.channels):
                # Already selected by countRates_channels(), for example:
                # channels=(3, 4) -> (counts[3], counts[4])
                channel_values = value

            elif len(value) > len(self.channels):
                # Full count array. Select using the actual channel indices.
                channel_values = tuple(
                    value[index]
                    for index in self.channels
                    if index < len(value)
                )

            else:
                channel_values = value[:len(self.channels)]

        while len(channel_values) < len(self.channels):
            channel_values += (0.0,)

        if len(channel_values) > len(self.channels):
            channel_values = channel_values[:len(self.channels)]


        for index, channel_value in enumerate(channel_values):
            count_key = f"Ch{index + 1}. Count: "
            max_key = f"Ch{index + 1}. Max: "

            self.values[count_key] = channel_value
            self.values[max_key] = max(
                channel_value,
                self.values[max_key],
            )

        graph_values = list(channel_values)

        if self.include_total:
            if isinstance(value, (int, float, np.number)):
                total = float(sum(channel_values))
            elif "total" not in locals():
                total = float(sum(channel_values))

            self.values["Total: "] = total
            graph_values.append(total)

        if len(channel_values) >= 2:
            self.values["Delta: "] = (
                channel_values[1] - channel_values[0]
            )
        else:
            self.values["Delta: "] = 0.0

        self.graph.add_data(ydatas=graph_values)
        self._update()

    def closeEvent(self, event):
        self.main.settings.setValue(
            "RateGraph/windowGeometry",
            self.saveGeometry(),
        )
        if getattr(self,"parent") is not None:
            try:
                self.parent._graph_closed()
            except Exception as e:
                pass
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
    
    
    
