import time
from machine import Pin, Timer
from rpf.uart_simple import SimpleUART
import json
import ospath
from SC89620 import SC89620
from om70201wv import OM70201WV 
# from mix.driver.bus.soft_i2c import rtSoftI2CBus

FUNCTION_CODE = {
            "set_lowLimit": 0x25,
            "set_highLimit": 0x26,
            "enable_charge": 0x27,
            "led_ctl": 0x28,
            "set_mode": 0x29,
            "oqc_test": 0x30,
            "read_soc": 0x31,
            "read_curr": 0x32,
            "set_sleep_mode": 0x33,
            "battery_detect": 0x34,
            "get_mode": 0x35,
            "read_soh": 0x36,
            "read_id": 0x37,
            "read_sleep_mode": 0x38,
            "write_dlj_bytes": 0x39,
            "read_dlj_bytes": 0x3A,
            "read_voltage": 0x3B,
            "init_system": 0x3C,
        }


ERROR_CODE = {
    "OK":                         0x00,
    "Command Error":              0x01,
    "Operation Not Allowed":      0x02,
    "Checksum Error":             0x03,
    "Frame Length Error":         0x04,
    "Unsupported Function Code":  0x81,
    "Flash Write Error":          0xA3,
    "Other Error":                0xFF
}


class gpioCtl:
    def __init__(self):
        self.gpio_dict = {}

    def add_gpio(self, pin_num, mode=Pin.OUT, pull=Pin.PULL_UP, value=0):
        if self.gpio_dict.get(pin_num, None) is not None:
            raise ValueError(f'pin_num {pin_num} already added')
        self.gpio_dict[pin_num] = Pin(pin_num, mode, pull, value=value)
        return True

    def set_io_switch(self, io_list):
        result = True
        for item in io_list:
            assert isinstance(item, list)
            io, level = item
            assert level in (0, 1)
            gpio = self.gpio_dict.get(io, None)
            if gpio is None:
                raise ValueError(f'io {io} not added')
            gpio.value(level)
            if gpio.value() != level:
                result = False
        return result

class gpioCheck:

    def __init__(self, pin_num):
        self.gpio = Pin(pin_num, Pin.IN)

    def get_level(self):
        return self.gpio.value()

class ChargeDischargeCtl(gpioCtl):
    def __init__(self, charge_pin=6, discharge_pin=7):
        super().__init__()
        self.add_gpio(charge_pin)
        self.add_gpio(discharge_pin)

    def charge_ctl(self, mode, is_enable=True):
        assert mode in ('charge', 'discharge')
        if is_enable:
            if mode == 'charge':
                r = self.set_io_switch([[6, 1], [7, 0]])
            elif mode == 'discharge':
                r = self.set_io_switch([[6, 0], [7, 1]])
            else:
                raise ValueError(f'mode {mode} not supported')
        else:
            r = self.set_io_switch([[6, 0], [7, 0]])
        return r

class LEDCtl(gpioCtl):
    def __init__(self, r_led_pin=8, g_led_pin=9, b_led_pin=10):
        super().__init__()
        self.add_gpio(r_led_pin)
        self.add_gpio(g_led_pin)
        self.add_gpio(b_led_pin)

    def led_ctl(self, led_name, level=True):
        assert led_name in ('r', 'g', 'b')
        if level:
            if led_name == 'r':
                self.set_io_switch([[8, 1], [9, 0], [10, 0]])
            elif led_name == 'g':
                self.set_io_switch([[8, 0], [9, 1], [10, 0]])
            elif led_name == 'b':
                self.set_io_switch([[8, 0], [9, 0], [10, 1]])
        else:
            self.set_io_switch([[8, 0], [9, 0], [10, 0]]) # turn off all

class DetectPin(gpioCheck):
    def __init__(self, pin_num=11):
        super().__init__(pin_num)

    def check_detect(self):
        '''
        check if detect pin is high
        True is detected
        False is not detected
        '''
        return self.get_level() == 0

class StartPin(gpioCheck):
    def __init__(self, pin_num=12):
        super().__init__(pin_num)

    def check_start(self):
        '''
        check if start pin is high
        True is start
        False is not start
        '''
        return self.get_level() == 1

class ChargerReset(gpioCtl):

    def __init__(self, pin_num=5):
        super().__init__()
        self.add_gpio(pin_num, pull=Pin.PULL_DOWN)

    def reset(self):
        self.set_io_switch([[5, 1]])
        time.sleep_ms(100)
        self.set_io_switch([[5, 0]])
        time.sleep_ms(100)
        return True

class ProtocolParser:
    def __init__(self):
        self.FUNCTION_CODE_REV = {v: k for k, v in FUNCTION_CODE.items()}
        self.READ_NAMES = {
            "read_soc",
            "read_curr",
            "battery_detect",
            "get_mode",
            "read_soh",
            "read_id",
            "read_sleep_mode",
            "read_dlj_bytes",
            "read_voltage",
            "get_lowLimit",
            "get_highLimit",
        }

    def _to_bytes_list(self, frame):
        if isinstance(frame, bytes):
            return list(frame)
        if isinstance(frame, str):
            parts = frame.strip().split()
            return [int(p, 16) for p in parts]
        return list(frame)

    def parse_request(self, frame):
        buf = self._to_bytes_list(frame)
        if len(buf) < 7:
            return {"valid": False, "error": "length", "error_code": ERROR_CODE["Frame Length Error"]}
        header = buf[0]
        function_code = buf[1]
        lenght = buf[2]
        wr_flag = buf[3]
        xor_val = buf[-2]
        terminator = buf[-1]
        data = buf[4:-2]
        if header != 0x25:
            return {"valid": False, "error": "header", "error_code": ERROR_CODE["Command Error"]}
        if function_code not in self.FUNCTION_CODE_REV:
            return {"valid": False, "error": "function_code", "error_code": ERROR_CODE["Unsupported Function Code"]}
        if wr_flag not in [0x55, 0xAA]:
            return {"valid": False, "error": "wr_flag", "error_code": ERROR_CODE["Flash Write Error"]}
        lst = [wr_flag]
        if data:
            lst.extend(data)
        lst.append(xor_val)
        lst.append(terminator)
        if len(lst) != lenght:
            return {"valid": False, "error": "length_mismatch", "error_code": ERROR_CODE["Frame Length Error"]}
        xor_calc = 0
        for v in [header, function_code, lenght, wr_flag] + data:
            xor_calc ^= v
        if xor_calc != xor_val:
            return {"valid": False, "error": "checksum", "error_code": ERROR_CODE["Checksum Error"]}
        return {
            "valid": True,
            "header": header,
            "function_code": function_code,
            "function_name": self.FUNCTION_CODE_REV.get(function_code),
            "length": lenght,
            "wr_flag": wr_flag,
            "data": data,
            "xor": xor_val,
            "terminator": terminator,
        }

    def parse_response(self, frame):
        buf = self._to_bytes_list(frame)
        if len(buf) < 7:
            return {"valid": False, "error": "length", "error_code": 0x04}
        header = buf[0]
        function_code = buf[1]
        lenght = buf[2]
        result = buf[3]
        xor_val = buf[-2]
        terminator = buf[-1]
        data = buf[4:-2]
        if header != 0x25:
            return {"valid": False, "error": "header", "error_code": 0x01}
        if function_code not in self.FUNCTION_CODE_REV:
            return {"valid": False, "error": "function_code", "error_code": 0x81}
        lst = [result]
        if data:
            lst.extend(data)
        lst.append(xor_val)
        lst.append(terminator)
        if len(lst) != lenght:
            return {"valid": False, "error": "length_mismatch", "error_code": 0x04}
        xor_calc = 0
        for v in [header, function_code, lenght, result] + data:
            xor_calc ^= v
        if xor_calc != xor_val:
            return {"valid": False, "error": "checksum", "error_code": 0x03}
        return {
            "valid": True,
            "header": header,
            "function_code": function_code,
            "function_name": self.FUNCTION_CODE_REV.get(function_code),
            "length": lenght,
            "result": result,
            "data": data,
            "xor": xor_val,
            "terminator": terminator,
        }

    def _hex_join(self, lst):
        #return " ".join("%02X" % x for x in lst)
        return lst

    def build_request(self, name, slot, data=None):
        fc = FUNCTION_CODE.get(name, 0xff)
        wr = 0x55 if name in self.READ_NAMES else 0xAA
        t = [0x25, fc, 0, wr, slot]
        if isinstance(data, list):
            t.extend(data)
            length = 0x04 + len(data)
        elif isinstance(data, int):
            t.append(data)
            length = 0x05
        else:
            length = 0x04
        t[2] = length
        xor = 0
        for v in t:
            xor ^= v
        t.append(xor)
        t.append(0x0A)
        return self._hex_join(t)

    def build_response(self, name, data=None):
        fc = FUNCTION_CODE.get(name, 0xff)
        t = [0x25, fc, 0]
        # print("build_response1: {}".format(t))
        # print("data: {}".format(data))
        data = data or []
        t.extend(data)
        length = len(data) + 1 + 1
        t[2] = length
        xor = 0
        for v in t:
            xor ^= v
        t.append(xor)
        t.append(0x0A)
        # print("build_response2: {}".format(t))
        return self._hex_join(t)

class Main:

    def __init__(self, i2cObj):
        self.led = LEDCtl()
        self.charge_discharge = ChargeDischargeCtl()
        self.detect = DetectPin()
        self.start = StartPin()
        self.creset = ChargerReset()
        self.parser = ProtocolParser()
        self.uart = SimpleUART(uart_id=0, baudrate=115200, tx_pin=0, rx_pin=1)
        self.config_dict =self._loadConfig()
        self.lowLimit = self.config_dict.get('lowLimit', 80)
        self.highLimit = self.config_dict.get('highLimit', 95)
        self.start_flag = 0x01
        self.last_start_flag = 0x00
        self.sc89620 = SC89620(0x6B, i2cObj)
        # add by matthew@ 20250913 address modify from 0x38 to 0x55
        self.om70201 = OM70201WV(0x55, i2cObj)
        self.value = 100
        self.first_time = True
        self.enable_charge_flag = False
        self.currentMode = 'charge' # normal, charge, discharge
        self.lastMode = 'normal'

    def reset(self):
        self.led.led_ctl('r', False)
        self.charge_discharge.charge_ctl('charge', False)
        try:
            self.sc89620.reset()
        except:
            pass
        try:
            self.om70201.reset()
        except:
            pass

    def _enable_charge(self, soc_value, enable_led=True):
        self.enable_charge_flag = True
        try:
            self.sc89620.init_ic()
            if 0<= soc_value < self.lowLimit:
                self.lastMode = 'charge'
                self.charge_discharge.charge_ctl('charge', True)
                if enable_led:
                    self.led.led_ctl('r', True)
                # self.sc89620.init_ic()
                self.sc89620.enable_charge(True)
                # self.chargeFlag = True
                # self.dischargeFlag = False
            elif self.lowLimit <= soc_value < self.highLimit:
                self.lastMode = 'normal'
                self.charge_discharge.charge_ctl('charge', False)
                if enable_led:
                    self.led.led_ctl('g', True)
                # self.sc89620.init_ic()
                self.sc89620.enable_charge(False)
                # self.chargeFlag = False
                # self.dischargeFlag = False
            elif self.highLimit <= soc_value <= 100:
                self.lastMode = 'discharge'
                self.charge_discharge.charge_ctl('discharge', True)
                if enable_led:
                    self.led.led_ctl('b', True)
                # self.sc89620.init_ic()
                self.sc89620.enable_charge(False)
            else:
                self.lastMode = 'shutdown'
                self.charge_discharge.charge_ctl('charge', False)
                if enable_led:
                    self.led.led_ctl('b', False)
                self.sc89620.enable_charge(False)
        except:
            return False
        return True

#########################################main#########################################

    def start_test(self):
        # print("start test")
        t = self.start.check_start()
        # print("start.check_start: {}".format(t))
        self.start_flag = t
        if self.start_flag == 0x01:
            # print("self.detect.check_detect(): {}".format(self.detect.check_detect()))
            self.last_start_flag = 0x01
            if self.detect.check_detect():
                try:
                    # print("1"*10)
                    if self.first_time:
                        # print("2"*10)
                        self.om70201.init_ic()
                        self.om70201.get_soc()
                        time.sleep(1.5)
                        self.first_time = False
                        self.enable_charge_flag = False
                        return True
                    # print("3"*10)
                    r = self.om70201.get_soc()
                    t = r[0]
                    # print("soc: {}".format(t))
                    if 0<= t < self.lowLimit:
                        self.currentMode = 'charge'
                    elif self.lowLimit <= t < self.highLimit:
                        self.currentMode = 'normal'
                    elif self.highLimit <= t <= 100:
                        self.currentMode = 'discharge'
                    else:
                        self.currentMode = 'shutdown'
                    if self.lastMode != self.currentMode:
                        self.enable_charge_flag = False

                    if not self.enable_charge_flag :
                        self._enable_charge(t)
                    # print("t: {}".format(t))
                    # print("self.highLimit: {}, self.lowLimit: {}".format(self.highLimit, self.lowLimit))
                    # print("self.currentMode: {}".format(self.currentMode))
                    # current = self.get_current()
                    # print("current: {}".format(current))
                    # if self.currentMode == 'charge':
                    #     if t <= self.lowLimit:
                    #         self.enable_charge(t)
                    #     else:
                    #         pass
                    # else:                    
                except:
                    # print("4"*10)
                    self.enable_charge_flag = False
                    # print("5"*10)
                    self._enable_charge(0, False)
                    # print("6"*10)
                    time.sleep(0.5)
                    # print("7"*10)
                    self._enable_charge(int((self.highLimit + self.lowLimit)/2), False)
                    # t = self.get_soc()
                    # self.enable_charge(t)
                return True
            else:
                self.first_time = False
                self._enable_charge(-1)
            return False
        else:
            if self.start_flag == 0x02:
                self.last_start_flag = 0x02
                self.value = self.value - 10
                if self.value <= 0:
                    self.value = 100
                self._enable_charge(self.value)
                return True 
            else:
                if self.last_start_flag == 0x01:
                # if self.start_flag != 0x00:
                    
                    if self.charge_discharge.enable_charge_switch(False):
                    # if self.enable_charge(-1):
                        self.last_start_flag == 0x00
                # self.enable_charge(-1)
                return True
        

    def run(self):
        self.uart.set_callback(self.__parse_request)
        self.reset()
        self.timer = Timer(-1)
        self.timer.init(period=2000, mode=Timer.PERIODIC, callback=lambda t: self.start_test())


#########################################callback#########################################

    def __parse_request(self, data):
        # print(f"[RX] {[hex(d) for d in data]}")
        result = self.parser.parse_request(data)
        function_name = result.get('function_name', 0xff)
        # print(result)
        if result['valid']:
            function_name = result['function_name']
            # data = result['data']
            data = self.__handle_function(function_name, result)
            # print(data)
            error_code = 0x00
        else:
            error_code = result['error_code']
            data = []
        result = self.parser.build_response(function_name, data)
        # print(f"[TX] {[hex(d) for d in result]}")
        # rsp = "".join(chr(d) for d in result)
        # print(rsp, len(rsp))
        self.uart.uart.write(bytearray(result))
        #for d in data:
        #    self.uart.send(d)

    def __handle_function(self, function_name, data):
        func = getattr(self, function_name, None)
        _data = [0xfe]
        if callable(func):
            _data = func(data)
        return _data

    def _loadConfig(self, path="config.json"):
        load_json = {}
        assert ospath.exists(path)
        with open(path, 'r') as f:
            load_json = json.load(f)
        return load_json

    def _saveConfig(self):
        config_file = "config.json"
        with open(config_file, 'w') as f:
            f.write(json.dumps(self.config_dict))

#########################################subfunction#########################################

    def set_lowLimit(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0xAA:
            self.lowLimit = rtAliCtlPto['data'][1]
            self.config_dict["lowLimit"] = self.lowLimit
            self._saveConfig()
            return [0x00]
        elif rtAliCtlPto['wr_flag'] == 0x55:
            return [0x00, self.lowLimit]
        else:
            return [0x02]

    def set_highLimit(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0xAA:
            self.highLimit = rtAliCtlPto['data'][1]
            self.config_dict["highLimit"] = self.highLimit
            self._saveConfig()
            return [0x00]
        elif rtAliCtlPto['wr_flag'] == 0x55:
            return [0x00, self.highLimit]
        else:
            return [0x02]

    def enable_charge(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        _isEnable = rtAliCtlPto['data'][1]
        if rtAliCtlPto['wr_flag'] == 0xAA:
            if _isEnable == 0x01:
                self.charge_discharge.charge_ctl('charge', True)
            else:
                self.charge_discharge.charge_ctl('charge', False)
                # l = self.ctlObj[_slot].get_low_limit()
                # h = self.ctlObj[_slot].get_high_limit()
                # v = int((l + h) / 2)
                # self.ctlObj[_slot].enable_charge(v)
            return [0x00]
        else:
            return [0x02]

    def led_ctl(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        _color_num = rtAliCtlPto['data'][1]
        _open_close = rtAliCtlPto['data'][2]
        if _color_num == 0x00:
            _color = "r"
        elif _color_num == 0x01:
            _color = "g"
        elif _color_num == 0x02:
            _color = "b"
        else:
            return [0x02]
        if _open_close == 0x00:
            isEnable = False
        else:
            isEnable = True
        if rtAliCtlPto['wr_flag'] == 0xAA:
            self.led.led_ctl(_color, isEnable)
            return [0x00]
        else:
            return [0x02]

    def set_mode(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        _mode = rtAliCtlPto['data'][1]
        if rtAliCtlPto['wr_flag'] == 0xAA:
            self.start_flag = _mode
            return [0x00]
        else:
            return [0x02]

    def read_soc(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            r = self.om70201.get_soc()
            t = [0x00, _slot]
            t.extend(r)
            return t
        else:
            return [0x02]

    def read_curr(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            r = self.om70201.get_current()
            t = [0x00, _slot]
            t.extend(r)
            return t
        else:
            return [0x02]

    def read_voltage(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            r = self.om70201.get_voltage()
            t = [0x00, _slot]
            t.extend(r)
            return t
        else:
            return [0x02]

    def set_sleep_mode(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0xAA:
            _enable = rtAliCtlPto['data'][1]
            try:
                if _enable == 0x01:
                    self.om70201.set_sleep_mode(True)
                else:
                    self.om70201.set_sleep_mode(False)
                # self.uartObj.write("Current SOC: {}".format(r))
                return [0x00]
            except:
                return [0xff]
        else:
            return [0x02]

    def battery_detect(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            t = self.detect.check_detect()
            return [0x00, _slot, 0x01 if t else 0x00]
        else:
            return [0x02]

    def get_mode(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            return [0x00, _slot, self.start_flag]
        else:
            return [0x02]

    def read_id(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            r = self.om70201.read_id()
            t = [0x00, _slot]
            t.extend(r)
            return t
        else:
            return [0x02]

    def read_soh(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            r = self.om70201.read_soh()
            t = [0x00, _slot]
            t.append(r)
            return t
        else:
            return [0x02]

    def read_sleep_mode(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            r = self.om70201.is_sleep_mode()
            t = [0x00, _slot, r]
            return t
        else:
            return [0x02]

    def write_dlj_bytes(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0xAA:
            try:
                addr = rtAliCtlPto['data'][1]
                data = rtAliCtlPto['data'][2:]
                # print("addr: {}, data: {}".format(addr, data))
                r = self.om70201.write_bytes(addr, data)
                if r:
                    return [0x00]
                else:
                    return [0xff]
            except:
                return [0xff]
        else:
            return [0x02]

    def read_dlj_bytes(self, rtAliCtlPto):
        _slot = rtAliCtlPto['data'][0]
        if rtAliCtlPto['wr_flag'] == 0x55:
            addr = rtAliCtlPto['data'][1]
            length = rtAliCtlPto['data'][2]
            # print("addr: {}, length: {}".format(addr, length))
            try:
                data = self.om70201.read_reg_bytes(addr, length)
                t = [0x00, _slot]
                t.extend(list(data))
                return t
            except:
                return [0xff]
        else:
            return [0x02]

# _i2c = rtSoftI2CBus(3, 2)
# _main = Main(_i2c)
# _main.run()