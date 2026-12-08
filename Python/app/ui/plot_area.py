import sys


def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()

temp_msg('importing PySide6')
from PySide6.QtWidgets import  QWidget, QVBoxLayout, QScrollArea, QLabel, QSizePolicy, QLayout, QTabWidget, QInputDialog, QPushButton, QMenu
from PySide6.QtCore import Qt

temp_msg('importing Plotting.line')
from Python.app.Plotting.line import SpectrumPlot, TRPLPlot, LinePlot, FocusPlot
temp_msg('importing Plotting.map')
from Python.app.Plotting.map import MapPlot
temp_msg('importing Processing.misc')
from Python.app.Processing.misc import curve_number
from Python.app.ui.tools import HistoryInputDialog


class PlotArea(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        
        
        self.spectrum   = None
        self.trpl       = None
        self.maps       = None
        self.lineplot   = None
        self.focus      = None
        
        self.manager = curve_number()
        
        self.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Preferred
        )
        self._build()

    def _build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        # Scroll area
        self.scroll = ScrollArea()
        self.scroll.setWidgetResizable(True)
        # self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # Widget inside the scroll area
        self.container = QWidget()

        # Layout containing the plots
        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(10)
        self.layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.container)
        self.container.setMinimumWidth(400)
        outer_layout.addWidget(self.scroll)

    def _get_or_create(self, plot_type,names = None):
        if plot_type == 'spectrum':
            if self.spectrum is None:
                self.spectrum = SpectrumPlot(self.main)
                self.spectrum.setObjectName("Spectrum")
                self.layout.addWidget(self.spectrum)
            
        elif plot_type == 'trpl':
            if self.trpl is None:
                self.trpl = TRPLPlot(self.main)
                self.trpl.setObjectName("TRPL")
                self.layout.addWidget(self.trpl)
            
        elif plot_type == 'maps':
            if self.maps is None:
                self.maps = MapPlot(self.main)
                self.maps.setObjectName("Map")
                self.layout.addWidget(self.maps)
            
        elif plot_type == 'focus':
            if self.focus is None:
                self.focus = FocusPlot(self.main)
                self.focus.setObjectName("Focus")
                self.layout.addWidget(self.focus)
            
            
        elif self.lineplot is None:
            if plot_type != 'Empty file':
                self.lineplot = LinePlot(self.main,names)
                self.lineplot.setObjectName("Line")
                self.layout.addWidget(self.lineplot)
        # self.layout.addStretch()
        
        
    def add(self, filepath, dataset,plot_now= True,timings = {}):
        self._get_or_create(dataset.measure_type,names = dataset.data.dtype.names)

        if dataset.measure_type == 'spectrum':
            self.spectrum.add(filepath, dataset, plot_now,timings = timings)
        elif dataset.measure_type == 'trpl':
            self.trpl.add(filepath, dataset, plot_now)
        elif dataset.measure_type == 'maps':
            self.maps.add(filepath, dataset, plot_now)
        elif dataset.measure_type == 'focus':
            self.focus.add(filepath, dataset, plot_now)
        elif dataset.measure_type != 'Empty file':
            self.lineplot.add(filepath, dataset, plot_now)

    def remove(self, filepath, dataset=None,refresh=True,keep=False):
        if dataset is None:
            dataset = self.main.datasets.pop(filepath)
        self.main.selected_files[self.main.plot_area_index].remove(filepath)
        if dataset.measure_type == 'spectrum' and self.spectrum:
            self.spectrum.remove(filepath,refresh=refresh)
            if not self.spectrum.lines and not keep:  # destroy if empty
                self.layout.removeWidget(self.spectrum)
                self.spectrum.deleteLater()
                self.spectrum = None

        elif dataset.measure_type == 'trpl' and self.trpl:
            self.trpl.remove(filepath,refresh=refresh)
            if not self.trpl.lines:
                self.layout.removeWidget(self.trpl)
                self.trpl.deleteLater()
                self.trpl = None

        elif dataset.measure_type == 'maps' and self.maps:
            self.maps.remove(filepath,refresh=refresh)
            if not self.maps.lines:
                self.layout.removeWidget(self.maps)
                self.maps.deleteLater()
                self.maps = None
                
        elif dataset.measure_type == 'focus' and self.focus:
            self.focus.remove(filepath,refresh=refresh)
            if not self.focus.lines:
                self.layout.removeWidget(self.focus)
                self.focus.deleteLater()
                self.focus = None
                
        elif self.lineplot:
            self.lineplot.remove(filepath,refresh=refresh)
            if not self.lineplot.lines:
                self.layout.removeWidget(self.lineplot)
                self.lineplot.deleteLater()
                self.lineplot = None
        self.manager.remove(dataset)
        self.main.sidebar_view.trigger_refresh.start(100)

                
    def remove_all(self):
        if self.spectrum:
            self.spectrum.remove_all(all_lines=True,refresh=False)
        if self.trpl:
            self.trpl.remove_all(all_lines=True,refresh=False)
        if self.maps:
            self.maps.remove_all(all_lines=True,refresh=False)
        if self.focus:
            self.focus.remove_all(all_lines=True,refresh=False)
        if self.lineplot:
            self.lineplot.remove_all(all_lines=True,refresh=False)
        self.clearLayout(self.layout)   

    def clearLayout(self, layout):
        if isinstance(layout, QLayout):
            while layout.count():
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
                else:
                    self.clearLayout(item.layout())


class ScrollArea(QScrollArea):
    def wheelEvent(self, event):
        bar = self.verticalScrollBar()

        delta = event.angleDelta().y()

        bar.setValue(bar.value() - delta)

        event.accept()
        
        
class PlotAreas(QTabWidget): 
    def __init__(self,main_window):
        super().__init__(main_window, tabsClosable=False, movable=False, tabBarAutoHide=False)
        self.main = main_window
        
        
        self._build()
        
    def _build(self):
        self.addTab(PlotArea(self.main), '1')
        self.addTab(QWidget(), '+')

        self.setStyleSheet("""
            QTabBar::tab {
                width: 60px;
            }
        """)

        self.tabBarClicked.connect(self._tab_clicked)
        self.tabBarDoubleClicked.connect(self._renameTabBar)

        self.tabBar().setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabBar().customContextMenuRequested.connect(
            self._show_tab_context_menu
        )

        self.currentChanged.connect(self._activeWidget)
        self.main.selected_files[str(self.currentIndex())] = []

    def _tab_clicked(self, index):
        if index == self.count() - 1:
            self.add()

    def _renameTabBar(self, tab):
        if tab == self.count() - 1:
            return

        text, ok = HistoryInputDialog.getText(
            self,
            'Tab name',
            'Rename Tab:',
        )
        if ok:
            self.setTabText(tab, text)
            
    def add(self):
        index = self.count() - 1
        self.insertTab(index, PlotArea(self.main), str(index + 1))

        self.main.selected_files[str(index)] = []
        self.setCurrentIndex(index)
        
        
    def remove_tab(self, index):
        if index == self.count() - 1:
            return

        if self.count() <= 2:
            return

        del self.main.selected_files[str(index)]

        for tab_index in range(index + 1, self.count() - 1):
            old_key = str(tab_index)
            new_key = str(tab_index - 1)

            if old_key in self.main.selected_files:
                self.main.selected_files[new_key] = (
                    self.main.selected_files.pop(old_key)
                )

        widget = self.widget(index)
        self.removeTab(index)

        if widget is not None:
            widget.deleteLater()
    
    def _show_tab_context_menu(self, position):
        tab = self.tabBar().tabAt(position)

        if tab < 0 or tab == self.count() - 1:
            return

        menu = QMenu(self)
        remove_action = menu.addAction("Remove Tab")
        rename_action = menu.addAction("Rename Tab")

        action = menu.exec(
            self.tabBar().mapToGlobal(position)
        )

        if action == remove_action:
            self.remove_tab(tab)
        elif action == rename_action:
            self._renameTabBar(tab)

    def _activeWidget(self,tab):
        self.main.plot_area = self.currentWidget()
        self.main.plot_area_index = str(self.currentIndex())
        self.main.sidebar_view._update_label()
        self.main.sidebar_view.refresh_tree()
        
        
        
        
        
        
        
        
        
        
        
        