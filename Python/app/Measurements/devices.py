import time
import sys
from typing import Dict, Any
def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()
import pyvisa
import Python.app.Measurements.Fake_instruments as FAKE
from Python.app.Measurements.detection import Handler_Andor, Handler_MH150
from Python.app.Measurements.filters import Handler_ESP300, Handler_FilterWheel
# from Python.app.Measurements.detection import start_apds, start_apds_trpl, start_spectro
from Python.app.Measurements.Fake_instruments import *
temp_msg('starting pyHegel')
from pyHegel.pyHegel import commands as cmds # pyright: ignore[reportMissingImports]

  
import os
from ctypes import c_uint32, c_int16, c_bool, c_double, byref, create_string_buffer

_DLL_DIR = r"C:\Program Files\IVI Foundation\VISA\Win64\Bin"
if os.path.exists(_DLL_DIR):
    os.add_dll_directory(_DLL_DIR)

from ThorlabsPM100.TLPM import TLPM as _TLPMDriver, TLPM_ATTR_SET_VAL

class DeviceManager:
    def __init__(self, meas_mode: str = "fake", status_callback=None):
        self.meas_mode = meas_mode
        self.status_callback = status_callback
        self.devices: Dict[str, Any] = {}
        self.implemented_devices = [
            "FilterWheel",
            "MH150",
            "DAQ",
            "nanopositionner",
            "TaikoPDLM1",
            "ESP300",
            "PM100A",
            "Andor Spectro",
        ]

        if meas_mode == "fake":
            serial.Serial = FakeSerial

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

        if name == "MH150":
            from Python.app.Measurements.detection import Handler_MH150
            
            # from Python.app.Measurements.Fake_instruments import Fake_MH150
            # return Handler_MH150(Fake_MH150())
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
        
        if name == "PM100A":
            if self.meas_mode == "fake":
                from Python.app.Measurements.Fake_instruments import Fake_laser
                return Fake_powermeter()

            
            pm = PM100TLPM("USB0::0x1313::0x8079::P1005280::INSTR")
            pm.configure(wl=407, p_auto=True, p_range=None, att=None)
            return pm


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
            if self.meas_mode == "fake":
                from Python.app.Measurements.Fake_instruments import Fake_ESP300
                return Handler_ESP300(Fake_ESP300())
            
            rm = pyvisa.ResourceManager()
            device_visa = rm.open_resource("GPIB1::7::INSTR")
            # device_visa.timeout(5000)
            return Handler_ESP300(device_visa)
        
        if name == "FilterWheel":
            return Handler_FilterWheel("COM4", 38400,15)
        
        
        if name == "DAQ":
            if self.meas_mode == "fake" or self.meas_mode == "exp":
                return None  # No fake DAQ implemented

        if name == "Andor Spectro":
            if self.meas_mode == "fake":
                from Python.app.Measurements.Fake_instruments import Fake_spectrometer
                fake_spectro = Fake_spectrometer()
                spectro = fake_spectro.spectro
                camera = fake_spectro.camera
                return Handler_Andor((spectro,camera))
            
            from pyHegel.pyHegel import instruments
            spectro = instruments.andor.andor_kymera()
            camera = instruments.andor.andor_iDus(spectro_instr=spectro)
            
            return Handler_Andor((spectro,camera))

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
            return

        try:
            for method_name in ("close", "disconnect",  "unload", "stop"):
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
            self.disconnect_device(name)

    def make_header(self) -> str:
        """
        Return a text header describing all currently connected instruments.
        """
        lines = []

        for name in self.implemented_devices:
            device = self.devices.get(name)
            if device is None:
                continue

            try:
                if name == "MH150":
                    lines.extend(self._header_mh150(device))

                elif name == "Andor Spectro":
                    lines.extend(self._header_andor_spectrometer(device))

                elif name == "spectrometer":
                    lines.extend(self._header_spectrometer(device))

                elif name == "DAQ":
                    lines.extend(self._header_daq(device))

                elif name == "TaikoPDLM1":
                    lines.extend(self._header_taiko_laser(device))

                elif name == "PM100A":
                    lines.extend(self._header_power_meter(device))

                elif name == "nanopositionner":
                    lines.extend(self._header_nano_positioner(device))

                elif name == "FilterWheel":
                    lines.extend(self._header_filter_wheel(device))

                elif name == "ESP300":
                    lines.extend(self._header_esp300(device))

            except Exception as exc:
                lines.append(
                    f"#Instrument: {name}; Status: Error: {exc}"
                )

        return "\n".join(lines)

    @staticmethod
    def _header_value(value, default="-"):
        if value is None:
            return default
        if isinstance(value, float):
            return f"{value:.6g}"
        return str(value)

    def _header_mh150(self, device):
        counts = None
        count_rates = getattr(device, "countRates", None)
        if callable(count_rates):
            counts = count_rates()

        if counts is None:
            count_info = "Sync Rate (Cnt/s): -;"
        else:
            count_info = (
                f"Sync Rate (Cnt/s): {self._header_value(counts[0] if len(counts) > 0 else '-')}; "
                f"Ch.1 CntRate: {self._header_value(counts[1] if len(counts) > 1 else '-')}; "
                f"Ch.2 CntRate: {self._header_value(counts[2] if len(counts) > 2 else '-')}; "
                f"Ch.3 CntRate: {self._header_value(counts[3] if len(counts) > 3 else '-')}; "
                f"Ch.4 CntRate: {self._header_value(counts[4] if len(counts) > 4 else '-')};"
            )

        return [
            "#Instrument: MH150; "
            "Function: ReadCount (Ph); "
            f"{count_info}"
        ]

    def _header_andor_spectrometer(self, device):
        return [
            "#Instrument: Kymera; "
            "Function: SetWavelength (nm); "
        ]

    def _header_spectrometer(self, device):
        return [
            "#Instrument: IdusCam; "
            "Function: ReadSpectrum (cnt); "
        ]

    def _header_daq(self, device):
        return [
            "#Instrument: DAQ6363; "
            "Function: CountPulse (Cnt); "
        ]

    def _header_taiko_laser(self, device):
        try:
            power = cmds.get(device.cw_power_permille) / 10
        except Exception:
            power = "-"

        try:
            softlock = cmds.get(device.softlock_en)
            softlock_text = "On" if softlock else "Off"
        except Exception:
            softlock_text = "-"

        try:
            mode = cmds.get(device.laser_mode)
        except Exception:
            mode = "-"

        try:
            freq = cmds.get(device.pulse_burst_freq_Hz) / 1000
        except Exception:
            freq = "-"

        try:
            temperature = cmds.get(device.temp_laser_head_C)
        except Exception:
            temperature = "-"

        try:
            laser_head_wl = cmds.get(device.laser_head_wavelength_nm)
        except Exception:
            laser_head_wl = "-"

        try:
            cw_power_mw = int(cmds.get(device.cw_power_W) * 1000)
        except Exception:
            cw_power_mw = "-"

        return [
            "#Instrument: TaikoLaser; "
            f"Output Freq(kHz): {self._header_value(freq)}; "
            f"Output Power(%): {self._header_value(power)}; "
            f"Laser Mode: {mode}; "
            f"CW Power (mW): {self._header_value(cw_power_mw)}; "
            f"Temp (C): {self._header_value(temperature)}; "
            f"SoftLock: {softlock_text}; "
            f"Wavelength [nm]: {self._header_value(laser_head_wl)};"
        ]

    def _header_power_meter(self, device):
        try:
            wavelength = device.get_wavelength()
        except Exception:
            wavelength = "-"

        try:
            auto_range = device.get_current_autorange()
            auto_range_text = "On" if auto_range else "Off"
        except Exception:
            auto_range_text = "-"

        try:
            current_range = device.get_current_range()
        except Exception:
            current_range = "-"

        try:
            power = device.read_w()
        except Exception:
            power = "-"

        try:
            attenuation = device.user_attenuation()
        except Exception:
            attenuation = "-"

        return [
            "#Instrument: ThorPM100A; "
            "Function: Read Power (mW); "
            f"Range: {self._header_value(current_range)} (W); "
            f"Autorange: {auto_range_text}; "
            f"Wavelength: {self._header_value(wavelength)} (nm); "
            f"Act Power: {self._header_value(power)} (W); "
            f"Attenuation: {self._header_value(attenuation)} (dB); "
        ]

    def _header_nano_positioner(self, device):
        lines = []
        names = {0: "AttoX", 1: "AttoZ", 2: "AttoY"}

        for axis, name in names.items():
            try:
                position = device.move.getPosition(axis)
                position_um = float(position) / 1000
            except Exception:
                position_um = "-"

            try:
                target_range = device.control.getControlTargetRange(axis)
            except Exception:
                target_range = "-"

            try:
                amplitude = device.control.getControlAmplitude(axis) / 1000
            except Exception:
                amplitude = "-"

            try:
                frequency = device.control.getControlFrequency(axis) / 1000
            except Exception:
                frequency = "-"

            try:
                enabled = bool(device.control.getControlOutput(axis))
            except Exception:
                enabled = "-"

            try:
                control_move = bool(device.control.getControlMove(axis))
            except Exception:
                control_move = "-"

            try:
                reference = device.control.getReferencePosition(axis)
                reference_um = float(reference) / 1000
            except Exception:
                reference_um = "-"

            try:
                in_range = bool(device.status.getStatusTargetRange(axis))
            except Exception:
                in_range = "-"

            try:
                moving = bool(device.status.getStatusMoving(axis))
            except Exception:
                moving = "-"

            try:
                eot_forward = bool(device.status.getStatusEotForward(axis))
            except Exception:
                eot_forward = "-"

            try:
                eot_backward = bool(device.status.getStatusEotBackward(axis))
            except Exception:
                eot_backward = "-"

            def bool_text(value):
                if value is None or value == "-":
                    return "-"
                return "1" if value else "0"

            lines.append(
                f"#Instrument: {name}; "
                "Function: Position (um); "
                f"Axis: {axis}; "
                "Model: ECSx3030; "
                f"Output Enable: {bool_text(enabled)}; "
                f"Amplitude: {self._header_value(amplitude)}; "
                f"Freq.: {self._header_value(frequency)}; "
                f"Control Loop: {bool_text(control_move)}; "
                f"Moving: {bool_text(moving)}; "
                f"Ref Pos(um): {self._header_value(reference_um)}; "
                f"Act.Pos(um): {self._header_value(position_um)}; "
                f"FwdLim: {bool_text(eot_forward)}; "
                f"BwdLim: {bool_text(eot_backward)}; "
                f"In Range: {bool_text(in_range)}; "
                f"Range(nm): {self._header_value(target_range)};"
            )

        return lines

    def _header_filter_wheel(self, device):
        return [
            "#Instrument: FilterWheel; "
            "Function: FilterWheel (Id); "
            f"Step/units Mult.: {self._header_value(device.steps)}; "
            f"Offset: {self._header_value(device.offset)};"
        ]

    def _header_esp300(self, device):
        positions = []

        try:
            for axis in (2, 3):
                visa = getattr(device, "device_visa", None)
                if visa is not None:
                    visa.write(f"{axis}TP")
                    position = visa.read().strip()
                    positions.append(position)
        except Exception:
            positions = []

        if positions:
            position_text = "; ".join(
                f"Axis {axis}: {value}"
                for axis, value in zip((2, 3), positions)
            )
            return [
                "#Instrument: ESP300; "
                "Function: Position (mm); "
                f"{position_text};"
            ]

        return [
            "#Instrument: ESP300; "
            "Function: Position (mm); "
            "Status: Connected;"
        ]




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
    def __init__(self, axes, detection, device = None,MH150_channels = (3,4)):
        self.axes = axes
        self.name_detection = detection[0]
        self.dev_detection = detection[1]
        self.NanoPos = device
        self.MH150_channels = MH150_channels
        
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
        """Waits for the specified AMC axis to become stable."""
        timeout = 10
        start = time.monotonic()
        i=0
        while True:
            if self.NanoPos.status.getStatusMoving(axis) == 0 and \
                self.NanoPos.status.getStatusTargetRange(axis):
                break
            
            if i%100==0:
                self.NanoPos.control.setControlOutput(axis, True)
                self.NanoPos.control.setControlMove(axis, True)
            
            if time.monotonic() - start > timeout:
                print(f"Timeout waiting for stage axis {axis}")
                break
            time.sleep(0.01)
            i+=1
        
    
    def meas_fns(self):
        if self.name_detection == 'MH150':
            return lambda : self.dev_detection.countRates_channels(channels =self.MH150_channels)
        elif self.name_detection == 'DAQ':
            print('DAQ WIP')
            raise NotImplementedError(f'Detection for {self.name_detection} is not implemented')
        elif self.name_detection == 'Spec':
            device_handler = self.dev_detection
            return device_handler.getSpectrum
        else:
            raise Exception(f'Could not find detection for {self.name_detection}')
   

class PM100TLPM(object):
    def __init__(self, address=None, timeout_ms=5000):
        self.tlpm = _TLPMDriver()

        if address is None:
            device_count = c_uint32()
            self.tlpm.findRsrc(byref(device_count))
            if device_count.value == 0:
                raise RuntimeError("No Thorlabs TLPM power meters found.")
            rsrc_name = create_string_buffer(1024)
            self.tlpm.getRsrcName(c_uint32(0), rsrc_name)
            address = rsrc_name.value
        elif isinstance(address, str):
            address = address.encode("utf-8")

        # Open connection: (resourceName, IDQuery=True, resetDevice=False)
        self.tlpm.open(address, c_bool(True), c_bool(False))
        
        # Equivalent to CONF:POW (set power measurement unit to Watts: 0 = W, 1 = dBm)
        self.tlpm.setPowerUnit(c_int16(0))

    def read_w(self):
        power = c_double()
        self.tlpm.measPower(byref(power))
        return float(power.value)

    def get_wavelength(self):
        wl = c_double()
        self.tlpm.getWavelength(c_int16(TLPM_ATTR_SET_VAL), byref(wl))
        return float(wl.value)

    def set_wavelength(self, nm):
        self.tlpm.setWavelength(c_double(float(nm)))

    def user_attenuation(self, attr=TLPM_ATTR_SET_VAL):
        att = c_double()
        self.tlpm.getAttenuation(c_int16(attr), byref(att))
        return float(att.value)

    def get_current_autorange(self):
        mode = c_int16()
        self.tlpm.getPowerAutorange(byref(mode))
        return bool(mode.value)

    def get_current_range(self, attr=TLPM_ATTR_SET_VAL):
        curr_range = c_double()
        self.tlpm.getPowerRange(c_int16(attr), byref(curr_range))
        return float(curr_range.value)

    def configure(self, wl=None, p_auto=False, p_range=None, att=None):
        if wl is not None:
            self.set_wavelength(wl)

        # 1 = Auto-range ON, 0 = Auto-range OFF (Manual)
        self.tlpm.setPowerAutoRange(c_int16(1 if p_auto else 0))

        if not p_auto and p_range is not None:
            self.tlpm.setPowerRange(c_double(float(p_range)))

        if att is not None:
            # Sets attenuation in dB (equivalent to SENS:CORR)
            self.tlpm.setAttenuation(c_double(float(att)))

    def close(self):
        try:
            self.tlpm.close()
        except Exception:
            pass
