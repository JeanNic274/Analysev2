import time
import sys, os
import threading
#sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"pyHegel"))

import pyvisa
from ThorlabsPM100 import ThorlabsPM100

rm = pyvisa.ResourceManager()
inst = rm.open_resource(
    'USB0::0x1313::0x8079::P1005280::INSTR',
    read_termination='\n',
    write_termination='\n',
    timeout=1000,
)
power_meter = ThorlabsPM100(inst=inst)

print('Power (W):', power_meter.read)

t=time.time()
print()
print('Starting...')
PYDEVD_DISABLE_FILE_VALIDATION=1
def temp_msg(msg,newline=False,done = False):
    if done:
        sys.stdout.write("\r\033[K\033[F")
        
    sys.stdout.write(
        f"\r\033[K{msg}" + ("\n" if newline else "")
    )
    sys.stdout.flush()

temp_msg(f'------------------ loading 3rd party libs:  ----------------------',newline=True)

temp_msg('importing IPython'); from IPython.terminal.embed import InteractiveShellEmbed
temp_msg('importing PySide6'); from PySide6.QtWidgets import QApplication
from PySide6.QtCore import qInstallMessageHandler, QObject, Signal
def qt_handler(mode, context, message):
    print(f"[Qt] {message}")

qInstallMessageHandler(qt_handler)

from Python.app.ui.main_window import MainWindow


if __name__ == "__main__":
    print(f'Launching app. Startup time: {time.time()-t:.3f} s')

    app = QApplication(sys.argv)
    app.setStyle("Oxygen")
    # app.setQuitOnLastWindowClosed(True)
    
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
