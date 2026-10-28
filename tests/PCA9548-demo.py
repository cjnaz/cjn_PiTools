#!/usr/bin/env python3
"""Demo/test for PCA9548

Produce / compare to golden results:
    ./PCA9548-demo.py       compare to PCA9548-golden.txt

    Expected differences:
        None
"""

#==========================================================
#
#  Chris Nelson, Copyright 2026
#
# 1.2 261024 - Update for Trixie, lgpio/rgpio
# 1.1 260524 - Added tests 4 for monitor_ch
# 1.0 260401 - New
#
#==========================================================

__version__ =   '1.2'
TOOLNAME =      'PCA9548_demo'


import argparse
import re
import lgpio as l_sbc
import rgpio
import time

from cjnfuncs.core              import set_toolname, setuplogging, logging, set_logging_level
from cjn_PiTools.shared         import pi_i2c
from cjn_PiTools.PCA9548        import PCA9548


PCA9548_RESBD = {'addr': 0x71, 'name': 'PCA9548_Res'}
PCA9548_IRRBD = {'addr': 0x75, 'name': 'PCA9548_Irr'}
RESET_GPIO =            25
RELAY_3V3_GPIO =        21
RELAY_5V0_GPIO =        26


set_toolname(TOOLNAME)
setuplogging(ConsoleLogFormat="{module:>35}.{funcName:30} - {levelname:>8}:  {message}")
set_logging_level(logging.DEBUG)
set_logging_level(logging.DEBUG, 'cjn_PiTools.shared')
set_logging_level(logging.DEBUG, 'cjn_PiTools.PCA9548')


parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument('-t', '--test', default='0',
                    help="Test number to run (default 0) - 0 runs all tests")
parser.add_argument('-x', '--expand-exception', action='store_true',
                    help="Expand exceptions with trace stack for test debug")
cli_args = parser.parse_args()


logging.warning (f"\n\n---- Test Init ------------------------------------------------------")

# Turn on power control relays which power devices plugged into the Board_1 I2C jacks, and de-reset the PCA9548
chip = l_sbc.gpiochip_open(0)
l_sbc.gpio_claim_output(chip, RELAY_3V3_GPIO, 1)
l_sbc.gpio_claim_output(chip, RELAY_5V0_GPIO, 1)
time.sleep(0.1)
l_sbc.gpio_claim_output(chip, RESET_GPIO, 1)
time.sleep(0.1)
l_sbc.gpiochip_close(chip)

# Get i2c bus and device handles
i2c_bus_smbus_h =           pi_i2c('smbus', bus_name='i2c_bus_smbus_h')
i2c_bus_lgpio_h =           pi_i2c(l_sbc,   bus_name='i2c_bus_lgpio_h')
r_sbc =                     rgpio.sbc()
i2c_bus_rgpio_h =           pi_i2c(r_sbc,   bus_name='i2c_bus_rgpio_h')

# Instantiate I2C bus switches
pca9548_resBd_smbus_h =     PCA9548(PCA9548_RESBD['name']+'_smbus', PCA9548_RESBD['addr'], i2c_bus_smbus_h)
pca9548_irrBd_smbus_h =     PCA9548(PCA9548_IRRBD['name']+'_smbus', PCA9548_IRRBD['addr'], i2c_bus_smbus_h)

pca9548_resBd_lgpio_h =     PCA9548(PCA9548_RESBD['name']+'_lgpio', PCA9548_RESBD['addr'], i2c_bus_lgpio_h)
pca9548_irrBd_lgpio_h =     PCA9548(PCA9548_IRRBD['name']+'_lgpio', PCA9548_IRRBD['addr'], i2c_bus_lgpio_h)

pca9548_resBd_rgpio_h =     PCA9548(PCA9548_RESBD['name']+'_rgpio', PCA9548_RESBD['addr'], i2c_bus_rgpio_h)
pca9548_irrBd_rgpio_h =     PCA9548(PCA9548_IRRBD['name']+'_rgpio', PCA9548_IRRBD['addr'], i2c_bus_rgpio_h)



def dotest (desc, expect, func, *args, **kwargs):
    logging.warning (f"\n\n==============================================================================================\n" +
                     f"Test {tnum} - {desc}\n" +
                     f"  GIVEN:      {args}, {kwargs}\n" +
                     f"  EXPECT:     {expect}")
    try:
        result = func(*args, **kwargs)
        logging.warning (f"\n  RETURNED:   {result}")
        return result
    except Exception as e:
        if cli_args.expand_exception:
            logging.exception (f"\n  RAISED:     {type(e).__name__}: {e}")
        else:
            logging.error (f"\n  RAISED:     {type(e).__name__}: {e}")
        return e


tnum_parse = re.compile(r"([\d]+)([\w]*)")
def check_tnum(tnum_in, include0='0'):
    global tnum
    tnum = tnum_in
    if cli_args.test == include0  or  cli_args.test == tnum_in:  return True
    try:
        if int(cli_args.test) == int(tnum_parse.match(tnum_in).group(1)):  return True
    except:  pass
    return False


#===============================================================================================
if __name__ == '__main__':

    #-------------------------------------------------------------------------
    # Basic demo write/read PCA9548 control register
    if check_tnum('1a'):
        def func():
            pca9548_resBd_smbus_h.write_control_reg (0x55)
            return pca9548_resBd_smbus_h.read_control_reg ()
        dotest ("write and read the control reg - smbus api", "85 (0x55)", func)


    if check_tnum('1b'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg (0xaa)
            return pca9548_resBd_lgpio_h.read_control_reg ()
        dotest ("write and read the control reg - lgpio api", "170 (0xaa)", func)


    if check_tnum('1c'):
        def func():
            pca9548_resBd_rgpio_h.write_control_reg (0xa5)
            return pca9548_resBd_rgpio_h.read_control_reg ()
        dotest ("write and read the control reg - rgpio api", "165 (0xa5)", func)


    if check_tnum('1d'):
        def func():
            pca9548_resBd_smbus_h.write_control_reg (0xaa)
            logging.info (f"channel_enable_bitmap:  0b{pca9548_resBd_lgpio_h.channel_enable_bitmap:0>8b}")
            pca9548_resBd_rgpio_h.read_control_reg()

            logging.info ("")
            pca9548_resBd_lgpio_h.write_control_reg (0xff)
            logging.info (f"channel_enable_bitmap:  0b{pca9548_resBd_smbus_h.channel_enable_bitmap:0>8b}")
            pca9548_resBd_rgpio_h.read_control_reg()

            logging.info ("")
            pca9548_resBd_rgpio_h.write_control_reg('5')
            logging.info (f"channel_enable_bitmap:  0b{pca9548_resBd_smbus_h.channel_enable_bitmap:0>8b}")
            pca9548_resBd_smbus_h.read_control_reg()
        dotest ("Mix it up across apis", "None, no exception", func)


    #-------------------------------------------------------------------------
    # Exercise build_bitmap()
    if check_tnum('2a'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap (0)
        dotest ("int value 0", "0", func)


    if check_tnum('2b'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap (0x55)
        dotest ("int value 0x55", "85 (0x55)", func)


    if check_tnum('2c'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap ('0')
        dotest ("str '0'", "1 - channel 0 enabled", func)


    if check_tnum('2d'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap ('7')
        dotest ("str '7'", "128 (decimal) - channel 7 enabled", func)


    if check_tnum('2e'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap ('-1')
        dotest ("str -1", "0 - No channel enabled", func)


    if check_tnum('2f'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap ('Hello')
        dotest ("str 'Hello'", "ValueError: invalid literal for int() with base 10: 'Hello'", func)


    if check_tnum('2g'):
        def func():
            return pca9548_resBd_lgpio_h._build_bitmap ('9')
        dotest ("str '9'", "ValueError: <PCA9548_Res_lgpio> channel_value (str) must be int range -1 to 7 - received <9>", func)


    #-------------------------------------------------------------------------
    # Exercise bitmap_to_channel_str()
    if check_tnum('3a'):
        dotest ("bitmap 1", "0 (str)", pca9548_resBd_lgpio_h._bitmap_to_channel_str, 1)


    if check_tnum('3b'):
        dotest ("bitmap 0x55", "0 2 4 6 (str)", pca9548_resBd_lgpio_h._bitmap_to_channel_str, 0x55)


    if check_tnum('3c'):
        dotest ("bitmap 0xff", "0 1 2 3 4 5 6 7 (str)", pca9548_resBd_lgpio_h._bitmap_to_channel_str, 0xff)


    if check_tnum('3d'):
        dotest ("bitmap 0", "'' (empty str)", pca9548_resBd_lgpio_h._bitmap_to_channel_str, 0)


    #-------------------------------------------------------------------------
    # monitor_ch tests
    if check_tnum('4a'):
        def func():
            xx = PCA9548('test_4a', PCA9548_RESBD['addr'], i2c_bus_smbus_h, monitor_ch='7')
            xx.write_control_reg('3')
            xx.read_control_reg()
            xx.write_control_reg('-1')
            xx.read_control_reg()
            xx.write_control_reg(0x55)
            xx.read_control_reg()
        dotest ("monitor_ch 7", "None", func)


    if check_tnum('4b'):
        def func():
            xx = PCA9548('test_4a', PCA9548_RESBD['addr'], i2c_bus_smbus_h, monitor_ch=0xc1)
            xx.write_control_reg('3')
            xx.read_control_reg()
            xx.write_control_reg('-1')
            xx.read_control_reg()
            xx.write_control_reg(0x55)
            xx.read_control_reg()
        dotest ("monitor_ch 0, 6, 7", "None", func)


    #-------------------------------------------------------------------------
    # Error conditions
    if check_tnum('13a'):
        def func():
            bad_addr_handle =  PCA9548('PCA9548_Bad', 0x80, i2c_bus_rgpio_h)
        dotest ("Bad I2C address", "ValueError: <PCA9548_Bad> PCA9548 device.addr must be 0x70 - 0x77, received <0x80>", func)


    if check_tnum('13b'):
        def func():
            bad_name_handle =  PCA9548(['PCA9548_Bad'], 0x71, i2c_bus_rgpio_h)
        dotest ("Bad device.name", "ValueError: PCA9548 device.name must be str, received <['PCA9548_Bad']>", func)


    if check_tnum('13c'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg (0x1ff)
        dotest ("Int bitmap out of range", "ValueError: <PCA9548_Res_lgpio> channel_value (int) must be int range 0x00 to 0xFF - received <511> / <0x1ff>"
        "", func)


    if check_tnum('13d'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg ('7c')
        dotest ("Bad string channel select", "ValueError: invalid literal for int() with base 10: '7c'", func)


    if check_tnum('13e'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg ('-2')
        dotest ("String channel select out of range", "ValueError: <PCA9548_Res_lgpio> channel_value (str) must be int range -1 to 7 - received <-2>", func)


    if check_tnum('13f'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg ('8')
        dotest ("String channel select out of range", "ValueError: <PCA9548_Res_lgpio> channel_value (str) must be int range -1 to 7 - received <8>", func)


    if check_tnum('13g'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg ('4')
            return pca9548_irrBd_lgpio_h.write_control_reg (0x55)
        dotest ("PCA9548_Irr not accessible for write - lgpio api", "-256 (I2C_ERROR)", func)


    if check_tnum('13h'):
        def func():
            pca9548_resBd_smbus_h.write_control_reg ('4')
            return pca9548_irrBd_smbus_h.write_control_reg (0x55)
        dotest ("PCA9548_Irr not accessible for write - smbus api", "-256 (I2C_ERROR)", func)


    if check_tnum('13i'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg ('0')
            pca9548_irrBd_lgpio_h.write_control_reg (0x55)
            pca9548_resBd_lgpio_h.write_control_reg ('4')
            return pca9548_irrBd_lgpio_h.read_control_reg()
        dotest ("PCA9548_Irr not accessible for read - lgpio api", "-256 (I2C_ERROR)", func)


    if check_tnum('13j'):
        def func():
            pca9548_resBd_lgpio_h.write_control_reg ('0')
            pca9548_irrBd_smbus_h.write_control_reg (0x55)
            pca9548_resBd_lgpio_h.write_control_reg ('4')
            return pca9548_irrBd_smbus_h.read_control_reg()
        dotest ("PCA9548_Irr not accessible for read - api smbus", "-256 (I2C_ERROR)", func)


    if check_tnum('13k'):
        def func():
            PCA9548('PCA9548_Bad_monitor_ch', PCA9548_RESBD['addr'], i2c_bus_rgpio_h, monitor_ch=0x100)
        dotest ("Monitor_ch error", "ValueError: <PCA9548_Bad_monitor_ch> channel_value (int) must be int range 0x00 to 0xFF - received <256> / <0x100>", func)


    #-------------------------------------------------------------------------
    # Development cases

    if check_tnum('50', include0=False):



        def func():
            pca9548_resBd_lgpio_h.write_control_reg (0xaa)
            return pca9548_resBd_lgpio_h.read_control_reg ()

        dotest ("write and read the control reg - api smbus", "170 (0xaa)", func)

    #     def func():
    #         sht3x_44_inst_pio.soft_reset()
    #         # sht3x_44_inst_pio.write_alert_reg('High_Set', 60, 80, tempunits='C')
    #         sht3x_44_inst_pio.read_alert_reg('High_Set',   tempunits='C')
    #         sht3x_44_inst_pio.read_alert_reg('High_Set')
    #         sht3x_44_inst_pio.read_alert_reg('High_Clear', tempunits='C')
    #         sht3x_44_inst_pio.read_alert_reg('Low_Clear',  tempunits='C')
    #         sht3x_44_inst_pio.read_alert_reg('Low_Set',    tempunits='C')

    #         sht3x_44_inst_pio.write_alert_reg('High_Set',  40, 50, tempunits='C')
    #         sht3x_44_inst_pio.read_alert_reg('High_Set',   tempunits='C')
    #         sht3x_44_inst_pio.read_status_reg()


    #     dotest ("read_alert_reg", "Pass", func)


    logging.warning (f"\n\n---- Cleanup --------------------------------------------------------")

    i2c_bus_rgpio_h.pi_i2c_close()
    r_sbc.stop()

    i2c_bus_lgpio_h.pi_i2c_close()
    i2c_bus_smbus_h.pi_i2c_close()
    