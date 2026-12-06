
from fileinput import close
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
        self.user_attenuation = FakeParameter(
            "user_attenuation",
            initial=0.0,
        )
        self.wavelength = FakeParameter(
            "wavelength",
            initial=407.0,
        )
        self.power_auto_range = FakeParameter(
            "power_auto_range",
            initial=True,
        )
        self.power_range = FakeParameter(
            "power_range",
            initial=0.001,
        )
        self.readval = FakeParameter(
            "readval",
            initial=0.001,
        )

        self.sensor_idn = FakeParameter(
            "sensor_idn",
            initial="Fake Thorlabs PM100A Sensor",
        )
        self.configuration = FakeParameter(
            "configuration",
            initial="POW",
        )
        self.filter = FakeParameter(
            "filter",
            initial=False,
        )
        self.average = FakeParameter(
            "average",
            initial=10,
        )

        self._noise_level = 0.00002
        self._base_power = 0.001
        self._connected = True

    def get_error(self):
        if not self._connected:
            return (1, "Not connected")

        return (0, "")

    def read_power(self):
        import time
        import numpy as np

        attenuation_db = float(
            self.user_attenuation.get()
        )
        attenuation = 10.0 ** (-attenuation_db / 10.0)
        wavelength_factor = 1.0 - (
            abs(
                float(self.wavelength.get()) - 407.0
            ) / 1000.0
        )

        power = (
            self._base_power
            * wavelength_factor
            * attenuation
            * np.random.normal(
                1.0,
                self._noise_level,
            )
        )

        power = max(0.0, float(power))

        if bool(self.power_auto_range.get()):
            available_ranges = (
                1e-6,
                1e-5,
                1e-4,
                1e-3,
                1e-2,
                1e-1,
                1.0,
            )

            for power_range in available_ranges:
                if power <= power_range:
                    self.power_range.set(power_range)
                    break

        self.readval.set(power)
        time.sleep(0.01)
        return power

    def close(self):
        self._connected = False
        print("[FAKE] Closing Fake_powermeter")
        return True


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




class Fake_MH150():
    def __init__(self):
        pass
    
    def getCountRates(self):
        return (1e6,1000*np.random.randint(1,100), 0,1000*np.random.randint(1,100),1000*np.random.randint(1,100))
    
    
    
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
        start = time.time()

        while True:
            if (
                self.status.getStatusMoving(axis) == 0
                and self.status.getStatusTargetRange(axis)
            ):
                return True

            self.control.setControlOutput(axis, True)
            self.control.setControlMove(axis, True)

            if time.time() - start > timeout:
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
        self.frequency = [900, 400, 700]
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

class FakeParameter:
    def __init__(self, name, initial=None, validator=None):
        self.name = name
        self._value = initial
        self.validator = validator

    def set(self, *value, **kwarg):
        v = value[0] if value else kwarg.get('value')
        if self.validator is not None:
            v = self.validator(v)
        self._value = v
        print(f"[FAKE] {self.name} -> {v!r} (kwarg={kwarg})")
        return self._value

    def get(self, *args, **kwarg):
        print(f"[FAKE] {self.name} read -> {self._value!r}")
        return self._value

    def __repr__(self):
        return f"<FakeParameter {self.name}={self._value!r}>"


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