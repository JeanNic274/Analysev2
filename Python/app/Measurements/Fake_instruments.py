
from fileinput import close
import time
import numpy as np
import sys
import threading


class Fake_laser():
    def __init__(self):

        self.softlock_en = FakeParameter(f"softlock_en", initial=0)
        self.laser_mode = FakeParameter(f"laser_mode", initial="cw")
        self.cw_power_permille = FakeParameter(f"cw_power_permille", initial=0)
        self.pulse_burst_freq_Hz = FakeParameter(f"pulse_burst_freq_Hz", initial=0)
        self.temp_laser_head_C = FakeParameter(f"temp_laser_head_C", initial=15)
        self.lh_power_permille = FakeParameter(f"lh_power_permille", initial=1)
        self.laser_head_wavelength_nm = FakeParameter(f"laser_head_wavelength_nm", initial=407)
        
    
    def get_error(self):
        return (0,"")

    def set(self, *value, **kwarg):
        return self.set(*value, **kwarg)

    def get(self, *args, **kwarg):
        return self.get(*args, **kwarg)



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
    
    
    
class Fake_ESP300():
    def __init__(self):
        pass
    
    
    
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


