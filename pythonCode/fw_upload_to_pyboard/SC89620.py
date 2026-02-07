# -*- coding: UTF-8 -*-

import time
import math


##VBUS_UVLO = 3.1V, BAT_UVLO = 1.95
class SC89620Def:
    CHARGER_STATUS_1 = 0x1E
    CHARGER_CTL_1 = 0x16
    CHARGER_CURR_LIMIT = 0x02 ##DEFAULT 0x0D

    CHG_STAT = {
        0b000: "Not Charging",
        0b001: "Trickle Charge",
        0b010: "Pre-charge",
        0b011: "Fast Charge",
        0b100: "Taper Charge (CV mode)",
        0b101: "Top-off Timer Active Charging",
        0b110: "Charge Terminated",
        0b111: "Reserved"
    }
    VBUS_STAT = {
        0b000: "No Input, or EN_AUTO_DPDM=0",
        0b001: "USB Host SDP(500mA)",
        0b010: "USB CDP (1.5A)",
        0b011: "USB DCP (1.5A)",
        0b100: "Unknown Adapter (500mA)",
        0b101: "Non-Standard Adapter(1A/2A/2.1A/2.4A)",
        0b110: "HVDCP(1.5A)",
        0b111: "OTG "
    }




class SC89620(object):
    """
    
    """

    def __init__(self, dev_addr, i2c_bus=None):
        self._dev_addr = dev_addr
        self.i2c_bus = i2c_bus

    def write_register(self, addr, value):
        '''
        '''
        self.i2c_bus.write(self._dev_addr, [addr, value])

    def read_register(self, addr):
        '''
        '''
        rd_data = self.i2c_bus.write_and_read(self._dev_addr, [addr], 1)
        return rd_data[0]

    def field_write(self, reg_addr, bit_start, bit_end, value):
        """
        写入寄存器的指定位域
        reg_addr: 寄存器地址
        bit_start: 起始位
        bit_end: 结束位
        value: 要写入的值
        """
        # 读取当前寄存器值
        current_val = self.read_register(reg_addr)
        
        # 创建掩码
        mask_width = bit_end - bit_start + 1
        mask = ((1 << mask_width) - 1) << bit_start
        
        # 清除目标位域并设置新值
        new_val = (current_val & ~mask) | ((value << bit_start) & mask)
        
        # 写入新值
        self.write_register(reg_addr, new_val)
        
    def init_device(self, config=None):
        """
        完整的设备初始化函数，基于SC8962x驱动移植
        config: 配置字典，如果为None则使用默认配置
        """
        # 默认配置参数（基于sc8962x_default_cfg）
        default_config = {
            'pfm_dis': 0,
            'vsys_min': 5,
            'vbat_low_otg': 0,
            'curr_step': 0,
            'pre_chg_curr': 1,
            'itrickle': 0,
            'term_chg_curr': 1,
            'vbat_cv': 70,
            'top_off_timer': 0,
            'vrechg_volt': 0,
            'term_en': 1,
            'hvdcp_en': 0,
            'wdt_timer': 0,
            'en_chg_saft_timer': 1,
            'pre_chg_timer': 0,
            'charge_timer': 0,
            'vac_ovp': 0,
            'iboost': 1,
            'vboost': 3,
            'vindpm_track': 0,
            'vindpm_int_mask': 1,
            'iindpm_int_mask': 1,
            'auto_dpdm_en': 0,
            'ntc_pin_dis': 1,
        }
        
        # 如果提供了配置，则更新默认配置
        if config:
            default_config.update(config)
        
        cfg = default_config
        
        # 寄存器字段定义（基于C代码中的字段映射）
        fields = {
            'F_PFM_DIS': (0x18, 5, 5),
            'F_VSYSMIN': (0x10, 5, 7),
            'F_VBAT_LOW_OTG_MIN': (0x18, 4, 4),
            'F_CHG_CURR_STEP': (0x02, 6, 7),
            'F_IPRECHG': (0x10, 0, 4),
            'F_ITRICKLE': (0x14, 6, 6),
            'F_ITERM': (0x12, 0, 3),
            'F_VBAT_REG': (0x04, 0, 6),
            'F_TOPOFF_TIMER': (0x14, 4, 5),
            'F_VRECHG_CFG': (0x14, 0, 0),
            'F_EN_TERM': (0x14, 3, 3),
            'F_HVDCP_EN': (0x15, 4, 4),
            'F_WD_TIMER': (0x16, 0, 1),
            'F_EN_SAFETY_TIMER': (0x15, 2, 2),
            'F_PRECHG_TIMER': (0x15, 1, 1),
            'F_CHG_TIMER': (0x15, 0, 0),
            'F_VBUS_HV_OVP': (0x08, 5, 5),
            'F_IOTG': (0x06, 6, 7),
            'F_VOTG': (0x12, 5, 7),
            'F_VINDPM_TRACK': (0x14, 1, 2),
            'F_VINDPM_MASK': (0x23, 2, 2),
            'F_IINDPM_MASK': (0x23, 3, 3),
            'F_AUTO_DPDM_EN': (0x15, 6, 6),
            'F_NTC_DIS': (0x1A, 7, 7),
            'F_REG_RESET': (0x17, 7, 7),
            'F_VBUS_OVP_THRE': (0x17, 2, 2),
        }
        
        # 配置参数映射到字段
        props = [
            ('F_PFM_DIS', cfg['pfm_dis']),
            ('F_VSYSMIN', cfg['vsys_min']),
            ('F_VBAT_LOW_OTG_MIN', cfg['vbat_low_otg']),
            ('F_CHG_CURR_STEP', cfg['curr_step']),
            ('F_IPRECHG', cfg['pre_chg_curr']),
            ('F_ITRICKLE', cfg['itrickle']),
            ('F_ITERM', cfg['term_chg_curr']),
            ('F_VBAT_REG', cfg['vbat_cv']),
            ('F_TOPOFF_TIMER', cfg['top_off_timer']),
            ('F_VRECHG_CFG', cfg['vrechg_volt']),
            ('F_EN_TERM', cfg['term_en']),
            ('F_HVDCP_EN', cfg['hvdcp_en']),
            ('F_WD_TIMER', cfg['wdt_timer']),
            ('F_EN_SAFETY_TIMER', cfg['en_chg_saft_timer']),
            ('F_PRECHG_TIMER', cfg['pre_chg_timer']),
            ('F_CHG_TIMER', cfg['charge_timer']),
            ('F_VBUS_HV_OVP', cfg['vac_ovp']),
            ('F_IOTG', cfg['iboost']),
            ('F_VOTG', cfg['vboost']),
            ('F_VINDPM_TRACK', cfg['vindpm_track']),
            ('F_VINDPM_MASK', cfg['vindpm_int_mask']),
            ('F_IINDPM_MASK', cfg['iindpm_int_mask']),
            ('F_AUTO_DPDM_EN', cfg['auto_dpdm_en']),
            ('F_NTC_DIS', cfg['ntc_pin_dis']),
        ]
        
        print("开始SC8962x设备初始化...")
        
        # 1. 寄存器复位
        print("执行寄存器复位...")
        reg_addr, bit_start, bit_end = fields['F_REG_RESET']
        self.field_write(reg_addr, bit_start, bit_end, 1)
        time.sleep(0.1)  # 等待复位完成
        
        # 2. 优化环路响应（直接写入特殊寄存器）
        print("配置优化环路响应...")
        self.write_register(0x90, 0x08)
        self.write_register(0x91, 0x5D)
        self.write_register(0x92, 0x40)
        
        # 3. 初始化电流设置
        self.icc_curr = 0
        
        # 4. 配置所有字段
        print("配置设备参数...")
        for field_name, value in props:
            if field_name not in fields:
                print(f"警告: 未找到字段定义 {field_name}")
                continue
                
            reg_addr, bit_start, bit_end = fields[field_name]
            
            if field_name == 'F_VBUS_HV_OVP':
                # 特殊处理VBUS_HV_OVP
                vbus_ovp_thre_addr, vbus_ovp_thre_start, vbus_ovp_thre_end = fields['F_VBUS_OVP_THRE']
                self.field_write(vbus_ovp_thre_addr, vbus_ovp_thre_start, vbus_ovp_thre_end, 1)
                self.field_write(reg_addr, bit_start, bit_end, value)
            elif field_name == 'F_ITERM':
                # 特殊处理终止电流
                self.set_term_curr(value)
            else:
                print(f"设置 {field_name}: {value}")
                self.field_write(reg_addr, bit_start, bit_end, value)
        
        # 5. 设置默认电流限制
        print("设置默认电流限制...")
        self.set_iindpm(500)  # 设置输入电流限制为500mA
        self.set_ichg(500)    # 设置充电电流为500mA
        
        print("SC8962x设备初始化完成")
        return self.dump_registers()
    
    def set_term_curr(self, curr_ma):
        """设置终止电流"""
        # 简化版本，实际应用中可能需要更复杂的计算
        reg_val = min(max(curr_ma, 0), 15)  # 限制在0-15范围内
        self.field_write(0x12, 0, 3, reg_val)
        
    def set_iindpm(self, curr_ma):
        """设置输入电流限制"""
        # 简化版本，将mA转换为寄存器值
        reg_val = min(max((curr_ma - 100) // 50, 0), 31)  # 100mA起始，50mA步进
        self.field_write(0x06, 0, 4, reg_val)
        
    def set_ichg(self, curr_ma):
        """设置充电电流"""
        # 简化版本，将mA转换为寄存器值
        reg_val = min(max(curr_ma // 80, 0), 63)  # 80mA步进
        self.field_write(0x02, 0, 5, reg_val)
        
    def dump_registers(self):
        """转储寄存器内容用于调试"""
        print("=== 寄存器转储 ===")
        important_regs = [0x02, 0x04, 0x06, 0x08, 0x10, 0x12, 0x14, 0x15, 0x16, 0x17, 0x18, 0x1A]
        for reg in important_regs:
            try:
                value = self.read_register(reg)
                print(f"Reg 0x{reg:02X}: 0x{value:02X} ({value:08b})")
            except Exception as e:
                print(f"读取寄存器 0x{reg:02X} 失败: {e}")
        print("================")
        return True

    def init_ic(self):
        """保持原有的简单初始化函数以兼容现有代码"""
        self.write_register(0x02, 0x09)
        self.write_register(0x04, 0b01100100)
        self.write_register(0x06, 0b00001001)
        self.write_register(0x12, 0b01100001)

    def read_status(self):
        '''
        '''
        res = self.read_register(SC89620Def.CHARGER_STATUS_1)
        CHG_STAT = SC89620Def.CHG_STAT[(res & 0b00111000) >> 3]
        VBUS_STAT = SC89620Def.VBUS_STAT[res & 0b00000111]
        return "Value: {}, CHG_STAT: {}, VBUS_STAT: {}".format(res, CHG_STAT, VBUS_STAT)

    def enable_charge(self, enable=True):
        '''
        '''
        # res = self.read_register(SC89620Def.CHARGER_CTL_1)
        #print(hex(res))
        if enable:
            #print(hex(res | 0b00100000))
            self.write_register(SC89620Def.CHARGER_CTL_1, 0x20) 
        else:
            #print(hex(res & 0b11011111))
            self.write_register(SC89620Def.CHARGER_CTL_1, 0x01)