
import time
import numpy as np
import sys
import threading
import re


class Fake_laser():
    def __init__(self):

        self.softlock_en = FakeParameter(f"softlock_en", initial=0)
        self.laser_mode = FakeParameter(f"laser_mode", initial="cw")
        self.cw_power_permille = FakeParameter(f"cw_power_permille", initial=0)
        self.pulse_burst_freq_Hz = FakeParameter(f"pulse_burst_freq_Hz", initial=0)
        self.temp_laser_head_C = FakeParameter(f"temp_laser_head_C", initial=15)
        self.cw_power_W = FakeParameter(f"cw_power_W", initial=0)
        self.laser_head_wavelength_nm = FakeParameter(f"laser_head_wavelength_nm", initial=407)
        
    
    def get_error(self):
        return (0,"")
        return (1,"Not connected")

    def set(self, *value, **kwarg):
        return self.set(*value, **kwarg)

    def get(self, *args, **kwarg):
        return self.get(*args, **kwarg)


class Fake_powermeter:
    def __init__(self):
        self._wavelength = 407.0
        self._attenuation = 0.0
        self._autorange = True
        self._range = 0.1
        self._power = 1.0e-6

    def read_w(self):
        return self._power

    def get_wavelength(self):
        return self._wavelength

    def set_wavelength(self, nm):
        self._wavelength = float(nm)

    def user_attenuation(self):
        return self._attenuation

    def get_current_autorange(self):
        return self._autorange

    def get_current_range(self):
        return self._range

    def configure(self, wl=None, p_auto=False, p_range=None, att=None):
        if wl is not None:
            self.set_wavelength(wl)
        self._autorange = bool(p_auto)
        if p_range is not None:
            self._range = float(p_range)
        if att is not None:
            self._attenuation = float(att)

    def set_attenuation(self, attenuation):
        self._attenuation = float(attenuation)

    def set_power_range(self, power_range):
        self._range = float(power_range)

    def close(self):
        pass

class Fake_spectrometer():
    def __init__(self):
        self.readval = FakeSpectrumMeasurement()
    

class FakeSpectrumMeasurement():
    def __init__(self):
        self.X = np.linspace(1,1024,1024)
        self.wl = np.linspace(420,550,1024)
        self.val = np.random.rand(1024)
        
    def get(self, *args, **kwarg):
        time.sleep(2)
        self.val = np.array(100*np.exp( - (self.X - 500+300*(np.random.rand()-0.5))**2 / (2 * 50**2) ) +0.1*self.X+10*np.random.rand(1024))
        return self.X, self.wl, self.val




    

class FakeHistogram:

    def __init__(self, parent):
        self.parent = parent
        self.ref_channel = 0
        self.num_bins = 65536
        self.bin_width = 1
        self.data = np.zeros((5, self.num_bins), dtype=np.uint32)
        self.bins = np.arange(self.num_bins, dtype=np.int64) * self.bin_width
        self._finished = True

    def setRefChannel(self, channel=0):
        self.ref_channel = int(channel)

    def setNumBins(self, numBins=65536):
        numBins = int(numBins)
        if numBins <= 0:
            raise ValueError("numBins must be greater than zero")
        self.num_bins = numBins

    def setBinWidth(self, binWidth=None):
        if binWidth is None:
            binWidth = 1
        binWidth = int(binWidth)
        if binWidth <= 0:
            raise ValueError("binWidth must be greater than zero")
        self.bin_width = binWidth

    def measure(self, acqTime=1000, waitFinished=True, savePTU=False):
        """Generate a histogram; acquisition time is in milliseconds."""
        del waitFinished, savePTU  # Accepted for snAPI call compatibility.

        seconds = max(float(acqTime), 0.0) / 1000.0
        self.bins = np.arange(self.num_bins, dtype=np.int64) * self.bin_width
        self.data = np.zeros((5, self.num_bins), dtype=np.uint32)

        # Simulated sync and four detector-channel rates.
        rates = np.array([1e6, 25000, 18000, 12000, 8000], dtype=float)
        centers = np.linspace(
            self.num_bins * 0.2,
            self.num_bins * 0.8,
            5,
        )
        sigma = max(self.num_bins / 100.0, 1.0)

        for channel, (rate, center) in enumerate(zip(rates, centers)):
            total_counts = rate * seconds
            background = total_counts / max(self.num_bins, 1) * 0.05
            peak = (
                total_counts
                * 0.5
                / (sigma * np.sqrt(2.0 * np.pi))
                * np.exp(
                    -0.5
                    * ((np.arange(self.num_bins) - center) / sigma) ** 2
                )
            )
            self.data[channel] = np.random.poisson(
                background + peak
            ).astype(np.uint32)

        self._finished = True
        return True

    def getData(self):
        # Match snAPI: return (channel-by-bin counts, bin positions).
        return self.data, self.bins

    def isFinished(self):
        return self._finished

    def stopMeasure(self):
        self._finished = True

    def clearMeasure(self):
        self.data.fill(0)

    def setSequenceMode(self, sequenceMode=None, wait4newData=True, param=0):
        # Accepted for compatibility; sequence acquisition is not simulated.
        pass


class Fake_MH150:
    def __init__(self):
        self.histogram = FakeHistogram(self)
        self.device = self
        self.deviceConfig = {
            "DeviceType": 0,
            "FileDevicePath": "",
            "ID": "1045483",
            "Index": 0,
            "Model": "MultiHarp 150 4P",
            "PartNo": "930043",
            "Version": "1.0",
            "BaseResolution": 5.0,
            "Resolution": 5.0,
            "BinSteps": 24,
            "NumChans": 4,
            "NumMods": 2,
            "SyncDiv": 1,
            "SyncTrigMode": "Edge",
            "SyncTrigLvl": -50,
            "SyncTrigEdge": 1,
            "SyncDiscrLvl": -50,
            "SyncZeroXLvL": 0,
            "SyncChannelOffset": 0,
            "SyncChannelEnable": 1,
            "SyncDeadTime": 800,
            "HystCode": 0,
            "StopCount": 4294967295,
            "Binning": 1,
            "Offset": 0,
            "lengthCode": 6,
            "NumBins": 65536,
            "MeasControl": 0,
            "StartEdge": 1,
            "StopEdge": 1,
            "TrigOutput": 0,
            "HoldoffTime": 0,
            "HoldTime": 0,
            "MarkerEdges": [
                0,
                0,
                0,
                0
            ],
            "MarkerEna": [
                0,
                0,
                0,
                0
            ],
            "ModsCfg": [
                {
                "Index": 0,
                "ModelCode": 1010,
                "VersionCode": 16843029
                },
                {
                "Index": 1,
                "ModelCode": 1000,
                "VersionCode": 17694997
                }
            ],
            "ChansCfg": [
                {
                "Index": 0,
                "TrigLvl": 100,
                "TrigEdge": 1,
                "DiscrLvl": 100,
                "ZeroXLvl": 0,
                "ChanOffs": 0,
                "ChanEna": 1,
                "DeadTime": 800
                },
                {
                "Index": 1,
                "TrigLvl": -120,
                "TrigEdge": 1,
                "DiscrLvl": -120,
                "ZeroXLvl": 1,
                "ChanOffs": 0,
                "ChanEna": 1,
                "DeadTime": 800
                }
            ],
            "MeasMode": 0,
            "RefSource": 0
            }
    def getDevice(self, *args, **kwargs):
        return True

    def initDevice(self, measMode=0, refSrc=0, *args, **kwargs):
        self.deviceConfig["MeasMode"] = int(
            getattr(measMode, "value", measMode)
        )
        self.deviceConfig["RefSource"] = int(
            getattr(refSrc, "value", refSrc)
        )
        return True

    def getDeviceConfig(self):
        return True

    def getCountRates(self):
        return (
            1e6,
            1000 * np.random.randint(1, 100),
            0,
            1000 * np.random.randint(1, 100),
            1000 * np.random.randint(1, 100),
        )


    
class Fake_ESP300:
    def __init__(self):
        self.timeout = 5000
        self.positions = {1: 0.0, 2: 0.0, 3: 0.0}
        self.targets = {1: 0.0, 2: 0.0, 3: 0.0}
        self.start_positions = {1: 0.0, 2: 0.0, 3: 0.0}
        self.move_started = {1: None, 2: None, 3: None}
        self.move_duration = 1.5
        self._moving = set()
        self.lock = threading.Lock()

    def write(self, command):
        command = str(command).strip()
        print(f"[FAKE ESP300] write: {command!r}")

        match = re.match(r"^\s*(\d+)\s*PA\s*(-?[0-9.]+)", command)
        if not match:
            # ESP300 commands may also arrive with a different spelling.
            match = re.match(r"^\s*(\d+)\s*PA\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))",
                             command)

        if match:
            axis = int(match.group(1))
            target = float(match.group(2))

            with self.lock:
                self.start_positions[axis] = self.positions.get(axis, 0.0)
                self.targets[axis] = target
                self.move_started[axis] = time.monotonic()
                self._moving.add(axis)

            print(
                f"[FAKE ESP300] Axis {axis} "
                f"moving from {self.start_positions[axis]:.3f} "
                f"to {target:.3f} mm"
            )
            return len(command)

        motor_match = re.match(r"^\s*(\d+)\s*MO", command)
        if motor_match:
            axis = int(motor_match.group(1))
            print(f"[FAKE ESP300] Axis {axis} motor command")
            return len(command)

        print(f"[FAKE ESP300] Unknown command: {command}")
        return len(command)

    def _update_position(self, axis):
        """Update one position. Call only while holding self.lock."""
        target = self.targets.get(axis, 0.0)
        started = self.move_started.get(axis)

        if started is None:
            return self.positions.get(axis, 0.0)

        elapsed = time.monotonic() - started
        progress = min(max(elapsed / self.move_duration, 0.0), 1.0)

        start = self.start_positions.get(axis, self.positions.get(axis, 0.0))
        position = start + (target - start) * progress
        self.positions[axis] = position

        if progress >= 1.0:
            self.positions[axis] = target
            self.move_started[axis] = None
            self._moving.discard(axis)

            print(
                f"[FAKE ESP300] Axis {axis} "
                f"reached {target:.3f} mm"
            )

        return self.positions[axis]

    def query(self, command):
        command = str(command).strip()

        if "*IDN?" in command:
            return "Fake Newport ESP300"

        match = re.match(r"^\s*(\d+)\s*TP", command)
        if match:
            axis = int(match.group(1))
            with self.lock:
                position = self._update_position(axis)
            return f"{position:.6f}"

        match = re.match(r"^\s*(\d+)\s*TS", command)
        if match:
            axis = int(match.group(1))
            with self.lock:
                self._update_position(axis)
                moving = axis in self._moving
            return "1" if moving else "0"

        return "0"

    def move_absolute(self, axis, position):
        axis = int(axis)
        position = float(position)

        with self.lock:
            self.start_positions[axis] = self.positions.get(axis, 0.0)
            self.targets[axis] = position
            self.move_started[axis] = time.monotonic()
            self._moving.add(axis)

        print(
            f"[FAKE ESP300] Axis {axis} "
            f"moving from {self.start_positions[axis]:.3f} "
            f"to {position:.3f} mm"
        )
        return position
    
class Fake_NanoPositionner:
    def __init__(self):
        self.move = move_nano()
        self.control = control_nano(self)
        self.status = status_nano(self.move, self.control)
        self.status.status_flags = {
            0: {
                "connected": True,
                "enabled": True,
                "moving": False,
                "in_target_range": True,
                "eot_forward": False,
                "eot_backward": False,
                "grounded": False,
            },
            2: {
                "connected": True,
                "enabled": True,
                "moving": False,
                "in_target_range": True,
                "eot_forward": False,
                "eot_backward": False,
                "grounded": False,
            },
            1: {
                "connected": True,
                "enabled": True,
                "moving": False,
                "in_target_range": True,
                "eot_forward": False,
                "eot_backward": False,
                "grounded": False,
            },
        }
    def close(self):
        print("[FAKE] Closing Fake_NanoPositionner")
        return True

    def wait_until_stable(self, axis):
        return 0
        timeout = 10
        start = time.monotonic()

        while True:
            if (
                self.status.getStatusMoving(axis) == 0
                and self.status.getStatusTargetRange(axis)
            ):
                return True

            self.control.setControlOutput(axis, True)
            self.control.setControlMove(axis, True)

            if time.monotonic() - start > timeout:
                print(f"Timeout waiting for fake axis {axis}")
                return False

            time.sleep(0.01)


class move_nano:
    def __init__(self):
        self.pos = [0, 0, 0]
        self.target = [0, 0, 0]
        self.lock = threading.Lock()

    def setControlTargetPosition(self, axis, pos):
        pos = int(pos)
        # print(f"[FAKE] setControlTargetPosition({axis}, {pos})")

        with self.lock:
            self.target[axis] = pos
            self.pos[axis] = pos

        return pos

    def setTargetPosition(self, axis, pos):
        print(f"[FAKE] setTargetPosition({axis}, {pos})")
        return self.setControlTargetPosition(axis, pos)

    def getPosition(self, axis):
        with self.lock:
            position = self.pos[axis]+np.random.randint(-10, 10)

        
        return position

    def getControlTargetPosition(self, axis):
        with self.lock:
            return self.target[axis]


class control_nano:    
    def __init__(self,parent=None):
        self.parent = parent
        self.output = [True, True, True]
        self.move = [False, False, False]

        self.amplitude = [20000.0, 20000.0, 20000.0]
        self.frequency = [900000, 400000, 700000]
        self.target_range = [100.0, 100.0, 100.0]
        self.read_voltage = [10000.0, 20000.0, 15000.0]
        self.reference = [0, 0, 0]
        self.reference_auto_update = [False, False, False]
        self.lock = threading.Lock()

        
    def getReferencePosition(self, axis):
        with self.lock:
            return int(self.reference[axis] * 1000)
        
    def setControlOutput(self, axis, enabled):
        print(f"[FAKE] setControlOutput({axis}, {enabled})")
        with self.lock:
            self.output[axis] = bool(enabled)
        return True

    def getControlOutput(self, axis):
        with self.lock:
            return bool(self.output[axis])

    def setControlMove(self, axis, enabled):
        print(f"[FAKE] setControlMove({axis}, {enabled})")  
        with self.lock:
            self.move[axis] = bool(enabled)
        return True

    def getControlMove(self, axis):
        with self.lock:
            return bool(self.move[axis])
    def setControlAmplitude(self, axis, value):
        print(f"[FAKE] setAmplitude({axis}, {value})")  
        with self.lock:
            self.amplitude[axis] = float(value)
        return self.amplitude[axis]

    def getControlAmplitude(self, axis):
        with self.lock:
            return self.amplitude[axis]

    def setControlFrequency(self, axis, value):
        print(f"[FAKE] setFrequency({axis}, {value})")
        with self.lock:
            self.frequency[axis] = float(value)
        return self.frequency[axis]

    def getControlFrequency(self, axis):
        with self.lock:
            return self.frequency[axis]

    def setTargetRange(self, axis, value):
        print(f"[FAKE] setTargetRange({axis}, {value})")    
        with self.lock:
            self.target_range[axis] = float(value)
        return self.target_range[axis]

    def getControlTargetRange(self, axis):
        with self.lock:
            return self.target_range[axis]

    def getCurrentOutputVoltage(self, axis):
        with self.lock:
            return self.read_voltage[axis]
        
    def setControlReferenceAutoUpdate(self, axis, enabled):
        print(f"[FAKE] setControlReferenceAutoUpdate({axis}, {enabled})")
        with self.lock:
            self.reference_auto_update[axis] = bool(enabled)
        return True
    
    def getPositionsAndVoltages(self):
        with self.lock:
            return [self.parent.move.getPosition(0), self.parent.move.getPosition(1), self.parent.move.getPosition(2), self.read_voltage[0], self.read_voltage[1], self.read_voltage[2]]
                  

class status_nano:
    def __init__(self, move, control):
        self.move = move
        self.control = control

        self.status_flags = {
            0: [True, True, False, True, False, False, False],
            2: [True, True, False, True, False, False, False],
            1: [True, True, False, True, False, False, False],
        }

    def _refresh_status(self, axis):
        output = self.control.getControlOutput(axis)

        with self.move.lock:
            position = self.move.pos[axis]
            target = self.move.target[axis]

        moving = position != target
        in_target_range = abs(position - target) <= 100

        forward_limit = position >= 3000000
        backward_limit = position <= -3000000

        self.status_flags[axis] = [
            True,
            bool(output),
            bool(moving),
            bool(in_target_range),
            bool(forward_limit),
            bool(backward_limit),
            False,
        ]

    def getStatusConnected(self, axis):
        self._refresh_status(axis)
        return self.status_flags[axis][0]

    def getStatusReference(self, axis):
        self._refresh_status(axis)
        return True

    def getStatusMoving(self, axis):
        self._refresh_status(axis)
        return int(self.status_flags[axis][2])

    def getStatusEotFwd(self, axis):
        self._refresh_status(axis)
        return self.status_flags[axis][4]

    def getStatusEotBkwd(self, axis):
        self._refresh_status(axis)
        return self.status_flags[axis][5]

    def getStatusEot(self, axis):
        self._refresh_status(axis)
        return (
            self.status_flags[axis][4]
            or self.status_flags[axis][5]
        )

    def getStatusTargetRange(self, axis):
        self._refresh_status(axis)
        return int(self.status_flags[axis][3])

    def getOlStatus(self, axis):
        self._refresh_status(axis)
        return False

    def getFullCombinedStatus(self, axis):
        self._refresh_status(axis)
        return {
            "connected": self.status_flags[axis][0],
            "enabled": self.status_flags[axis][1],
            "moving": self.status_flags[axis][2],
            "target_range": self.status_flags[axis][3],
            "eot_forward": self.status_flags[axis][4],
            "eot_backward": self.status_flags[axis][5],
            "grounded": self.status_flags[axis][6],
        }

    def getStatusFlagsAllAxis(self):
        for axis in (0, 1, 2):
            self._refresh_status(axis)

        # Real AMC order expected by UI_NanoPos:
        # X, Y, Z
        return (
            self.status_flags[0]
            + self.status_flags[2]
            + self.status_flags[1]
        )

    def getStatusFlagsAllAxesJson(self):
        return {
            "0": self.getFullCombinedStatus(0),
            "1": self.getFullCombinedStatus(1),
            "2": self.getFullCombinedStatus(2),
        }


import serial
import threading


class FakeSerial:
    def __init__(
        self,
        port=None,
        baudrate=38400,
        timeout=None,
        **kwargs,
    ):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.is_open = True
        self._lock = threading.Lock()
        self._last_response = b""
        self.position = 0
        self.apds_enabled = False
        self.white_light_enabled = False
        self.homed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False

    def open(self):
        self.is_open = True

    def close(self):
        self.is_open = False

    def write(self, data):
        if not self.is_open:
            raise serial.SerialException("Port is closed")

        with self._lock:
            command = (
                data.decode("ascii").strip()
                if isinstance(data, bytes)
                else str(data).strip()
            )

            print(f"[FAKE SERIAL] {self.port}: {command}")

            if command == "IL1":
                self.apds_enabled = True
                self._last_response = b"IL1\r"
            elif command == "IH1":
                self.apds_enabled = False
                self._last_response = b"IH1\r"
            elif command == "IL2":
                self.white_light_enabled = True
                self._last_response = b"IL2\r"
            elif command == "IH2":
                self.white_light_enabled = False
                self._last_response = b"IH2\r"
            elif command == "SK":
                self.homed = True
                self._last_response = b"SK\r"
            elif command.startswith("FP"):
                try:
                    self.position = int(command[2:])
                    self.homed = True
                except ValueError:
                    pass
                self._last_response = b"FP\r"
            elif command == "IS":
                # 0000 means the device reports its idle state.
                self._last_response = b"IS=0000\r"
            elif command == "SC":
                # 0009 is the completed/motion-done response expected by
                # _seek_home_precise or filter_switch loops.
                self._last_response = b"0009\r"
            else:
                self._last_response = command.encode("ascii") + b"\r"

        return len(data)

    def read_until(
        self,
        terminator=b"\n",
        size=None,
    ):
        with self._lock:
            response = self._last_response
            self._last_response = b""

        if size is not None:
            response = response[:size]

        return response

    def readline(self):
        return self.read_until(b"\r")

    def flush(self):
        pass


class FakeParameter:
    def __init__(self, name, initial=None, validator=None, on_set=None,silent=False):
        self.name = name
        self._value = initial
        self.validator = validator
        self.on_set = on_set
        self.silent = silent

    def set(self, *args, **kwargs):
        value = args[0] if args else kwargs.get("value")

        if self.validator is not None:
            value = self.validator(value)

        self._value = value

        if self.on_set is not None:
            self.on_set(value)
        if not self.silent:
            print(f"[FAKE] {self.name} -> {self._value!r}")
        return self._value

    def get(self, *args, **kwargs):
        return self._value

    def __call__(self, *args, **kwargs):
        if args or kwargs:
            return self.set(*args, **kwargs)
        return self.get()

    def __repr__(self):
        return f"<FakeParameter {self.name}={self._value!r}>"
    
    
    
class FakeReadval:
    def __init__(self, camera):
        self.camera = camera
        self.pixels = 1024
        self.wavelengths = np.linspace(420.0, 550.0, self.pixels)

    def get(self,  bkg_rem=None, **kwargs):
        exposure = max(
            float(self.camera._configuration.get("exposure_time", 0.1)),
            0.0,
        )
        time.sleep(exposure)

        spectro = getattr(self.camera, "spectro", None)
        if spectro is not None:
            center = float(spectro.wavelength_nm.get())
            wavelengths = np.asarray(
                spectro.sensor_wavelengths_nm.get(),
                dtype=float,
            )
        else:
            center = float(self.camera._configuration.get("center_wl_nm", 485.0))
            wavelengths = self.wavelengths + center - 485.0

        peak = center + 15.0 * (np.random.rand() - 0.5)
        exposure = float(self.camera._configuration.get("exposure_time", 0.1))
        acc_n = int(self.camera._configuration.get("acc_N", 1))
        shutter_closed = not bool(self.camera.shutter.get())

        if shutter_closed:
            counts = 10 + 10 * np.random.rand(self.pixels)
        else:
            counts = (
                500.0 * exposure * acc_n
                * np.exp(
                    -((wavelengths - peak) ** 2) / (2.0 * 12.0 ** 2)
                )
                + 0.05 * np.arange(self.pixels)
                + 1.0 * np.random.rand(self.pixels)
            )

        if bkg_rem is not None:
            counts = counts - np.asarray(bkg_rem, dtype=float)


        return wavelengths, counts

    __call__ = get


class Fake_spectro:
    def __init__(self):
        self.sensor_pixel_num = FakeParameter(
            "sensor_pixel_num",
            initial=1024,
        )

        self.sensor_pixel_width_um = FakeParameter(
            "sensor_pixel_width_um",
            initial=13.5,
        )

        self._gratings_info = [
            {
                "lines_per_mm": 300,
                "blaze": "300 nm",
                "home_pos": 0,
                "offset": 0,
            },
            {
                "lines_per_mm": 600,
                "blaze": "500 nm",
                "home_pos": 0,
                "offset": 0,
            },
        ]
        self.gratings_info = self._gratings_info

        self.active_grating = FakeParameter(
            "active_grating",
            initial=1,
            validator=int,
        )

        self.sensor_coeffs = FakeParameter(
            "sensor_coeffs",
            initial=np.array([420.0, 0.126, 0.0, 0.0]),
        )

        self.sensor_wavelengths_nm = FakeParameter(
            "sensor_wavelengths_nm",
            initial=np.linspace(420.0, 550.0, 1024),
        )

        self.wavelength_nm = FakeParameter(
            "wavelength_nm",
            initial=485.0,
            validator=lambda value: float(np.clip(value, 400.0, 750.0)),
            on_set=self._wavelength_changed,
        )
        self.focus_mirror_step_pos = FakeParameter(
            "focus_mirror_step_pos",
            initial=313,
            validator=int,
        )
    def _wavelength_changed(self, value):
        time.sleep(1)
        center = float(value)
        wavelengths = np.linspace(center - 65.0, center + 65.0, 1024)
        self.sensor_wavelengths_nm.set(wavelengths)
        self.sensor_coeffs.set(
            np.array([wavelengths[0], 130.0 / 1023.0, 0.0, 0.0])
        )

    def calculate_wavelength_nm(self, pixel_pos):
        pixels = np.asarray(pixel_pos, dtype=float)
        return 420.0 + 0.126 * pixels

class Fake_camera:
    def __init__(self, spectro):
        self.spectro = spectro
        self.shutter = FakeParameter("shutter", initial=True)
        self.cooler_en = FakeParameter("cooler_en", initial=True)
        self.temperature = FakeParameter("temperature", initial=-80.0)
        self.temperature_setpoint = FakeParameter(
            "temperature_setpoint",
            initial=-80,
            validator=int,
            on_set=lambda value: self.temperature.set(value),
        )
        self.temperature_last_status = FakeParameter(
            "temperature_last_status",
            initial="STABILIZED",
        )
        self.cosmic_filter_en = FakeParameter(
            "cosmic_filter_en",
            initial=True,
        )
        self.status = FakeParameter("status", initial="DRV_IDLE")

        self._configuration = {
            "read_mode": "full_vertical_binning",
            "exposure_time": 0.1,
            "acq_mode": "single_scan",
            "acc_N": 1,
        }

        self.readval = FakeReadval(self)

    def conf(self, **kwargs):
        if kwargs:
            self._configuration.update(kwargs)
        return dict(self._configuration)

    def close(self):
        print("[FAKE] Closing iDus camera")


class Fake_spectrometer:
    def __init__(self):
        self.spectro = Fake_spectro()
        self.camera = Fake_camera(self.spectro)

    def __getattr__(self, name):
        if "camera" in self.__dict__:
            return getattr(self.camera, name)
        raise AttributeError(name)

    @property
    def readval(self):
        return self.camera.readval

    @property
    def shutter(self):
        return self.camera.shutter

    @property
    def temperature(self):
        return self.camera.temperature

    @property
    def cooler_en(self):
        return self.camera.cooler_en

    @property
    def temperature_last_status(self):
        return self.camera.temperature_last_status

    @property
    def cosmic_filter_en(self):
        return self.camera.cosmic_filter_en

    @property
    def active_grating(self):
        return self.spectro.active_grating

    @property
    def focus_mirror_step_pos(self):
        return self.spectro.focus_mirror_step_pos
    def conf(self, **kwargs):
        return self.camera.conf(**kwargs)

    def close(self):
        self.camera.close()
        print("[FAKE] Closing Kymera spectrometer")

















