from PySide6.QtWidgets import QApplication, QGridLayout, QPushButton, QStyle, QWidget

app = QApplication([])
win = QWidget()
grid = QGridLayout(win)
for i, sp in enumerate(QStyle.StandardPixmap):
    grid.addWidget(QPushButton(win.style().standardIcon(sp), sp.name), i // 4, i % 4)
win.show()
app.exec()
