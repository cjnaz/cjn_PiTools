#!/usr/bin/env python3
"""Demo/test for SHT3x

Produce / compare to golden results:
    ./SHT3x-demo.py         compare to SHT3x-golden.txt

Execute rgpio tests from remote system:
    (Only tests tagged with `rgpio_test=True` will be run)
    ./SHT3x-demo.py --host testhost    compare to SHT3x-golden-remote.txt

    Expected differences:
        The status register may show undocumented status bit(s) set (e.g., 0x0040)
        Measured temp/rh values
        cjn_PiTools.SHT3x.SHT3x handle addresses
        For the PeriodicDA tests the alignment of passing/failing fetch_data results may shift

Running from a remote host using rgpio
- The target system rgpiod must be configured to allow remote access:
    Comment out 'DAEMON_OPTS="-l"' in /etc/default/rgpiod, and restart the daemon
"""

#==========================================================
#
#  Chris Nelson, Copyright 2026
#
# 1.1 261120 - Update for Trixie, lgpio/rgpio
# 1.0 260401 - New
#
#==========================================================

__version__ =   '1.1'
TOOLNAME =      'SHT3x_demo'

import argparse
import re
import time
import lgpio as l_sbc
import rgpio

from cjnfuncs.core              import set_toolname, setuplogging, logging, set_logging_level
from cjn_PiTools.shared         import pi_i2c
from cjn_PiTools.SHT3x          import SHT3x
from cjn_PiTools.PCA9548        import PCA9548

HOST_DEF =              'localhost'
PORT_DEF =              8889

PCA9548_RESBD =         {'addr': 0x71, 'name': 'PCA9548_Res'}
PCA9548_IRRBD =         {'addr': 0x75, 'name': 'PCA9548_Irr'}
RESET_GPIO =            25
RELAY_3V3_GPIO =        21
RELAY_5V0_GPIO =        26


set_toolname(TOOLNAME)
setuplogging(ConsoleLogFormat="{module:>35}.{funcName:30} - {levelname:>8}:  {message}")
set_logging_level(logging.DEBUG)
set_logging_level(logging.DEBUG, 'cjn_PiTools.shared')
set_logging_level(logging.DEBUG, 'cjn_PiTools.PCA9548')
set_logging_level(logging.DEBUG, 'cjn_PiTools.SHT3x')


parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument('-t', '--test', default='0',
                    help="Test number to run (default 0) - 0 runs all tests")
parser.add_argument('-x', '--expand-exception', action='store_true',
                    help="Expand exceptions with trace stack for test debug")
parser.add_argument('--host', type=str, default=HOST_DEF,
                    help=f"Hostname for rgpio mode (Default <{HOST_DEF}>)")
parser.add_argument('--port', type=int, default=PORT_DEF,
                    help=f"Port number for rgpio mode (Default <{PORT_DEF}>)")
parser.add_argument('-p', '--power_cycle', action='store_true',
                    help=f"Recover from OSError: [Error 121] Remote I/O error by power cycling the 3.3V relay")
cli_args = parser.parse_args()

remote = False
if cli_args.host != HOST_DEF:
    remote = True


logging.warning (f"\n\n---- Test Init ------------------------------------------------------")

# Turn on power control relays which power devices plugged into the Board_1 I2C jacks, and un-reset the PCA9548
# For rgpio remote access these setups must be previously executed locally.
if not remote:
    chip = l_sbc.gpiochip_open(0)
    l_sbc.gpio_claim_output(chip, RELAY_3V3_GPIO, 1)
    if cli_args.power_cycle:
        l_sbc.gpio_write(chip, RELAY_3V3_GPIO, 0)
        time.sleep (2)
        l_sbc.gpio_write(chip, RELAY_3V3_GPIO, 1)
    l_sbc.gpio_claim_output(chip, RELAY_5V0_GPIO, 1)
    time.sleep(0.1)
    l_sbc.gpio_claim_output(chip, RESET_GPIO, 1)
    time.sleep(0.1)
    l_sbc.gpiochip_close(chip)

# Get i2c bus and device handles
if not remote:
    i2c_bus_smbus_h =       pi_i2c('smbus', bus_name='i2c_bus_smbus_h')
    i2c_bus_lgpio_h =       pi_i2c(l_sbc,   bus_name='i2c_bus_lgpio_h')
r_sbc =                     rgpio.sbc(host=cli_args.host, port=cli_args.port)
i2c_bus_rgpio_h =           pi_i2c(r_sbc,   bus_name='i2c_bus_rgpio_h')

# Instantiate and configure I2C bus switch
pca9548_resBd_rgpio_h =     PCA9548(PCA9548_RESBD['name']+'_rgpio', PCA9548_RESBD['addr'], i2c_bus_rgpio_h)
pca9548_resBd_rgpio_h.write_control_reg (0b110)      # Enable Channels 1 and 2 (SHT3x devices available at 0x44 and 0x45)

# Instantiate and configure SHT3x sensors
if not remote:
    sht3x_44_smbus_h =      SHT3x('sht3x44_smbus', 0x44, i2c_bus_smbus_h, do_reset=False)
    sht3x_44_lgpio_h =      SHT3x('sht3x44_lgpio', 0x44, i2c_bus_lgpio_h, do_reset=False)
sht3x_44_rgpio_h =          SHT3x('sht3x44_rgpio', 0x44, i2c_bus_rgpio_h, do_reset=False)

if not remote:
    sht3x_45_smbus_h =      SHT3x('sht3x45_smbus', 0x45, i2c_bus_smbus_h, do_reset=False)
    sht3x_45_lgpio_h =      SHT3x('sht3x45_lgpio', 0x45, i2c_bus_lgpio_h, do_reset=False)
sht3x_45_rgpio_h =          SHT3x('sht3x45_rgpio', 0x45, i2c_bus_rgpio_h, do_reset=False)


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
def check_tnum(tnum_in, include0='0', rgpio_test=False):
    global tnum
    if remote  and  rgpio_test==False:
        return False
    tnum = tnum_in
    if cli_args.test == include0  or  cli_args.test == tnum_in:  return True
    try:
        if int(cli_args.test) == int(tnum_parse.match(tnum_in).group(1)):  return True
    except:  pass
    return False


#===============================================================================================
if __name__ == '__main__':

    #-------------------------------------------------------------------------
    # Basic demo single shot temp/RH pass cases

    if check_tnum('1a'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_smbus_h.single_shot()
            logging.info (f"Single shot High_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time smbus api, default C, High, CS", "Temp & RH results", func)


    if check_tnum('1b'):
        def func():
            sht3x_44_lgpio_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_lgpio_h.single_shot()
            logging.info (f"Single shot High_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time lgpio api, default C, High, CS", "Temp & RH results", func)


    if check_tnum('1c', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_rgpio_h.single_shot()
            logging.info (f"Single shot High_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time rgpio api, default C, High, CS", "Temp & RH results", func)


    if check_tnum('1d'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_smbus_h.single_shot(repeatability='Medium')
            logging.info (f"Single shot Medium_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time smbus api, default C, Medium, CS", "Temp & RH results", func)


    if check_tnum('1e'):
        def func():
            sht3x_44_lgpio_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_lgpio_h.single_shot(repeatability='Medium')
            logging.info (f"Single shot Medium_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time lgpio api, default C, Medium, CS", "Temp & RH results", func)


    if check_tnum('1f', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_rgpio_h.single_shot(repeatability='Medium')
            logging.info (f"Single shot Medium_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time rgpio api, default C, Medium, CS", "Temp & RH results", func)


    if check_tnum('1g'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_smbus_h.single_shot(repeatability='Low')
            logging.info (f"Single shot Low_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time smbus api, default C, Low, CS", "Temp & RH results", func)


    if check_tnum('1h'):
        def func():
            sht3x_44_lgpio_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_lgpio_h.single_shot(repeatability='Low')
            logging.info (f"Single shot Low_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time lgpio api, default C, Low, CS", "Temp & RH results", func)


    if check_tnum('1i', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            trigger_time = time.time()
            values = sht3x_44_rgpio_h.single_shot(repeatability='Low')
            logging.info (f"Single shot Low_CS total execution time: {(time.time() - trigger_time)*1000:5.3f} ms")
            return values
        dotest ("single_shot & fetch_data execution time rgpio api, default C, Low, CS", "Temp & RH results", func)


    #-------------------------------------------------------------------------
    # Heater enable pass cases
    if check_tnum('2a'):
        def func():
            logging.info (f"soft_reset()        returned {sht3x_44_smbus_h.soft_reset()}")
            logging.info (f"heater_enable()     returned {sht3x_44_smbus_h.heater_enable()}")
            logging.info (f"heater_disable()    returned {sht3x_44_smbus_h.heater_disable()}")
            logging.info (f"heater_enable()     returned {sht3x_44_smbus_h.heater_enable()}")
            logging.info (f"read_status_reg()   returned 0x{sht3x_44_smbus_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"clear_status_reg()  returned {sht3x_44_smbus_h.clear_status_reg()}")
            logging.info (f"soft_reset()        returned {sht3x_44_smbus_h.soft_reset()}")
            logging.info (f"read_status_reg()   returned 0x{sht3x_44_smbus_h.read_status_reg(quiet=False):0>4x}")
        dotest ("Heater control & status register - smbus api", "None", func)


    if check_tnum('2b'):
        def func():
            logging.info (f"soft_reset()        returned {sht3x_44_lgpio_h.soft_reset()}")
            logging.info (f"heater_enable()     returned {sht3x_44_lgpio_h.heater_enable()}")
            logging.info (f"heater_disable()    returned {sht3x_44_lgpio_h.heater_disable()}")
            logging.info (f"heater_enable()     returned {sht3x_44_lgpio_h.heater_enable()}")
            logging.info (f"read_status_reg()   returned 0x{sht3x_44_lgpio_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"clear_status_reg()  returned {sht3x_44_lgpio_h.clear_status_reg()}")
            logging.info (f"soft_reset()        returned {sht3x_44_lgpio_h.soft_reset()}")
            logging.info (f"read_status_reg()   returned 0x{sht3x_44_lgpio_h.read_status_reg(quiet=False):0>4x}")
        dotest ("Heater control & status register - lgpio api", "None", func)


    if check_tnum('2c', rgpio_test=True):
        def func():
            logging.info (f"soft_reset()        returned {sht3x_44_rgpio_h.soft_reset()}")
            logging.info (f"heater_enable()     returned {sht3x_44_rgpio_h.heater_enable()}")
            logging.info (f"heater_disable()    returned {sht3x_44_rgpio_h.heater_disable()}")
            logging.info (f"heater_enable()     returned {sht3x_44_rgpio_h.heater_enable()}")
            logging.info (f"read_status_reg()   returned 0x{sht3x_44_rgpio_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"clear_status_reg()  returned {sht3x_44_rgpio_h.clear_status_reg()}")
            logging.info (f"soft_reset()        returned {sht3x_44_rgpio_h.soft_reset()}")
            logging.info (f"read_status_reg()   returned 0x{sht3x_44_rgpio_h.read_status_reg(quiet=False):0>4x}")
        dotest ("Heater control & status register - rgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Periodic DA - fetch_data() called more frequently (0.20) than periodic_DA new data rate (various)

    def measXcount(mps, meas_count, sht3x_handle):
        sht3x_handle.soft_reset()
        if mps == 'ART':
            logging.info (f"start_ART() returned {sht3x_handle.start_ART()}")
        else:
            logging.info (f"start_periodic_DA(mps={mps}) returned {sht3x_handle.start_periodic_DA(mps=mps)}")
        for _ in range (meas_count):
            logging.info ("")
            logging.info (f"read_status_reg() returned: 0x{sht3x_handle.read_status_reg(quiet=False):0>4x}")
            logging.info (f"fetch_data() returned: {sht3x_handle.fetch_data()}")
            time.sleep(0.2)

        logging.info ("End of loop")
        logging.info (f"stop_periodic_DA() returned {sht3x_handle.stop_periodic_DA()}")
        logging.info (f"read_status_reg() returned: 0x{sht3x_handle.read_status_reg(quiet=False):0>4x}")
        logging.info (f"Final1 fetch_data() returned: {sht3x_handle.fetch_data()}")
        logging.info (f"read_status_reg() returned: 0x{sht3x_handle.read_status_reg(quiet=False):0>4x}")
        logging.info (f"Final2 fetch_data() returned: {sht3x_handle.fetch_data()}")


    if check_tnum('3a'):
        dotest ("Periodic DA mps=4;    fetch_data default 'C'", "~4/5 measurements pass", measXcount, 4, 7, sht3x_44_lgpio_h)


    if check_tnum('3b'):
        dotest ("Periodic DA mps=0.5;  fetch_data default 'C'", "~1/10 measurements pass", measXcount, 0.5, 12, sht3x_44_lgpio_h)


    if check_tnum('3c'):
        dotest ("Periodic DA mps=1;    fetch_data default 'C'", "~1/5 measurements pass", measXcount, 1, 7, sht3x_44_lgpio_h)


    if check_tnum('3d'):
        dotest ("Periodic DA mps=2;    fetch_data default 'C'", "~1/3 measurements pass", measXcount, 2, 6, sht3x_44_lgpio_h)


    if check_tnum('3e'):
        dotest ("Periodic DA mps=10;   fetch_data default 'C'", "All measurements pass", measXcount, 10, 12, sht3x_44_lgpio_h)


    if check_tnum('3f'):
        dotest ("ART mode (mps=4);     fetch_data default 'C'", "~4/5 measurements pass", measXcount, 'ART', 7, sht3x_44_lgpio_h)



    #-------------------------------------------------------------------------
    # Read two sensors at diff addresses
    if check_tnum('4a'):
        def func():
            logging.info (f"sht3x_44_smbus_h soft_reset()       returned {sht3x_44_smbus_h.soft_reset()}")
            logging.info (f"sht3x_45_smbus_h soft_reset()       returned {sht3x_45_smbus_h.soft_reset()}")
            logging.info (f"sht3x_44_smbus_h clear_status_reg() returned {sht3x_44_smbus_h.clear_status_reg()}")
            logging.info (f"sht3x_45_smbus_h clear_status_reg() returned {sht3x_45_smbus_h.clear_status_reg()}")
            logging.info (f"sht3x_44_smbus_h single_shot()      returned {sht3x_44_smbus_h.single_shot()}")
            logging.info (f"sht3x_45_smbus_h single_shot()      returned {sht3x_45_smbus_h.single_shot()}")
            logging.info (f"sht3x_44_smbus_h read_status_reg()  returned 0x{sht3x_44_smbus_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"sht3x_45_smbus_h read_status_reg()  returned 0x{sht3x_45_smbus_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"sht3x_44_smbus_h soft_reset()       returned {sht3x_44_smbus_h.soft_reset()}")
            logging.info (f"sht3x_45_smbus_h soft_reset()       returned {sht3x_45_smbus_h.soft_reset()}")
        dotest ("Read two sensors at diff addresses - smbus api", "None", func)


    if check_tnum('4b'):
        def func():
            logging.info (f"sht3x_44_lgpio_h soft_reset()       returned {sht3x_44_lgpio_h.soft_reset()}")
            logging.info (f"sht3x_45_lgpio_h soft_reset()       returned {sht3x_45_lgpio_h.soft_reset()}")
            logging.info (f"sht3x_44_lgpio_h clear_status_reg() returned {sht3x_44_lgpio_h.clear_status_reg()}")
            logging.info (f"sht3x_45_lgpio_h clear_status_reg() returned {sht3x_45_lgpio_h.clear_status_reg()}")
            logging.info (f"sht3x_44_lgpio_h single_shot()      returned {sht3x_44_lgpio_h.single_shot()}")
            logging.info (f"sht3x_45_lgpio_h single_shot()      returned {sht3x_45_lgpio_h.single_shot()}")
            logging.info (f"sht3x_44_lgpio_h read_status_reg()  returned 0x{sht3x_44_lgpio_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"sht3x_45_lgpio_h read_status_reg()  returned 0x{sht3x_45_lgpio_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"sht3x_44_lgpio_h soft_reset()       returned {sht3x_44_lgpio_h.soft_reset()}")
            logging.info (f"sht3x_45_lgpio_h soft_reset()       returned {sht3x_45_lgpio_h.soft_reset()}")
        dotest ("Read two sensors at diff addresses - lgpio api", "None", func)


    if check_tnum('4c', rgpio_test=True):
        def func():
            logging.info (f"sht3x_44_rgpio_h soft_reset()       returned {sht3x_44_rgpio_h.soft_reset()}")
            logging.info (f"sht3x_45_rgpio_h soft_reset()       returned {sht3x_45_rgpio_h.soft_reset()}")
            logging.info (f"sht3x_44_rgpio_h clear_status_reg() returned {sht3x_44_rgpio_h.clear_status_reg()}")
            logging.info (f"sht3x_45_rgpio_h clear_status_reg() returned {sht3x_45_rgpio_h.clear_status_reg()}")
            logging.info (f"sht3x_44_rgpio_h single_shot()      returned {sht3x_44_rgpio_h.single_shot()}")
            logging.info (f"sht3x_45_rgpio_h single_shot()      returned {sht3x_45_rgpio_h.single_shot()}")
            logging.info (f"sht3x_44_rgpio_h read_status_reg()  returned 0x{sht3x_44_rgpio_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"sht3x_45_rgpio_h read_status_reg()  returned 0x{sht3x_45_rgpio_h.read_status_reg(quiet=False):0>4x}")
            logging.info (f"sht3x_44_rgpio_h soft_reset()       returned {sht3x_44_rgpio_h.soft_reset()}")
            logging.info (f"sht3x_45_rgpio_h soft_reset()       returned {sht3x_45_rgpio_h.soft_reset()}")
        dotest ("Read two sensors at diff addresses - rgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Alert registers
    if check_tnum('5a'):
        def func():
            logging.info ("\n\nWrite alert registers")
            logging.info (f"clear_status_reg()                  returned {sht3x_44_lgpio_h.clear_status_reg()}")
            logging.info (f"write_alert_reg('High_Set'...)      returned {sht3x_44_lgpio_h.write_alert_reg('High_Set',  100, 80)}")
            logging.info (f"write_alert_reg('High_Clear'...)    returned {sht3x_44_lgpio_h.write_alert_reg('High_Clear', 90, 70)}")
            logging.info (f"write_alert_reg('Low_Clear'...)     returned {sht3x_44_lgpio_h.write_alert_reg('Low_Clear',  50, 65)}")
            logging.info (f"write_alert_reg('Low_Set'...)       returned {sht3x_44_lgpio_h.write_alert_reg('Low_Set',    40, 60)}")

            logging.info ("\n\nRead alert registers")
            logging.info (f"read_alert_reg('High_Set'...)       returned {sht3x_44_lgpio_h.read_alert_reg('High_Set')}")
            logging.info (f"read_alert_reg('High_Clear'...)     returned {sht3x_44_lgpio_h.read_alert_reg('High_Clear')}")
            logging.info (f"read_alert_reg('Low_Clear'...)      returned {sht3x_44_lgpio_h.read_alert_reg('Low_Clear')}")
            logging.info (f"read_alert_reg('Low_Set'...)        returned {sht3x_44_lgpio_h.read_alert_reg('Low_Set')}")
            logging.info (f"read_status_reg()                   returned {sht3x_44_lgpio_h.read_status_reg()}")

            logging.info ("\n\nStart DA to cause low alerts")
            logging.info (f"start_periodic_DA()                 returned {sht3x_44_lgpio_h.start_periodic_DA(mps=10)}")
            time.sleep (0.2)
            logging.info (f"read_status_reg()                   returned {sht3x_44_lgpio_h.read_status_reg()}")
            logging.info (f"stop_periodic_DA()                  returned {sht3x_44_lgpio_h.stop_periodic_DA()}")
            logging.info (f"read_status_reg()                   returned {sht3x_44_lgpio_h.read_status_reg()}")

            logging.info ("\n\nDo clear status reg")
            logging.info (f"clear_status_reg()                  returned {sht3x_44_lgpio_h.clear_status_reg()}")
            logging.info (f"read_status_reg()                   returned {sht3x_44_lgpio_h.read_status_reg()}")

            logging.info ("\n\nDo fetch data")
            logging.info (f"fetch_data()                  returned {sht3x_44_lgpio_h.fetch_data()}")
            logging.info (f"read_status_reg()                   returned {sht3x_44_lgpio_h.read_status_reg()}")

            logging.info ("\n\nSoft reset then Read alert registers")
            logging.info (f"soft_reset()                        returned {sht3x_44_lgpio_h.soft_reset()}")
            logging.info (f"read_alert_reg('High_Set'...)       returned {sht3x_44_lgpio_h.read_alert_reg('High_Set')}")
            logging.info (f"read_alert_reg('High_Clear'...)     returned {sht3x_44_lgpio_h.read_alert_reg('High_Clear')}")
            logging.info (f"read_alert_reg('Low_Clear'...)      returned {sht3x_44_lgpio_h.read_alert_reg('Low_Clear')}")
            logging.info (f"read_alert_reg('Low_Set'...)        returned {sht3x_44_lgpio_h.read_alert_reg('Low_Set')}")
            logging.info (f"read_status_reg()                   returned {sht3x_44_lgpio_h.read_status_reg()}")
        dotest ("Set alert registers, cause low temp & rh alerts", "None", func)


    #-------------------------------------------------------------------------
    # Error cases - smbus api
    if check_tnum('13a'):
        def func():
            sht3x_40_inst_xx =     SHT3x('sht3x40', 0x40, i2c_bus_smbus_h)
        dotest ("Bad sensor address", "ValueError: <sht3x40> SHT3x device address must be 0x44 or 0x45.  Received <0x40>", func)


    if check_tnum('13b'):
        def func():
            pca9548_resBd_rgpio_h.write_control_reg ('7')         # No SHT3x connected at address 0x44
            return sht3x_44_smbus_h.soft_reset()
        dotest ("Attempt soft_reset() with inaccessible device - smbus api", "-256 (I2C_ERROR)", func)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_resBd_rgpio_h.write_control_reg (0b110)           # Reenable Channels 1 and 2 (SHT3x devices available at 0x44 and 0x45)


    if check_tnum('13c'):
        def func():
            pca9548_resBd_rgpio_h.write_control_reg ('7')
            return sht3x_44_smbus_h.fetch_data(send_fetch=False)
        dotest ("Attempt fetch_data() with inaccessible device - smbus api", "(-256, -256) (I2C_ERROR)", func)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_resBd_rgpio_h.write_control_reg (0b110)


    if check_tnum('13d'):
        def func():
            return sht3x_44_smbus_h.single_shot(repeatability="NOTA")
        dotest ("Attempt fetch_data() with invalid repeatability - smbus api",
                "ValueError: <sht3x44_smbus> Invalid Single Shot mode selection - received repeatability <NOTA>", func)


    if check_tnum('13e'):
        def func():
            return sht3x_44_smbus_h.start_periodic_DA(repeatability="NOTA", mps='16')
        dotest ("Attempt start_periodic_DA() with invalid repeatability & mps - smbus api",
                "ValueError: <sht3x44_smbus> Invalid Periodic Data Acquisition mode selection - received repeatability <NOTA>, mps: <16>", func)


    if check_tnum('13f'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            sht3x_44_smbus_h.start_periodic_DA()
            temp, rh = sht3x_44_smbus_h.fetch_data(force_CRC_fail=True)
            sht3x_44_smbus_h.stop_periodic_DA()
            return temp, rh
        dotest ("fetch_data() CRC fail - smbus api", "(-255, -255)", func)


    if check_tnum('13g'):
        def func():
            return sht3x_44_smbus_h.read_status_reg(force_CRC_fail=True)
        dotest ("read_status_reg() CRC fail - smbus api", "-255", func)


    if check_tnum('13h'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            return sht3x_44_smbus_h.single_shot(reading_wait=0.0001)
        dotest ("Single Shot, C, High, 0.1ms - measurement busy - smbus api", "(-256, -256) (I2C_ERROR)", func)
        time.sleep (0.02)   # Let the measurement complete


    if check_tnum('13i'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            return sht3x_44_smbus_h.single_shot(reading_wait=-2)
        dotest ("Single Shot invalid reading_wait - smbus api",
                "ValueError: <sht3x44_smbus> Invalid reading_wait value - expecting -1 or >= 0.0 - received <-2>", func)


    if check_tnum('13j'):
        def func():
            sht3x_44_smbus_h.soft_reset()
            return sht3x_44_smbus_h.single_shot(reading_wait=['hello'])
        dotest ("Single Shot invalid reading_wait - smbus api",
                "ValueError: <sht3x44_smbus> Invalid reading_wait value - expecting -1 or >= 0.0 - received <['hello']>", func)



    #-------------------------------------------------------------------------
    # Error cases - rgpio api
    if check_tnum('14a', rgpio_test=True):
        def func():
            sht3x_40_inst_xx =     SHT3x('sht3x40', 0x40, i2c_bus_rgpio_h)
        dotest ("Bad sensor address", "ValueError: <sht3x40> SHT3x device address must be 0x44 or 0x45.  Received <0x40>", func)


    if check_tnum('14b', rgpio_test=True):
        def func():
            pca9548_resBd_rgpio_h.write_control_reg ('7')         # No SHT3x connected at address 0x44
            return sht3x_44_rgpio_h.soft_reset()
        dotest ("Attempt soft_reset() with inaccessible device - rgpio api", "-256 (I2C_ERROR)", func)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_resBd_rgpio_h.write_control_reg (0b110)           # Reenable Channels 1 and 2 (SHT3x devices available at 0x44 and 0x45)


    if check_tnum('14c', rgpio_test=True):
        def func():
            pca9548_resBd_rgpio_h.write_control_reg ('7')
            return sht3x_44_rgpio_h.fetch_data(send_fetch=False)
        dotest ("Attempt fetch_data() with inaccessible device - rgpio api", "(-256, -256) (I2C_ERROR)", func)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_resBd_rgpio_h.write_control_reg (0b110)


    if check_tnum('14d', rgpio_test=True):
        def func():
            return sht3x_44_rgpio_h.single_shot(repeatability="NOTA")
        dotest ("Attempt fetch_data() with invalid repeatability - rgpio api",
                "ValueError: <sht3x44_rgpio> Invalid Single Shot mode selection - received repeatability <NOTA>", func)


    if check_tnum('14e', rgpio_test=True):
        def func():
            return sht3x_44_rgpio_h.start_periodic_DA(repeatability="NOTA", mps='16')
        dotest ("Attempt start_periodic_DA() with invalid repeatability & mps - rgpio api",
                "ValueError: <sht3x44_rgpio> Invalid Periodic Data Acquisition mode selection - received repeatability <NOTA>, mps: <16>", func)


    if check_tnum('14f', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            sht3x_44_rgpio_h.start_periodic_DA()
            temp, rh = sht3x_44_rgpio_h.fetch_data(force_CRC_fail=True)
            sht3x_44_rgpio_h.stop_periodic_DA()
            return temp, rh
        dotest ("fetch_data() CRC fail - rgpio api", "(-255, -255)", func)


    if check_tnum('14g', rgpio_test=True):
        def func():
            return sht3x_44_rgpio_h.read_status_reg(force_CRC_fail=True)
        dotest ("read_status_reg() CRC fail - rgpio api", "-255", func)


    if check_tnum('14h', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            return sht3x_44_rgpio_h.single_shot(reading_wait=0.0001)
        dotest ("Single Shot, C, High, 0.1ms - measurement busy - rgpio api", "(-256, -256) (I2C_ERROR)", func)
        time.sleep (0.02)   # Let the measurement complete


    if check_tnum('14i', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            return sht3x_44_rgpio_h.single_shot(reading_wait=-2)
        dotest ("Single Shot invalid reading_wait - rgpio api",
                "ValueError: <sht3x44_rgpio> Invalid reading_wait value - expecting -1 or >= 0.0 - received <-2>", func)


    if check_tnum('14j', rgpio_test=True):
        def func():
            sht3x_44_rgpio_h.soft_reset()
            return sht3x_44_rgpio_h.single_shot(reading_wait=['hello'])
        dotest ("Single Shot invalid reading_wait - rgpio api",
                "ValueError: <sht3x44_rgpio> Invalid reading_wait value - expecting -1 or >= 0.0 - received <['hello']>", func)


    #-------------------------------------------------------------------------
    # NOTE:  A CRC error on the write data to the alert registers causes a stuck I2C bus error, requiring 
    # a power cycle to recover.
    if check_tnum('15', include0=False):
        def func():
            sht3x_44_smbus_h.soft_reset()
            value = sht3x_44_smbus_h.write_alert_reg('High_Clear', 10, 20, force_CRC_fail=True)
            sht3x_44_smbus_h.read_status_reg()
            return value
        dotest ("write_alert_reg with bad CRC - smbus api", "-256 (I2C_ERROR)", func)


    #-------------------------------------------------------------------------
    # Development/testing/debug
    if check_tnum('50', include0=False):
        logging.info ("Test 50 setup")
        remote_sbc = rgpio.sbc('testhost.cjn.lan')
        remote_i2c_bus_h =     pi_i2c(remote_sbc)
        remote_sht3x_44 =     SHT3x('sht3x44', 0x44, remote_i2c_bus_h)
        remote_sht3x_45 =     SHT3x('sht3x45', 0x45, remote_i2c_bus_h)

        def func():
            remote_sht3x_44.soft_reset()
            return remote_sht3x_44.single_shot()

        dotest ("Single Shot rgpio api remote (run from testhost2), default C, High, 16ms", "Pass", func)

        remote_i2c_bus_h.pi_i2c_close()
        remote_sbc.stop()

        exit()


    if check_tnum('51', include0=False):
        def func():
            pass
        dotest ("SHT3x on Irr board I2C1 (PCA9548 ch0)", "Pass", func)


    if check_tnum('52', include0=False):
        logging.info ("Test 52 setup")
        remote_sbc = rgpio.sbc('testhost.cjn.lan')
        remote_i2c_bus_h =     pi_i2c(remote_sbc)
        remote_sht3x_44 =     SHT3x('sht3x44', 0x44, remote_i2c_bus_h)
        remote_sht3x_45 =     SHT3x('sht3x45', 0x45, remote_i2c_bus_h)

        def func():
            remote_sht3x_44.soft_reset()
            remote_sht3x_44.read_alert_reg('High_Set',   tempunits='C')
            remote_sht3x_44.read_alert_reg('High_Set')
            remote_sht3x_44.read_alert_reg('High_Clear', tempunits='C')
            remote_sht3x_44.read_alert_reg('Low_Clear',  tempunits='C')
            remote_sht3x_44.read_alert_reg('Low_Set',    tempunits='C')

            remote_sht3x_44.write_alert_reg('High_Set',  40, 50, tempunits='C')
            remote_sht3x_44.read_alert_reg('High_Set',   tempunits='C')
            remote_sht3x_44.read_status_reg()
        dotest ("read_alert_reg", "Pass", func)

        remote_i2c_bus_h.pi_i2c_close()
        remote_sbc.stop()

        exit()


    logging.warning (f"\n\n---- Cleanup --------------------------------------------------------")

    i2c_bus_rgpio_h.pi_i2c_close()
    r_sbc.stop()

    if not remote:
        i2c_bus_lgpio_h.pi_i2c_close()
        i2c_bus_smbus_h.pi_i2c_close()
