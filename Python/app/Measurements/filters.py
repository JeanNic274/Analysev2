import time
import serial
import pyvisa

# try: from pylablib.devices import Thorlabs
# except ImportError as e: print(e)




class Handler_ESP300:
    def __init__(self,device_visa, move_timeout_s = 15, tolerance_mm = 0.01, filter_axis = 2, detection_axis = 3):
        
        self.device_visa = device_visa
        self.move_timeout_s = move_timeout_s
        self.tolerance_mm = tolerance_mm
        self.filter_axis = filter_axis
        self.detection_axis = detection_axis
        
        self.detector_positions = {'apd': 0.0, 'spectro': -49.0, 'camera': 47.5}
        self.filter_positions = {'no-filter': -24.0, 'n405': 0.0, 'n533': 25.0}
    
    def close(self):
        method = getattr(self.device_visa, "close", None)
        if callable(method):
            method()

class Handler_FilterWheel:
    def __init__(self,port,baudrate,timeout,offset = 11.224, steps = 1400 ):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.offset = offset
        self.steps = steps
        self.filter_wheel = {
            0:  "open",       
            1:  "lp-420",
            2:  "lp-550",
            3:  "bp-590-5",      
            4:  "bp-750-20",
            5:  "bp-435-10",
            6:  "bp-620-5",      
            7:  "bp-630-5",
            8:  "bp-650-5",      
            9:  "lp-650",
            10: "bp-450-20",
            11: "bp-600-20",
            12: "bp-650-20",
            13: "bp-638-1.1",
            14: "bp-560-5",
            15: "blocked",
        }
        
    def close(self):
        return



def start_kdc(SN="27257399", kdc=None, force=True):
    """
    Initializes and connects to a Thorlabs Kinesis Motor (rotation mount).
    
    Args:
        SN (str): Serial number of the motor. Defaults to "27257399".
        kdc (Thorlabs.KinesisMotor, optional): Existing KDC motor instance.
        force (bool): If True, forces the motor to home upon starting. Defaults to False.
        
    Returns:
        Thorlabs.KinesisMotor: The connected motor object.
    """
    if kdc is not None:
        return kdc
    else:
        try:
            kdc = Thorlabs.KinesisMotor(SN)
            kdc.open()
            print(f"Homing KDC motor SN: {SN}...")
            kdc.home(force=force)
            print(f"Connected to KDC motor SN: {SN}")
            return kdc
        except Exception as e:
            print(f"ERROR: Failed to connect to KDC motor: {e}")
            return None


def kdc_position_deg(kdc=None):
    """
    Reads the current position of the Thorlabs KDC rotation mount in degrees.
    
    Args:
        kdc (Thorlabs.KinesisMotor, optional): Existing KDC motor instance.
        
    Returns:
        float: Current position in degrees.
    """
    kdc_local = False
    if kdc is None:
        kdc = start_kdc()
        kdc_local = True
        
    if kdc is None:
        print("ERROR: KDC motor is not initialized.")
        return 0.0

    current_steps = kdc.get_position()
    current_deg = current_steps / 1919.6418578623391
    
    if kdc_local and kdc:
        try:
            kdc.close()
        except Exception:
            pass
    return current_deg




def start_kdc(SN="27257399", kdc=None, force=False):
    if kdc is not None:
        return kdc
    else:
        try:
            kdc = Thorlabs.KinesisMotor(SN)
            kdc.open()
            if force:
                print(f"Homing KDC motor SN: {SN}...")
                # sync=False allows the script to continue running so we can poll
                kdc.home(force=True, sync=False) 
                time.sleep(0.2) # Give the motor a moment to start moving
                
                # Poll position while homing
                try:
                    while kdc.is_moving():
                        curr_deg = kdc.get_position() / 1919.6418578623391
                        print(f"Homing... Current Position: {curr_deg:.2f}°", end='\r')
                        time.sleep(0.05)
                    print("\nHoming complete.")
                except Exception:
                    # Fallback if is_moving behaves as a property
                    while getattr(kdc, 'is_moving', False):
                        curr_deg = kdc.get_position() / 1919.6418578623391
                        print(f"Homing... Current Position: {curr_deg:.2f}°", end='\r')
                        time.sleep(0.05)
                    print("\nHoming complete.")
                    
            print(f"Connected to KDC motor SN: {SN}")
            return kdc
        except Exception as e:
            print(f"ERROR: Failed to connect to KDC motor: {e}")
            return None



def kdc_move_deg(deg, kdc=None, showcmd=True):
    """
    Moves the Thorlabs KDC rotation mount to the specified angle in degrees.
    
    Args:
        deg (float): Target angle in degrees.
        kdc (Thorlabs.KinesisMotor, optional): Existing KDC motor instance.
        showcmd (bool): If True, prints polling status. If False, moves silently.
    """
    kdc_local = False
    if kdc is None:
        kdc = start_kdc()
        kdc_local = True
        
    if kdc is None:
        if showcmd: print("ERROR: KDC motor is not initialized.")
        return

    step = deg * 1919.6418578623391
    kdc.move_to(step)
    
    time.sleep(0.05)
    
    # Poll position while moving
    try:
        while kdc.is_moving():
            if showcmd:
                curr_deg = kdc.get_position() / 1919.6418578623391
                print(f"Moving... Current Angle: {curr_deg:.2f}° (Target: {deg:.2f}°)", end='\r')
            time.sleep(0.05)
            
        if showcmd:
            final_deg = kdc.get_position() / 1919.6418578623391
            print(f"\nMovement complete. Final Angle: {final_deg:.2f}°")
            
    except Exception:
        # Fallback if is_moving behaves as a property
        while getattr(kdc, 'is_moving', False):
            if showcmd:
                curr_deg = kdc.get_position() / 1919.6418578623391
                print(f"Moving... Current Angle: {curr_deg:.2f}° (Target: {deg:.2f}°)", end='\r')
            time.sleep(0.05)
            
        if showcmd:
            final_deg = kdc.get_position() / 1919.6418578623391
            print(f"\nMovement complete. Final Angle: {final_deg:.2f}°")

    if kdc_local and kdc:
        try:
            kdc.close()
        except Exception:
            pass

