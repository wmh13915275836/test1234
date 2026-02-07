# -*- coding: UTF-8 -*-

import time
import math

OM70201wvReg = [
    [0x20, 0x00],
    [0x21, 0x01],
    [0x22, 0x02],
    [0x23, 0x04],
    [0x24, 0x06],
    [0x25, 0x07],
    [0x26, 0x0A],
    [0x27, 0x0C],
    [0x28, 0x0F],
    [0x29, 0x24],
    [0x2A, 0x31],
    [0x2B, 0x3F],
    [0x2C, 0x4E],
    [0x2D, 0x5C],
    [0x2E, 0x6A],
    [0x2F, 0x75],
    [0x30, 0x7F],
    [0x31, 0x88],
    [0x32, 0x8F],
    [0x33, 0x96],
    [0x34, 0x9C],
    [0x35, 0xA3],
    [0x36, 0xAA],
    [0x37, 0xB1],
    [0x38, 0xB7],
    [0x39, 0xBE],
    [0x3A, 0xC5],
    [0x3B, 0xCD],
    [0x3C, 0xD5],
    [0x3D, 0xDE],
    [0x3E, 0xEB],
    [0x3F, 0xF8],
    [0x40, 0xFF],
    [0x41, 0x38],
    [0x42, 0x03],
    [0x43, 0x05],
    [0x44, 0x05],
    [0x45, 0x08],
    [0x46, 0x0B],
    [0x47, 0x0B],
    [0x48, 0x07],
    [0x49, 0x06],
    [0x4E, 0x55],
    [0x4F, 0x06],
    [0x50, 0x05],
    [0x51, 0x2B],
    [0x52, 0x0A],
    [0x53, 0x6E],
    [0x54, 0x0A],

    [0x55, 0x0F],
    [0x5A, 0x00],
    [0x5B, 0x11],
    [0x5C, 0x4C],
    [0x5D, 0x0D],
    [0x5E, 0x18],
    [0x5F, 0x80],
    [0x60, 0x6E],
    [0x61, 0xFF],
    [0x62, 0xFC],
    [0x63, 0x50],
    [0x64, 0x1E],
    [0x65, 0x6C],
    [0x66, 0xDC],
    [0x67, 0x01],
    [0x68, 0x32],
    [0x69, 0xE0],

    [0x6A, 0x80],
    [0x80, 0x61],
    [0x01, 0x63],
# #if OM70X0X_USE_SOH_HOST
# 		{0x01, 0x63 | 0x10},
# #else
#         {0x01, 0x63},

# #endif
    [0x0A, 0x80],
    [0x96, 0x01],
    [0x87, 0x4D],
    [0x10, 0x93],
    [0x08, 0x04],
]

class OM70201wvDef:
    PRODUCT_ID = 0x00 #Default 0xB1
    EN_CONF  = 0x01   #Default 0x41
    VCELL_H  = 0x02
    VCELL_L = 0x03
    SOC_H = 0x04
    SOC_L = 0x05
    EXTERNAL_TEMP = 0x06
    INTERNAL_TEMP = 0x07
    CONFIG = 0x60
    INT_CONF = 0x0A
    SOC_ALERT = 0x0B
    TEMP_MAX = 0x0C
    TEMP_MIN = 0x0D
    CURRENT_H = 0x0E
    CURRENT_L = 0x0F
    I2C_WR_PROTECT = 0x1A
    I2C_SLAVE_ADDR = 0x1B
    T_HOST  = 0xA0
    USER_CONF = 0xA1
    CYCLE_CNT_H = 0xA4
    CYCLE_CNT_L = 0xA5
    SOH = 0xA6 #电池健康状态
    AVG_CUR_H = 0xA8
    AVG_CUR_L = 0xA9



class OM70201WV(object):
    """
    
    """

    def __init__(self, dev_addr, i2c_bus=None):
        self._dev_addr = dev_addr
        self.i2c_bus = i2c_bus
        self.is_init = False

    def write_register(self, addr, value):
        '''
        '''
        self.i2c_bus.write(self._dev_addr, [addr, (value >> 8) & 0xFF, value & 0xFF])

    def read_register(self, addr):
        '''
        '''
        rd_data = self.i2c_bus.write_and_read(self._dev_addr, [addr], 1)
        return rd_data[0]

    def write_bytes(self, addr, data):
        assert isinstance(data, list)
        _data = [addr]
        _data.extend(data)
        self.i2c_bus.write(self._dev_addr, _data)
        return True

    def read_reg_bytes(self, addr, length):
        '''
        '''
        rd_data = self.i2c_bus.write_and_read(self._dev_addr, [addr], length)
        return rd_data


    def is_communication_ok(self):
        id = self.read_register(OM70201wvDef.PRODUCT_ID)
        return True if id == 0xB1 else False

    def init_ic(self):
        self.write_register(OM70201wvDef.EN_CONF, 0x41)
        self.write_register(OM70201wvDef.CONFIG, 0x02) #INIT
        # if not self.is_init:
        #     for reg in OM70201wvReg:
        #         self.write_register(reg[0], reg[1])
        #         time.sleep_ms(1)
        #     self.is_init = True
        
    def get_soc(self):
        # self.init_ic()
        soc_h = self.read_register(0x09)
        # soc_l = self.read_register(OM70201wvDef.SOC_L)
        # soc_value = soc_h + (soc_l) / 256.0
        return [soc_h, 0]#soc_value

    # def get_current(self):
    #     # self.init_ic()
    #     curr_l = self.read_register(0x3A)
    #     curr_h = self.read_register(0x3B)
    #     ibat = (curr_h << 8) + curr_l
    #     if (ibat == 0x8000):
    #         ibat = 0
    #     ibat = ibat / 2
    #     return [(ibat>>8)&0xff, ibat&0xff]
    def get_current(self):
        # self.init_ic()
        curr_l = self.read_register(0x3a)
        curr_h = self.read_register(0x3B)
        # ibat = (curr_h << 8) + curr_l
        # ibat = (curr_l << 8) + curr_h
        # if (ibat == 0x8000):
        #     ibat = 0
        # ibat = int(ibat // 2)
        return [curr_l, curr_h]

    def get_voltage(self):
        # self.init_ic()
        volt_l = self.read_register(0x3C)
        volt_h = self.read_register(0x3D)
        # ibat = (curr_h << 8) + curr_l
        # ibat = (curr_l << 8) + curr_h
        # if (ibat == 0x8000):
        #     ibat = 0
        # ibat = int(ibat // 2)
        return [volt_l, volt_h]

    def set_sleep_mode(self, sleep_mode = True):
        if sleep_mode:
            self.write_register(OM70201wvDef.CONFIG, 0x41) #SLEEP
        else:
            try:
                self.write_register(OM70201wvDef.CONFIG, 0x40) #NORMAL
            except:
                self.write_register(OM70201wvDef.CONFIG, 0x40) #NORMAL
        return True

    def read_soh(self):
        return self.read_register(OM70201wvDef.SOH)

    def read_id(self):
        return self.read_register(OM70201wvDef.PRODUCT_ID)

    def is_sleep_mode(self):
        return 0 if ((self.read_register(OM70201wvDef.CONFIG) & 0x02) >> 1) == 1 else 1
