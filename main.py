import time
import sys, os
import threading
#sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"pyHegel"))
def temp_msg(msg,newline=False,done = False):
    if done:
        sys.stdout.write("\r\033[K\033[F")
        
    sys.stdout.write(
        f"\r\033[K{msg}" + ("\n" if newline else "")
    )
    sys.stdout.flush()

t=time.time()
temp_msg(f'------------------ loading 3rd party libs:  ----------------------',newline=True)

temp_msg('importing IPython'); from IPython.terminal.embed import InteractiveShellEmbed
temp_msg('importing PySide6'); from PySide6.QtWidgets import QApplication
from PySide6.QtCore import qInstallMessageHandler, QObject, Signal
from PySide6.QtGui import QColor
def qt_handler(mode, context, message):
    print(f"[Qt] {message}")

qInstallMessageHandler(qt_handler)

from Python.app.ui.main_window import MainWindow


if __name__ == "__main__":
    print(f'Launching app. Startup time: {time.time()-t:.3f} s')

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    # app.setQuitOnLastWindowClosed(True)
    checkmark_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "data", "assets", "x-checkmark.svg",
    )
    if not os.path.isfile(checkmark_path):
        raise FileNotFoundError(f"Checkbox image not found: {checkmark_path}")

    checkmark_path = checkmark_path.replace("\\", "/")

    app.setStyleSheet(f"""
        QCheckBox::indicator {{
            width: 10px;
            height: 10px;
            border: 2px solid #222222;
            border-radius: 3px;
            background-color: #4B4B4B;
        }}

        QCheckBox::indicator:hover {{
            border-color: #555555;
        }}

        QCheckBox::indicator:checked {{
            background-color: #4B4B4B;
            border-color: #333333;
            image: url("{checkmark_path}");
        }}
        
        QPushButton, QComboBox {{
            color: #FFFFFF;
            background-color: #2b2b2b;
            border-radius: 6px;
            border: 1px solid #343434;
            padding: 3px 14px;
        }}
        QPushButton:hover, QComboBox:hover {{
            background-color: #464646;
            border-color: #343434;
        }}
        QPushButton:pressed, QComboBox:on {{
            background-color: #393939;
            border-color: #343434;
        }}
        QPushButton:checked {{
            background-color: #757575;
            border-color: #343434;
        }}
        QPushButton:disabled, QComboBox:disabled {{
            color: #888888;
            background-color: #2c2c2c;
            border-color: #343434;
        }}
        QLineEdit {{
            border: 1px solid #454545;
            border-radius: 3px;
        }}
        
    """)
    
    c = QColor("#FFFFFF")
    window = MainWindow()
    window.show()

    class CloseBridge(QObject):
        close_requested = Signal()

    close_bridge = CloseBridge()
    close_bridge.close_requested.connect(window.close)

    shell = InteractiveShellEmbed(
        banner1="",
        banner2="",
        display_banner=False,
    )
    shell.confirm_exit = False

    def run_shell():
        try:
            shell(
                local_ns={
                    "app": app,
                    "main": window,
                    "exit_app": close_bridge.close_requested.emit,
                }
            )
        except (SystemExit, EOFError, KeyboardInterrupt):
            pass
        finally:
            close_bridge.close_requested.emit()

    shell_thread = threading.Thread(target=run_shell,daemon=True,)
    shell_thread.start()
    
    shutdown_started = threading.Event()
    
    def stop_shell():
        if shutdown_started.is_set():
            return
        shutdown_started.set()
        prompt_app = getattr(shell, "pt_app", None)
        pt_application = getattr(prompt_app, "app", prompt_app)

        if pt_application is None:
            return

        try:
            future = getattr(pt_application, "future", None)
            if future is not None and not future.done():
                pt_application.exit(exception=EOFError())
        except Exception as error:
            pass

    close_bridge.close_requested.connect(window.close)
    close_bridge.close_requested.connect(stop_shell)
        
    exit_code = app.exec()

    close_bridge.close_requested.emit()
    shell_thread.join(timeout=2)

    sys.stdout.flush()
    sys.stderr.flush()
    sys.exit(exit_code)
