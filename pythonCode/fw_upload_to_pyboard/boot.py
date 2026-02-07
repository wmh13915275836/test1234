from mix.driver.bus.soft_i2c import rtSoftI2CBus
import b105_main


_i2c = rtSoftI2CBus(3, 2)
_main = b105_main.Main(_i2c)
_main.run()