#!/usr/bin/env python3
"""Demo/test for HTU21D

Produce / compare to golden results:
    ./HTU21D-demo.py        compare to HTU21D-golden.txt

    Expected differences:
        Measured raw byte codes, temperatures and RHs
        Measurement times in tests 1 and 6
        Object memory address in test 13g
"""

#==========================================================
#
#  Chris Nelson, Copyright 2026
#
# 1.1 261121 - Update for Trixie, lgpio/rgpio
# 1.0 260401 - New
#
#==========================================================

__version__ =   '1.1'
TOOLNAME =      'HTU21D_demo'

import argparse
import re
import time
import lgpio as l_sbc
import rgpio

from cjnfuncs.core              import set_toolname, setuplogging, logging, set_logging_level

from cjn_PiTools.shared         import pi_i2c, I2C_ERROR
from cjn_PiTools.HTU21D         import HTU21D
from cjn_PiTools.PCA9548        import PCA9548


PCA9548_RESBD =     {'addr': 0x71, 'name': 'PCA9548_Res'}
HTU21D_IO_CH =      '6'
RESET_GPIO =        25
RELAY_3V3_GPIO =    21
RELAY_5V0_GPIO =    26


set_toolname(TOOLNAME)
setuplogging(ConsoleLogFormat="{module:>35}.{funcName:30} - {levelname:>8}:  {message}")
set_logging_level(logging.DEBUG)
set_logging_level(logging.DEBUG, 'cjn_PiTools.shared')
set_logging_level(logging.DEBUG, 'cjn_PiTools.PCA9548')
set_logging_level(logging.DEBUG, 'cjn_PiTools.HTU21D')


parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument('-t', '--test', default='0',
                    help="Test number to run (default 0) - 0 runs all tests")
parser.add_argument('-x', '--expand-exception', action='store_true',
                    help="Expand exceptions with trace stack for test debug")
cli_args = parser.parse_args()


logging.warning (f"\n\n---- Test Init ------------------------------------------------------")

# Turn on power control relays which power devices plugged into the Board_1 I2C jacks, and deassert PCA9548 reset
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

# Instantiate and configure I2C bus switch
pca9548_resBd_lgpio_h =     PCA9548(PCA9548_RESBD['name'], PCA9548_RESBD['addr'], i2c_bus_lgpio_h)
pca9548_resBd_lgpio_h.write_control_reg (HTU21D_IO_CH)

# Instantiate HTU21D handles
htu21d_smbus_h  =           HTU21D('HTU21D_smbus', i2c_bus_smbus_h)
htu21d_lgpio_h  =           HTU21D('HTU21D_lgpio', i2c_bus_lgpio_h)
htu21d_rgpio_h  =           HTU21D('HTU21D_rgpio', i2c_bus_rgpio_h)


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
    # Basic demo read temp/RH pass cases
    if check_tnum('1a'):
        def func():
            htu21d_smbus_h.soft_reset()         # Included in all tests to avoid impact of any prior test settings
            htu21d_smbus_h.read_user_reg()
            htu21d_smbus_h.write_user_reg()     # No changes
            trigger_time = time.time()
            temp = htu21d_smbus_h.read_temperature()
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_smbus_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return temp
        dotest ("Hold mode read temp & RH data smbus api, default C", "24.858002929687494", func)


    if check_tnum('1b'):
        def func():
            htu21d_lgpio_h.soft_reset()
            htu21d_lgpio_h.read_user_reg()
            htu21d_lgpio_h.write_user_reg()
            trigger_time = time.time()
            temp = htu21d_lgpio_h.read_temperature(tempunits='f')
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_lgpio_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return temp
        dotest ("Hold mode read temp & RH data lgpio api, tempunits F", "76.57065869140624", func)


    if check_tnum('1c'):
        def func():
            htu21d_rgpio_h.soft_reset()
            htu21d_rgpio_h.read_user_reg()
            htu21d_rgpio_h.write_user_reg()
            trigger_time = time.time()
            temp = htu21d_rgpio_h.read_temperature(tempunits='f')
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_rgpio_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return temp
        dotest ("Hold mode read temp & RH data rgpio api, tempunits F", "76.57065869140624", func)


    def get_temprh_no_hold(htu21d_inst_api):
        TEMP_LOOP_SLEEP =   0.010
        RH_LOOP_SLEEP =     0.006

        htu21d_inst_api.soft_reset()
        htu21d_inst_api.trigger_temperature_nohold()
        for xx in range (10):
            temp = htu21d_inst_api.fetch_temperature(tempunits='F')
            if temp != I2C_ERROR:
                logging.info (f"Temperature measure estimated execution time: {xx * TEMP_LOOP_SLEEP*1000:5.3f} ms")
                break
            time.sleep (TEMP_LOOP_SLEEP)
        
        htu21d_inst_api.trigger_RH_nohold()
        for xx in range (10):
            RH = htu21d_inst_api.fetch_RH()
            if RH != I2C_ERROR:
                logging.info (f"RH measure estimated execution time: {xx * RH_LOOP_SLEEP*1000:5.3f} ms")
                break
            time.sleep (RH_LOOP_SLEEP)

        return temp


    if check_tnum('1d'):
        dotest ("No Hold mode read temp & RH data smbus api, tempunits F", "76.57065869140624", get_temprh_no_hold, htu21d_smbus_h)


    if check_tnum('1e'):
        dotest ("No Hold mode read temp & RH data lgpio api, tempunits F", "76.57065869140624", get_temprh_no_hold, htu21d_lgpio_h)


    if check_tnum('1f'):
        dotest ("No Hold mode read temp & RH data rgpio api, tempunits F", "76.57065869140624", get_temprh_no_hold, htu21d_rgpio_h)


    if check_tnum('1g'):
        def func():
            xx = HTU21D('HTU21D_with_dummy_read', i2c_bus_smbus_h, dummy_read_user_reg=True)
            trigger_time = time.time()
            temp = xx.read_temperature()
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return temp
        dotest ("Instantiate with dummy_read_user_reg=True",
                "24.20377197265625",
                func)


    #-------------------------------------------------------------------------
    # User register pass cases
    if check_tnum('2a'):
        def func():
            htu21d_lgpio_h.soft_reset()
            user_reg = htu21d_lgpio_h.read_user_reg()
            return user_reg
        dotest ("read user register default (after soft_reset) lgpio api", "2", func)


    if check_tnum('2b'):
        def func():
            htu21d_lgpio_h.soft_reset()

            logging.info ("\nSet resolution=0b01 8/12 - user reg: 0b00000011")
            htu21d_lgpio_h.write_user_reg(resolution=0b01)
            logging.info (f"user reg: 0b{htu21d_lgpio_h.read_user_reg():0>8b}")

            logging.info ("\nSet resolution=0b10 10/13, heater_enable=1 - user reg: 0b10000110")
            htu21d_lgpio_h.write_user_reg(resolution=0b10, heater_enable=1)
            logging.info (f"user reg: 0b{htu21d_lgpio_h.read_user_reg():0>8b}")

            logging.info ("\nNo args, no changes - user reg: 0b10000110")
            htu21d_lgpio_h.write_user_reg()
            logging.info (f"user reg: 0b{htu21d_lgpio_h.read_user_reg():0>8b}")

            logging.info ("\nSet resolution=0b11 11/11, heater_enable=0, OTP_reload_disable=0 - user reg: 0b10000001")
            htu21d_lgpio_h.write_user_reg(resolution=0b11, heater_enable=0, OTP_reload_disable=0)
            logging.info (f"user reg: 0b{htu21d_lgpio_h.read_user_reg():0>8b}")

            logging.info ("\nSet heater_enable=1, OTP_reload_disable=0 - user reg: 0b10000101")
            htu21d_lgpio_h.write_user_reg(heater_enable=1, OTP_reload_disable=0)
            logging.info (f"user reg: 0b{htu21d_lgpio_h.read_user_reg():0>8b}")

            logging.info ("\nsoft_reset()  12/14 - user reg: 0b00000010")
            htu21d_lgpio_h.soft_reset()
            logging.info (f"user reg: 0b{htu21d_lgpio_h.read_user_reg():0>8b}")
        dotest ("write user register with various settings - lgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Return values = 0
    if check_tnum('3'):
        def func():
            logging.info (f"soft_reset() returned:                  {htu21d_lgpio_h.soft_reset()}")
            logging.info (f"write_user_reg() returned:              {htu21d_lgpio_h.write_user_reg()}")
            logging.info (f"trigger_temperature_nohold() returned:  {htu21d_lgpio_h.trigger_temperature_nohold()}")
            htu21d_lgpio_h.soft_reset()     # I2C_ERROR without this
            logging.info (f"trigger_RH_nohold() returned:           {htu21d_lgpio_h.trigger_RH_nohold()}")
            htu21d_lgpio_h.soft_reset()
        dotest ("Check return values = 0, lgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Heater control
    if check_tnum('4a'):
        def func():
            logging.info (f"soft_reset() returned:                  {htu21d_lgpio_h.soft_reset()}")
            logging.info (f"read_temperature() returned:            {htu21d_lgpio_h.read_temperature():5.3f}")

            logging.info ("Enable heater")
            htu21d_lgpio_h.write_user_reg(heater_enable=1)

            for xx in range (10):
                time.sleep(0.5)
                logging.info (f"read_temperature() <{xx}>:              {htu21d_lgpio_h.read_temperature('c'):5.3f}")

            logging.info ("Disable heater")
            htu21d_lgpio_h.write_user_reg(heater_enable=0)

            for xx in range (10):
                time.sleep(0.5)
                logging.info (f"read_temperature() <{xx}>:              {htu21d_lgpio_h.read_temperature('c'):5.3f}")
        dotest ("Demo heater on/off effect", "None", func)


    if check_tnum('4b'):
        def func():
            htu21d_lgpio_h.soft_reset()
            htu21d_lgpio_h.read_user_reg()
            htu21d_lgpio_h.write_user_reg(heater_enable=1)
            htu21d_lgpio_h.read_user_reg()
            htu21d_lgpio_h.soft_reset()
            htu21d_lgpio_h.read_user_reg()
        dotest ("Heater enable is actually cleared by soft_reset(), lgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Trigger no-hold operation causes all other operations to fail until conversion complete
    if check_tnum('5a'):
        def func():
            logging.info (f"soft_reset() returned:                  {htu21d_lgpio_h.soft_reset()}")
            logging.info (f"trigger_temperature_nohold() returned:  {htu21d_lgpio_h.trigger_temperature_nohold()}")

            logging.info ("\nAll operation fails during triggered conversion")
            logging.info (f"read_user_reg() returned:               {htu21d_lgpio_h.read_user_reg()}")
            logging.info (f"write_user_reg() returned:              {htu21d_lgpio_h.write_user_reg()}")
            logging.info (f"trigger_temperature_nohold() returned:  {htu21d_lgpio_h.trigger_temperature_nohold()}")
            logging.info (f"trigger_RH_nohold() returned:           {htu21d_lgpio_h.trigger_RH_nohold()}")
            logging.info (f"read_temperature() returned:            {htu21d_lgpio_h.read_temperature()}")

            logging.info ("\nDelay for conversion completion - new trigger accepted")
            time.sleep (0.05)
            logging.info (f"trigger_temperature_nohold() returned:  {htu21d_lgpio_h.trigger_temperature_nohold()}")

            logging.info ("\nsoft_reset cancels conversion")
            logging.info (f"soft_reset() returned:                  {htu21d_lgpio_h.soft_reset()}")
            logging.info (f"read_temperature() returned:            {htu21d_lgpio_h.read_temperature()}")
            # logging.info (f"fetch_temperature() returned:           {htu21d_inst_lgpio.fetch_temperature()}")
        dotest ("Trigger no-hold operation causes all other operations to fail until conversion complete, lgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Check execution times at various resolutions
    if check_tnum('6a'):
        def func():
            htu21d_lgpio_h.soft_reset()
            trigger_time = time.time()
            htu21d_lgpio_h.read_temperature()
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_lgpio_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
        dotest ("Resolution code 0b00 - Temp 14 bits, RH 12 bits", "None", func)


    if check_tnum('6b'):
        def func():
            htu21d_lgpio_h.soft_reset()
            htu21d_lgpio_h.write_user_reg(resolution=0b01)
            trigger_time = time.time()
            htu21d_lgpio_h.read_temperature()
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_lgpio_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
        dotest ("Resolution code 0b01 - Temp 12 bits, RH 8 bits", "None", func)


    if check_tnum('6c'):
        def func():
            htu21d_lgpio_h.soft_reset()
            htu21d_lgpio_h.write_user_reg(resolution=0b10)
            trigger_time = time.time()
            htu21d_lgpio_h.read_temperature()
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_lgpio_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
        dotest ("Resolution code 0b10 - Temp 13 bits, RH 10 bits", "None", func)


    if check_tnum('6d'):
        def func():
            htu21d_lgpio_h.soft_reset()
            htu21d_lgpio_h.write_user_reg(resolution=0b11)
            trigger_time = time.time()
            htu21d_lgpio_h.read_temperature()
            logging.info (f"Temperature measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            trigger_time = time.time()
            htu21d_lgpio_h.read_RH()
            logging.info (f"RH measure total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
        dotest ("Resolution code 0b11 - Temp 11 bits, RH 11 bits", "None", func)


    #-------------------------------------------------------------------------
    # Error cases
    if check_tnum('13a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_resBd_lgpio_h.write_control_reg('5')
        def func():
            logging.info (f"soft_reset() returned:                  {htu21d_lgpio_h.soft_reset()}\n")
            logging.info (f"trigger_temperature_nohold() returned:  {htu21d_lgpio_h.trigger_temperature_nohold()}\n")
            logging.info (f"read_user_reg() returned:               {htu21d_lgpio_h.read_user_reg()}\n")
            logging.info (f"write_user_reg() returned:              {htu21d_lgpio_h.write_user_reg()}\n")
            logging.info (f"trigger_temperature_nohold() returned:  {htu21d_lgpio_h.trigger_temperature_nohold()}\n")
            logging.info (f"trigger_RH_nohold() returned:           {htu21d_lgpio_h.trigger_RH_nohold()}\n")
            logging.info (f"read_temperature() returned:            {htu21d_lgpio_h.read_temperature()}\n")
            logging.info (f"read_RH() returned:                     {htu21d_lgpio_h.read_RH()}\n")
            logging.info (f"fetch_temperature() returned:           {htu21d_lgpio_h.fetch_temperature()}\n")
            logging.info (f"fetch_RH() returned:                    {htu21d_lgpio_h.fetch_RH()}\n")
        dotest ("Device not accessible - all APIs return I2C_ERROR", "None", func)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_resBd_lgpio_h.write_control_reg(HTU21D_IO_CH)


    if check_tnum('13b'):
        dotest ("write_user_reg invalid resolution", "ValueError: <HTU21D_lgpio> resolution value must be in range 0 to 3 - received <7>",
                htu21d_lgpio_h.write_user_reg, resolution=0b111)


    if check_tnum('13c'):
        dotest ("write_user_reg invalid resolution", "ValueError: <HTU21D_lgpio> resolution value must be in range 0 to 3 - received <[3]>",
                htu21d_lgpio_h.write_user_reg, resolution=[0b11])


    if check_tnum('13d'):
        dotest ("write_user_reg invalid heater enable", "ValueError: <HTU21D_lgpio> heater_enable value must be in range 0 or 1 - received <a>",
                htu21d_lgpio_h.write_user_reg, heater_enable='a')


    if check_tnum('13e'):
        dotest ("write_user_reg invalid OTP reload disable", "ValueError: <HTU21D_lgpio> OTP_reload_disable value must be in range 0 or 1 - received <-1>",
                htu21d_lgpio_h.write_user_reg, OTP_reload_disable=-1)


    if check_tnum('13f'):
        dotest ("read_temperature with invalid tempunits", "ValueError: <HTU21D_lgpio> tempunits must be 'C', 'F', or 'K' - received <q>",
                htu21d_lgpio_h.read_temperature, tempunits='q')


    if check_tnum('13g'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_resBd_lgpio_h.write_control_reg('5')
        dotest ("Instantiate unavailable sensor", "RuntimeError: <Unavailable> soft_reset during instantiation failed",
                HTU21D, 'Unavailable', i2c_bus_lgpio_h)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_resBd_lgpio_h.write_control_reg(HTU21D_IO_CH)



    # #-------------------------------------------------------------------------
    # # Development/testing/debug
    # if check_tnum('50', include0=False):

    #     logging.info ("Test 50 setup")
    #     remote_pio = lgpio.pi('testhost.cjn.lan')
    #     pio_i2c_bus_handle =     pi_i2c(remote_pio)
    #     sht3x_44_inst_pio =     SHT3x('sht3x44', 0x44, pio_i2c_bus_handle)
    #     sht3x_45_inst_pio =     SHT3x('sht3x45', 0x45, pio_i2c_bus_handle)


    #     def func():
    #         sht3x_44_inst_pio.soft_reset()
    #         return sht3x_44_inst_pio.single_shot()

    #     dotest ("Single Shot lgpio api remote (run from testhost2), default F, High, 16ms", "Pass", func)

    #     pio_i2c_bus_handle.close()
    #     remote_pio.stop()

    #     exit()



    logging.warning (f"\n\n---- Cleanup --------------------------------------------------------")

    i2c_bus_rgpio_h.pi_i2c_close()
    r_sbc.stop()

    i2c_bus_lgpio_h.pi_i2c_close()
    i2c_bus_smbus_h.pi_i2c_close()
