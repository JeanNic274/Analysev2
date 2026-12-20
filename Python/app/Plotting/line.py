# import numpy as np
import sys
from sys import float_info
from pathlib import Path

from time import perf_counter

def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()


temp_msg('importing PySide6')
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QSizePolicy,
    QInputDialog, QComboBox, QScrollArea, QCheckBox, QLabel,
)
from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtGui import QFont

temp_msg('importing matplotlib')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from matplotlib import ticker, colors as mpl_colors

temp_msg('importing Plotting.utils')
from Python.app.Plotting.utils import *
temp_msg('importing ui.tools')
from Python.app.ui.tools import MyQComboBox, HistoryInputDialog
temp_msg('importing Processing')
from Python.app.Processing.data_import import Data_Set_Import
from Python.app.Processing.io import prevent_overwrite_file, save_figure_export, save_fit
temp_msg('importing ui.DialogWindow')
from Python.app.ui.DialogWindow import FitManager


plt.rcParams.update({
    "font.size": 16,
    "legend.fontsize": 11,
})

class BasePlot(QWidget):
    def __init__(self, main_window, xlim = None, resize_override = True):
        super().__init__()
        
        self.main = main_window
        self.EXPORT_STYLE = {"width": 6.4,"height": 4.8,"dpi": 200,"font_size": 10,"legend_font_size": 9,}
        self.save_params = {'save_name':'temp','extension':'.png','transp':True}

        self.lines = {}
        self.lines_fit = {}
        self.datasets = {}
        # self.original_d = {}
        self.fit_params = {}
        
        self.vlines = []
        self.hlines = []

        self.colors = plt.rcParams['axes.prop_cycle'].by_key()['color']
        self.available_colors = list(self.colors)
        self.used_colors = {}

        self.title = ""
        self.xlim = xlim
        self.ylim = None

        self.annotation_artists = []

        sizePolicy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setSizePolicy(sizePolicy)
        self.aspect_ratio = 0.7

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
        # self.buttons = ['normalize', 'ev_swap', 'set_title', 'set_xlim', 'set_ylim', 'axvline', 'axhline', 'set y axis', 'set y_offset']
        if 'save' in self.buttons:
            btn_save = QPushButton("Save Graph")
            btn_save.clicked.connect(self.save_graph)
            button_layout.addWidget(btn_save)
        if True:
            btn_get_info = QPushButton("Get Info")
            btn_get_info.clicked.connect(self._get_info)
            button_layout.addWidget(btn_get_info)
        if 'legend' in self.buttons:
            btn_legend = QPushButton("Legend")
            btn_legend.clicked.connect(self.legend_toggle)
            button_layout.addWidget(btn_legend)
            
        if 'normalize' in self.buttons:
            btn_normalize = QPushButton("Normalize")
            btn_normalize.clicked.connect(self.normalize)
            button_layout.addWidget(btn_normalize)
        if 'ev_swap' in self.buttons:
            btn_ev_nm_swap = QPushButton("eV/nm")
            btn_ev_nm_swap.clicked.connect(self.ev_nm_swap)
            button_layout.addWidget(btn_ev_nm_swap)
        if 'set_title' in self.buttons:
            btn_title = QPushButton("Set Title")
            btn_title.clicked.connect(self.set_title)
            button_layout.addWidget(btn_title)
        if 'set_xlim' in self.buttons:
            btn_xlim = QPushButton("Set x lim")
            btn_xlim.clicked.connect(self.set_xlim)
            button_layout.addWidget(btn_xlim)
        if 'set_ylim' in self.buttons:
            btn_ylim = QPushButton("Set y lim")
            btn_ylim.clicked.connect(self.set_ylim)
            button_layout.addWidget(btn_ylim)
        if 'axvline' in self.buttons:
            btn_axvline = QPushButton("Ax V Line")
            btn_axvline.clicked.connect(self.axvline)
            button_layout.addWidget(btn_axvline)
        if 'axhline' in self.buttons:
            btn_axhline = QPushButton("Ax H Line")
            btn_axhline.clicked.connect(self.axhline)
            button_layout.addWidget(btn_axhline)
        if True:
            # btn_yaxis_select = QComboBox("Set y axis")
            self.btn_yaxis_select = MyQComboBox()
            self.btn_yaxis_select.view().setAutoScroll(False)
            self.btn_yaxis_select.currentTextChanged.connect(self.yaxis_select)
            self.btn_yaxis_select.setFixedWidth(100)
            button_layout.addWidget(self.btn_yaxis_select)
            
            # btn_xaxis_select = QComboBox("Set x axis")
            self.btn_xaxis_select = MyQComboBox()
            self.btn_xaxis_select.view().setAutoScroll(False)
            self.btn_xaxis_select.currentTextChanged.connect(self.xaxis_select)
            self.btn_xaxis_select.setFixedWidth(100)
            button_layout.addWidget(self.btn_xaxis_select)
            btn_undo_text = QPushButton("Undo Text")
            btn_undo_text.clicked.connect(self.undo_annotation)
            button_layout.addWidget(btn_undo_text)
            btn_clear_annotations = QPushButton("Clear Text")
            btn_clear_annotations.clicked.connect(self.clear_annotations)
            button_layout.addWidget(btn_clear_annotations)

        if 'set y_offset' in self.buttons:
            btn_y_offset = QPushButton("Set y offset")
            btn_y_offset.clicked.connect(self.set_y_offset)
            button_layout.addWidget(btn_y_offset)
        if 'fit' in self.buttons:
            btn_fit_params = QPushButton("Fit")
            btn_fit_params.clicked.connect(self._open_fit_params)
            button_layout.addWidget(btn_fit_params)
            btn_save_fit = QPushButton("Save Fit")
            btn_save_fit.clicked.connect(self._save_fit)
            button_layout.addWidget(btn_save_fit)
        if True:
            btn_clear = QPushButton("Clear Graph")
            btn_clear.clicked.connect(lambda: self.remove_all(refresh=0))
            button_layout.addWidget(btn_clear)


        self.legend_scroll = QScrollArea()
        self.legend_scroll.setWidgetResizable(True)
        self.legend_scroll.setFixedWidth(100)
        self.legend_scroll.setFixedHeight(200)
        self.legend_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff
        )
        self.legend_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff
        )

        self.legend_contents = QWidget()
        self.legend_layout = QVBoxLayout(self.legend_contents)
        self.legend_layout.setContentsMargins(4, 4, 4, 4)
        self.legend_layout.setSpacing(2)
        self.legend_layout.addStretch()

        self.legend_scroll.setWidget(self.legend_contents)
        button_layout.addStretch()
        button_layout.addWidget(self.legend_scroll)

        # -----------------
        # Middle: matplotlib
        # -----------------
        graph_layout = QVBoxLayout()

        self.fig = Figure()
        self.canvas = FigureCanvas(self.fig)
        self.canvas.mpl_connect("button_press_event",self._on_plot_double_click)
        self.toolbar = NavigationToolbar(self.canvas, self)
        self.ax = self.fig.add_subplot(111)
        self.ax.margins(0,0.01)
    
        self.gen_axis() 
        
        self.fig.set_layout_engine('tight')
        
        #--------------------------------------------------------#
        
        graph_layout.addWidget(self.toolbar)

        plot_row = QHBoxLayout()
        plot_row.setContentsMargins(0, 0, 0, 0)
        plot_row.addWidget(self.canvas, 1)
        graph_layout.addLayout(plot_row)
        
        main_layout.addLayout(button_layout)
        main_layout.addLayout(graph_layout, 1)
            
    def _get_info(self):
        text, ok = HistoryInputDialog.getText(self,"Info", "Enter attribute name")
        if not ok:
            return
        obj = self
        for attr in text.split("."):
            obj = getattr(obj, attr)
        print(attr,obj)
        
        
    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = event.size().width()
        h = int(w * self.aspect_ratio)
        if w>1000:
            right_margin = int(w*0.1)
        else:
            right_margin = 0
        self.layout().setContentsMargins(int(0.3*right_margin), 0, right_margin, 0)
        self.layout().setContentsMargins(0, 0, right_margin, 0)
        usable_w = w - right_margin
        h = int(usable_w * self.aspect_ratio)
        if h > 0 and self.height() != h:
            self.setFixedHeight(h)
    
        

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
            self.hlines.append(self.ax.axhline(y,color='k',alpha=0.7,zorder=-10))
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
            self.vlines.append(self.ax.axvline(x,color='k',alpha=0.7,zorder=-10))
        self._refresh()      
        
    def normalize(self):
        self.toggles['normalize'] = (self.toggles['normalize'] + 1) % 2
        normalize_lines(
            self.lines,
            self.lines_fit,
            self.datasets,
            xlim=self.xlim,
            xaxis=self.xaxis,
            yaxis=self.yaxis,
            toggle=self.toggles['normalize'],
        )
        offset_lines(
            self,
            yoffset=self.toggles['yoffset'],
            xaxis=self.xaxis,
            yaxis=self.yaxis,
        )
        self._refresh()
        
    def set_title(self):
        title, ok = HistoryInputDialog.getText(self, 'Title', 'Enter title, if multiple attributes, separate with a comma.')
        if title and ok:
            self.title = title
            set_fig_title(self.fig,self.title,[*self.datasets.values()][0])
        else:
            self.fig.suptitle(None)
        self._refresh()
               
    def set_xlim(self):
        self.xlim, ok = HistoryInputDialog.getText(self, 'Set x axis limits', 'Enter x axis limits, seperated by comma. \nLeave a side empty for no change.')
        if self.xlim and ok:
            set_ax_lim(self.ax,self.xlim,x=True)
        self._refresh()         
        self.xlim=self.ax.get_xlim()   
         
    def set_ylim(self):
        self.ylim, ok = HistoryInputDialog.getText(self, 'Set y axis limits', 'Enter y axis limits, seperated by comma. \nLeave a side empty for no change.')
        if self.ylim and ok:
            set_ax_lim(self.ax,self.ylim,y=True)
        self._refresh() 
        self.ylim=self.ax.get_ylim() 
        
    def set_y_offset(self):
        yoffset, ok = HistoryInputDialog.getText(self, 'Set y axis offset', 'Enter value.')
        if yoffset == "":
            yoffset = 0
        if ok:
            self.toggles['yoffset'] = yoffset
            offset_lines(self,yoffset=self.toggles['yoffset'],xaxis=self.xaxis,yaxis=self.yaxis)
        self._refresh()
        
    def offset_line(self,filepath):
        offset_lines(self,filepath=filepath,xaxis=self.xaxis,yaxis=self.yaxis)
        self._refresh()

    def yaxis_select(self,yaxis):
        self.yaxis = yaxis
        self.refresh_curves() 
        
    def xaxis_select(self,xaxis):
        self.xaxis = xaxis
        self.refresh_curves() 
        
        
    def _open_fit_params(self):
        dialog = FitManager(self)
        dialog.show()
        
    def _save_fit(self):
        filename, ok = HistoryInputDialog.getText(self,"Save Fit Results","Enter file name:")
        if not ok:
            return
        save_fit(self,filename)
        

    def _on_plot_double_click(self, event):
        if event.dblclick and event.inaxes == self.ax:
            text, ok = HistoryInputDialog.getText(self,"Add Text","Enter text:")

            if not ok or not text:
                return
            
            annotation = self.ax.text(event.xdata, event.ydata, text)
            self.toggles['annotations'].append([event.xdata, event.ydata, text])
            self.annotation_artists.append(annotation)
            self.canvas.draw_idle()
            

    def undo_annotation(self):
        if not self.annotation_artists:
            return

        annotation = self.annotation_artists.pop()
        annotation.remove()

        if self.toggles['annotations']:
            self.toggles['annotations'].pop()

        self.canvas.draw_idle()
            
    def clear_annotations(self):
        for annotation in self.annotation_artists:
            annotation.remove()

        self.annotation_artists.clear()
        self.toggles['annotations'].clear()
        self.canvas.draw_idle()
            
            
    def save_graph(self,skip_name=False):
        if not skip_name:
            filename, ok = HistoryInputDialog.getText(self, 'Export graph', 'Enter file name.',text=self.save_params['save_name'])
            if not ok:
                return
            self.save_params['save_name'] = filename
        save_path = Path.joinpath(self.main.save_folder,Path(self.save_params['save_name']+self.save_params['extension']))
        prevent_overwrite_file(save_path)
        export_legend = None
        if self.toggles.get("legend", False) and self.lines:
            export_legend = self.ax.legend()

        try:
            save_figure_export(
                self.fig,
                save_path,
                self.save_params["transp"],
                **self.EXPORT_STYLE
            )
        finally:
            if export_legend is not None:
                export_legend.remove()

    def _refresh(self, timings={}):
        start = perf_counter()
        existing_legend = self.ax.get_legend()
        if existing_legend is not None:
            existing_legend.remove()

        if self.toggles.get("legend", True) and self.lines:
            self.ax.legend()

        self._refresh_legend()
        timings["legend"] = perf_counter() - start
        
        start = perf_counter()
        self.ax.relim()
        timings["relim"] = perf_counter() - start

        start = perf_counter()
        if not self.xlim:
            self.ax.autoscale(enable=True, axis="x")
        if not self.ylim:
            self.ax.autoscale(enable=True, axis="y")
        timings["autoscale"] = perf_counter() - start

        start = perf_counter()
        self.ax.autoscale_view()
        timings["autoscale_view"] = perf_counter() - start

        start = perf_counter()
        self.canvas.draw_idle()
        timings["draw"] = perf_counter() - start

  
    def add(self, filepath, dataset, plot_now=True,timings = {}):

        start = perf_counter()
        
        if not self.available_colors:
            self.available_colors = list(self.colors)

        if self.btn_yaxis_select.currentIndex() == -1:
            self.btn_yaxis_select.blockSignals(True)
            self.btn_xaxis_select.blockSignals(True)
            self.btn_yaxis_select.addItems(dataset.data.dtype.names)
            self.btn_xaxis_select.addItems(dataset.data.dtype.names)
            self.btn_yaxis_select.setCurrentText(self.yaxis)
            self.btn_xaxis_select.setCurrentText(self.xaxis)
            self.btn_yaxis_select.blockSignals(False)
            self.btn_xaxis_select.blockSignals(False)

        color = self._get_color(filepath)
        self.datasets[filepath] = dataset
        label = fetch_label(dataset, toggles=self.labels)

        # Calculate and store normalization.
        norm_factor = 1.0

        if self.toggles['normalize']:
            if self.xlim:
                y_cut = dataset.data[self.yaxis][
                    (dataset.data[self.xaxis] >= self.xlim[0])
                    & (dataset.data[self.xaxis] <= self.xlim[1])
                ]
                candidate = y_cut.max() if y_cut.size else 0
            else:
                candidate = dataset.data[self.yaxis].max()

            if candidate != 0:
                norm_factor = float(candidate)

        dataset.data_transform['normalization_factor'] = norm_factor
        dataset.data_transform['normalization_enabled'] = (
            bool(self.toggles['normalize']) and norm_factor != 1.0
        )

        x_off = np.float64(self.toggles['xoffsets'].get(filepath, 0))
        y_off = (
            (float(dataset.number) - 1)
            * np.float64(self.toggles['yoffset'])
        )
        timings["plot_setup"] = perf_counter() - start

        start = perf_counter()
        if dataset.fitted:
            y_fit = dataset.data_fit['yfit']

            if getattr(y_fit, 'ndim', 1) > 1:
                fit_ydata = y_fit
            else:
                fit_ydata = y_fit

            lines_fit = self.ax.plot(
                dataset.data_fit['xfit'] + x_off,
                fit_ydata / norm_factor + y_off,
                color=color,
                label=label,
                zorder=10,
            )
            self.lines_fit[filepath] = lines_fit

            line, = self.ax.plot(
                dataset.data[self.xaxis] + x_off,
                dataset.data[self.yaxis] / norm_factor + y_off,
                color='k',
            )
        else:
            try:
                line, = self.ax.plot(
                    dataset.data[self.xaxis] + x_off,
                    dataset.data[self.yaxis] / norm_factor + y_off,
                    color=color,
                    label=label,
                )
            except Exception as e:
                print(f'Error plotting.\n{e}')
                last_axis = dataset.data.dtype.names[-1]
                print(f'Trying with {last_axis} as y axis')
                line, = self.ax.plot(
                    dataset.data[self.xaxis] + x_off,
                    dataset.data[last_axis] / norm_factor + y_off,
                    color=color,
                    label=label,
                )

        self.lines[filepath] = line
        timings["matplotlib_plot"] = perf_counter() - start

        start = perf_counter()
        if plot_now:
            self.refresh_labels()
            timings["labels"] = perf_counter() - start
            start = perf_counter()
            self._refresh(timings)
            timings["refresh"] = perf_counter() - start

        # print(filepath, timings)

    def remove(self, filepath,refresh=True):
        if filepath not in self.lines:
            return

        self.lines[filepath].remove()
        self.remove_fit(filepath)
        color = self.used_colors.pop(filepath,None)
        self.available_colors.insert(0, color)

        del self.lines[filepath]
        del self.datasets[filepath]
        
        if refresh:
            self._refresh()
            
    def remove_all(self,fits=0,refresh=True,all_lines=False):
        leg = self.ax.get_legend()
        if leg is not None:
            leg.remove()
        if not fits or all_lines:
            for filepath in self.lines.copy():
                self.main.plot_area.remove(filepath,self.datasets[filepath],refresh=False)
        elif fits or all_lines:
            for filepath in self.lines_fit.copy():
                self.remove_fit(filepath)
        if refresh:
            self._refresh()

    def remove_fit(self, filepath): # does not remove color since it is removed when refresh_curves is called after fit
        if filepath not in self.lines_fit:
            return
        for line_fit in self.lines_fit[filepath]:
            line_fit.remove()
        try:
            del self.lines_fit[filepath]
            del self.fit_params['fit_results'][filepath]
        except KeyError:
            pass

    def _get_color(self, key):
        if key not in self.used_colors:
            self.used_colors[key] = self.available_colors.pop(0)
        return self.used_colors[key]
    
    def _set_curve_visible(self, filepath, visible):
        line = self.lines.get(filepath)
        if line is not None:
            line.set_visible(visible)

        for fit_line in self.lines_fit.get(filepath, []):
            fit_line.set_visible(visible)

        self.canvas.draw_idle()

    def _refresh_legend(self):
        if not hasattr(self, "legend_layout"):
            return

        while self.legend_layout.count() > 1:
            item = self.legend_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()


        for filepath, line in self.lines.items():
            fit_lines = self.lines_fit.get(filepath, [])
            artist = fit_lines[0] if fit_lines else line
            label = Path(filepath).stem[5:]
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(5)

            swatch = QLabel()
            color = mpl_colors.to_hex(artist.get_color())
            swatch.setFixedSize(9, 9)
            swatch.setStyleSheet(f"background-color: {color};")
            row_layout.addWidget(swatch)

            checkbox = QCheckBox(label)
            checkbox.setStyleSheet("""
                                    QCheckBox { 
                                    font-size: 13px;
                                    }
                                   
                                    QCheckBox::indicator {
                                    width: 0px;
                                    height: 0px;
                                    border: 0px solid #222222;
                                    border-radius: 0px;
                                    }
                                    
                                    QCheckBox::indicator:checked {
                                        image: none;
                                    }
                                    QCheckBox:checked {
                                    color: gray;
                                    }
                                    """)
            checkbox.setChecked(not line.get_visible())
            checkbox.setToolTip(str(filepath))
            
            checkbox.toggled.connect(
                lambda visible, key=filepath: self._set_curve_visible(
                    key, not visible
                )
            )
            row_layout.addWidget(checkbox, 1)

            self.legend_layout.insertWidget(
                self.legend_layout.count() - 1, row
            )

    def legend_toggle(self):
        self.toggles["legend"] = not self.toggles.get("legend", True)
        self._refresh()
        
    def refresh_labels(self):
        for key, line in self.lines.items():
            lines_fit = self.lines_fit.get(key)
            if lines_fit:
                line = lines_fit[0]

            dataset = self.datasets.get(key)
            if dataset is not None:
                line.set_label(fetch_label(dataset, toggles=self.labels))
        self._refresh()
        
    def refresh_curves(self):
        for filepath in self.datasets.copy():
            self.refresh_curve(filepath, plot_now=False)

        self._refresh()

    def refresh_curve(self, filepath, plot_now=True):
        data = self.datasets[filepath]
        self.remove(filepath, refresh=False)
        self.add(filepath, data, plot_now=plot_now)
        
    def _refresh_full(self):
        self.refresh_curves()
        self._refresh()
        
    



class SpectrumPlot(BasePlot):
    def __init__(self, main_window, buttons = ['save','normalize', 'ev_swap', 'set_title', 'set_xlim', 'set_ylim', 'axvline', 'axhline', 'set y axis', 'set y_offset','fit', 'legend'], yaxis = 'count_cor', labels = {'number': 0,'name': 1,'power': 0,'pos': 0,'posf': 0,'filter': 0,}, xlim = None):
        self.buttons = buttons
        self.xaxis = 'nm'
        self.yaxis = yaxis
        super().__init__(main_window,xlim)


        self.x_lab = "Wavelength (nm)"
        self.y_lab = "Counts/s"

        self.fit_params = {'model':'Cauchy', 'P_init':False,'Single':False,'p0s':[[420.0,450.0,1.0,430.0,1.0]],'fit_results':{},'Print':True}
        self.labels = labels
        self.groups = {str(i): [] for i in range(5)}
        self.toggles = {'normalize':0,'annotations':[],'yoffset':0,'legend':1,'xoffsets':{}}
        

    def nm_to_ev(self,wl):
        """Converts wavelength in nm to eV and inverse.

        Args:
            wl (_type_): Wavelength in nm (eV).

        Returns:
            _type_: Wavelength in eV (nm).
        """
        
        ev = 1239.8 / (wl+float_info.epsilon)    
        return ev
        
    def ev_nm_swap(self):
        print('Swaping axis')
        
        evnm_swap(self.lines)
        evnm_swap(self.lines_fit)
        
        if self.xaxis=='ev':
                self.xaxis='nm'
        elif self.xaxis=='nm':
                self.xaxis='ev'
                
        self.swap_axis()
            
        self._refresh()
    
    def gen_axis(self):   
        self.ax.set_ylabel('Counts/s')  
        if self.xaxis=='nm':
                self.ax_ev = self.ax.secondary_xaxis('top', functions=(self.nm_to_ev, self.nm_to_ev))

        if self.xaxis=='ev':
                self.ax_ev = self.ax.secondary_xaxis('top', functions=(self.nm_to_ev, self.nm_to_ev))
        self.swap_axis()
    
    def swap_axis(self):     
        if self.xaxis=='nm':
                self.ax_ev.set_xlabel("Energy (eV)")
                self.ax.set_xlabel("Wavelength (nm)")
                self.ax_ev.invert_xaxis()
                self.ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(5))
                self.ax.xaxis.set_major_locator(plt.MaxNLocator(7))
                # self.ax.xaxis.set_major_locator(ticker.IndexLocator(base=20,offset=0))
                # self.ax.xaxis.set_major_locator(ticker.LinearLocator())
                self.ax_ev.xaxis.set_major_locator(plt.MaxNLocator(7))
                self.ax_ev.xaxis.set_minor_locator(ticker.AutoMinorLocator(5))

        if self.xaxis=='ev':
                self.ax.set_xlabel("Energy (eV)")
                self.ax_ev.set_xlabel("Wavelength (nm)")
                self.ax_ev.invert_xaxis()
                self.ax_ev.xaxis.set_minor_locator(ticker.AutoMinorLocator(5))
                self.ax_ev.xaxis.set_major_locator(plt.MaxNLocator(7))
                self.ax.xaxis.set_major_locator(plt.MaxNLocator(7))
                self.ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(5))
                
                
        
    def update_groups(self):
        for group_id, filepaths in reversed(self.groups.items()):
            if group_id in self.lines:
                self.remove(group_id,refresh=False)

            for filepath in reversed(filepaths):
                if filepath in self.lines:
                    self.main.plot_area.remove(filepath,self.datasets[filepath],refresh=False,keep=True)
        for group_id, filepaths in self.groups.items():
            if not filepaths:
                continue

            datasets = []

            for filepath in reversed(filepaths):
                if filepath in self.main.datasets:
                    datasets.append(self.main.datasets[filepath])
                    # self.main.datasets[filepath].number = str(int(group_id)+1)

            if not datasets:
                continue

            merged = merge_spectra(datasets)
            if merged is None:
                continue
            
            self.datasets[group_id] = Data_Set_Import(attrs=datasets[-1].attrs,dataset=merged,name=datasets[-1].name)
            # self.datasets[group_id].number = group_id
            self.main.plot_area.manager.add(self.datasets[group_id])
            # self.original_d[group_id] = self.datasets[group_id].data.copy()
            color=self._get_color(group_id)

            label = fetch_label(datasets[0],toggles=self.labels)
            line, = self.ax.plot(
                merged[self.xaxis],
                merged[self.yaxis],
                color=color,
                label=label,
            )

            self.lines[group_id] = line
        self._refresh()
    
    
        
        
        
    
        
        
    

class TRPLPlot(BasePlot):
    def __init__(self, main_window):
        self.buttons = ['save','normalize', 'set_title', 'set_xlim', 'set_ylim', 'axvline', 'axhline', 'set y axis','fit', 'legend']
        self.x_lab = "Time (ns)"
        self.y_lab = "Counts/s"
        self.xaxis = 'ns'
        self.yaxis = 'count'
        super().__init__(main_window)


        self.fit_params = {'model':'Exponential', 'P_init':False,'Single':False, 'p0s':[[0.0,10.0,1.0,1.0]],'fit_results':{},'Print':True}
        self.labels = {'number': 0,'name': 1,'power': 0,'pos': 0,'posf': 0,'filter': 0,}
        self.toggles = {'normalize':0,'annotations':[],'yoffset':0,'legend':1,'xoffsets':{}}
        
    def gen_axis(self):
        self.ax.set_yscale('log')
        self.ax.set_ylabel(self.y_lab)
        self.ax.set_xlabel(self.x_lab)
        
   
class FocusPlot(BasePlot):
    def __init__(self, main_window):
        self.buttons = ['save','normalize', 'set_title', 'set_xlim', 'set_ylim', 'axvline', 'axhline', 'set y axis','fit', 'legend']
        self.x_lab = "f (μm)"
        self.y_lab = "Counts/s"
        self.xaxis = 'f'
        self.yaxis = 'count'
        super().__init__(main_window)


        self.fit_params = {'model':'Cauchy', 'P_init':False,'Single':False, 'p0s':[[0.0,10.0,1.0,1.0,1.0]],'fit_results':{},'Print':True}
        self.labels = {'number': 0,'name': 1,'power': 0,'pos': 0,'posf': 0,'filter': 0,}
        self.toggles = {'normalize':0,'annotations':[],'yoffset':0,'legend':1,'xoffsets':{}}
        
    def gen_axis(self):
        self.ax.set_ylabel(self.y_lab)
        self.ax.set_xlabel(self.x_lab)
   
     

class LinePlot(BasePlot):
    def __init__(self, main_window,names = None, buttons = ['save','normalize', 'set_title', 'set_xlim', 'set_ylim', 'axvline', 'axhline', 'set y axis', 'set x axis','fit', 'legend'], labels = {'number': 0,'name': 0,'power': 0,'pos': 0,'posf': 0,'filter': 0,},yaxis=None,xlim=None, xlab = 'x', ylab = 'y', resize_override = True):
        self.buttons = buttons
        self.x_lab = xlab
        self.y_lab = ylab
        if names:
            self.xaxis = names[0]
            self.yaxis = names[-1]
            self.names = names
            print('Found axis are: ',names)
            print('Plotting with ',names[0], ' as x axis and ', names[-1], 'as y axis.')
        else:
            self.yaxis= yaxis
        
        self.xlim = xlim
        
        super().__init__(main_window,resize_override = resize_override)

        self.fit_params = {'model':'Exponential', 'P_init':False,'Single':False, 'p0s':[[0.0,10.0,1.0,1.0]],'fit_results':{},'Print':True}
        self.labels = labels
        self.toggles = {'normalize':0,'annotations':[],'yoffset':0,'legend':1,'xoffsets':{}}
        
    def gen_axis(self):
        self.ax.set_ylabel(self.y_lab)
        self.ax.set_xlabel(self.x_lab)
        
        if self.xlim:
            self.ax.set_xlim(self.xlim)
            
        self._refresh()
        

    