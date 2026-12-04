import time
import sys
def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()
import Python.app.Measurements.Fake_instruments as FAKE
from Python.app.Measurements.detection import Det_Andor, Handler_MH150
# from Python.app.Measurements.detection import start_apds, start_apds_trpl, start_spectro
from Python.app.Measurements.Fake_instruments import *
temp_msg('starting pyHegel')
from pyHegel.pyHegel import commands as cmds # pyright: ignore[reportMissingImports]




class DeviceManager:
    def __init__(self, meas_mode: str = "fake", status_callback=None):
        self.meas_mode = meas_mode
        self.status_callback = status_callback
        self.devices: Dict[str, Any] = {}
        self.implemented_devices = [
            "MH150",
            "DAQ",
            "spectrometer",
            "Andor Spectro",
            "nanopositionner",
            "TaikoPDLM1",
            "ESP300",
        ]

    def set_status(self, message: str):
        if self.status_callback is not None:
            self.status_callback(message)

    def connect_device(self, name: str):
        existing = self.devices.get(name)
        if existing is not None:
            return existing

        try:
            self.set_status(f"Connecting {name}...")
            device = self._create_device(name)
            if device is not None:
                self.devices[name] = device
                self.set_status(f"{name} connected.")
                print(f"{name} connected.")

            return device

        except Exception as exc:
            self.set_status(f"Could not connect {name}: {exc}")
            print(f"{name} connection error: {exc}")
            return None

    def _create_device(self, name: str):
        if name == "spectrometer":
            from Python.app.Measurements.Fake_instruments import Fake_spectrometer
            return Fake_spectrometer()

        if name == "MH150":
            from Python.app.Measurements.detection import Handler_MH150
            
            from Python.app.Measurements.Fake_instruments import Fake_MH150
            return Handler_MH150(Fake_MH150())
            if self.meas_mode == "fake":
                from Python.app.Measurements.Fake_instruments import Fake_MH150
                return Handler_MH150(Fake_MH150())

            from snAPI.Main import snAPI, MeasMode
            sn = snAPI()
            connected = sn.getDevice()
            if not connected:
                raise RuntimeError("Could not connect to MH150 device")
            sn.initDevice(MeasMode.T2)
            sn.loadIniConfig(
                r"C:\Codes\Picoquant\snAPI_configs\channels_config.ini"
            )
            
            return Handler_MH150(sn.device)

        if name == "TaikoPDLM1":
            if self.meas_mode == "fake":
                from Python.app.Measurements.Fake_instruments import Fake_laser
                return Fake_laser()

            from pyHegel.pyHegel import instruments
            return instruments.picoQuant.PicoQuant_Taiko_PDL_M1()

        if name == "nanopositionner":
            if self.meas_mode == "fake":
                from Python.app.Measurements.Fake_instruments import Fake_NanoPositionner
                return Fake_NanoPositionner()

            try:
                from amc_api_python import AMC
            except ImportError as exc:
                raise RuntimeError("AMC API is not installed") from exc

            device = AMC.Device("amc100num-a01-0248.local")
            device.connect()
            return device

        if name == "ESP300":
            from Python.app.Measurements.Fake_instruments import Fake_ESP300
            return Fake_ESP300()
        
        if name == "DAQ":
            if self.meas_mode == "fake" or self.meas_mode == "exp":
                return None  # No fake DAQ implemented

        if name == "Andor Spectro":
            if self.meas_mode == "fake" or self.meas_mode == "exp":
                from Python.app.Measurements.Fake_instruments import Fake_spectrometer
                return Fake_spectrometer()

        raise KeyError(f"Unknown device: {name}")

    def get(self, name: str):
        return self.devices.get(name)

    def is_connected(self, name: str):
        return self.devices.get(name) is not None

    def disconnect_device(self, name):

        if name not in self.implemented_devices:
            print(f"Unknown device: {name}")
            return

        device = self.devices.get(name)
        if device is None:
            print(f"{name} is not connected.")
            return

        try:
            for method_name in ("disconnect", "close", "unload", "stop"):
                method = getattr(device, method_name, None)
                if callable(method):
                    method()
                    print(f"{name} disconnected using {method_name}.")
                    break
            else:
                print(f"No disconnect method for {name}")
        except Exception as exc:
            print(f"Could not disconnect {name}: {exc}")
        finally:
            self.devices[name] = None

    def connect_all_devices(self):
        for name in self.implemented_devices:
            self.connect_device(name)
    def disconnect_all_devices(self):
        print("Disconnecting all devices...")
        for name in self.implemented_devices:
            print(f"Disconnecting {name}...")
            self.disconnect_device(name)






def close_device_all(sn=None, amc=None,showcmd=True, daq=None, t_ch1=None, t_ch2=None, spectro=None, camera=None,laser=None):
    try:
        if amc:
            amc.close()
            if showcmd:
                print("AMC closed.")
        if sn:
            sn.closeDevice(allDevices=True)
            sn.exitAPI()
            time.sleep(3)
            if showcmd:
                print("MH150 closed.")
        if daq:
            if t_ch1:
                t_ch1.stop()
            if t_ch2:
                t_ch2.stop()
            if showcmd:
                print("DAQ closed.") 
        if camera:
            unload(camera)
        if spectro:
            unload(spectro)
        if laser:
            unload(laser)
    except:
        print("Nothing to close.")
        return None





class Scanner():
    def __init__(self, axes, detection, device = None):
        self.axes = axes
        self.name_detection = detection[0]
        self.dev_detection = detection[1]
        self.NanoPos = device
        
    def move_fns(self):
        fns = {}
        for axe in self.axes:
            if axe =='AttoX':
                if self.NanoPos is None:
                    self.NanoPos = Fake_NanoPositionner()
                fns[axe] = lambda v: piezoMove(0,v)
            if axe =='AttoY':
                if self.NanoPos is None:
                    self.NanoPos = Fake_NanoPositionner()
                fns[axe] = lambda v: piezoMove(2,v)
            if axe =='AttoZ':
                if self.NanoPos is None:
                    self.NanoPos = Fake_NanoPositionner()
                fns[axe] = lambda v: piezoMove(1,v)
            
            def piezoMove(axe,coord):
                self.NanoPos.move.setControlTargetPosition(axe,str(coord))
                self.wait_until_stable(axe)
                return self.NanoPos.move.getPosition(axe)
            
        return fns

    def wait_until_stable(self, axis):
        timeout = 10
        start = time.time()
        while True:
            if self.NanoPos.status.getStatusMoving(axis) == 0:
                break
            if not self.NanoPos.control.setControlOutput(axis, True):
                self.NanoPos.control.getControlOutput(axis)
            if not self.NanoPos.control.getControlMove(axis):
                self.NanoPos.control.setControlMove(axis, True)
            if time.time() - start > timeout:
                print(f"Timeout waiting for stage axis {axis}")
                break
            time.sleep(0.01)
    
    def meas_fns(self):
        if self.name_detection == 'MH150':
            return self.dev_detection.countRates
        elif self.name_detection == 'DAQ':
            print('DAQ WIP')
            raise NotImplementedError(f'Detection for {self.name_detection} is not implemented')
        elif self.name_detection == 'Spec':
            device_handler = self.dev_detection
            return device_handler.getSpectrum
        else:
            raise Exception(f'Could not find detection for {self.name_detection}')
   
   
