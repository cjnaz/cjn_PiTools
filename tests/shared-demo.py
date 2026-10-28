#!/usr/bin/env python3
"""Demo/test for shared

Produce / compare to golden results:
    ./shared-demo.py        compare to shared-golden.txt

    Expected differences:
        None

Running from a remote host using rgpio
- Restrict to tests that run the rgpio api
- lgpio and GPIO api calls will fail
- Turing on the V3_3 and V5_0 relays, etc, must be previously executed locally
"""

#==========================================================
#
#  Chris Nelson, Copyright 2026
#
# 1.1 261024 - Update for Trixie, lgpio/rgpio
# 1.0 260401 - New
#
#==========================================================

__version__ =   '1.1'
TOOLNAME =      'shared_demo'

import argparse
import re
import lgpio as l_sbc
import rgpio
import time

from cjnfuncs.core              import set_toolname, setuplogging, logging, set_logging_level

from cjn_PiTools.shared         import pi_i2c, CtoF, FtoC, CtoK, KtoC, calculate_dew_point

HOST_DEF =              'localhost'
PORT_DEF =              8889

PCA9548_RESBD = {'addr': 0x71, 'name': 'PCA9548_Res'}
PCA9548_IRRBD = {'addr': 0x75, 'name': 'PCA9548_Irr'}
RESET_GPIO =            25
RELAY_3V3_GPIO =        21
RELAY_5V0_GPIO =        26


set_toolname(TOOLNAME)
setuplogging(ConsoleLogFormat="{module:>35}.{funcName:30} - {levelname:>8}:  {message}")
set_logging_level(logging.DEBUG)
set_logging_level(logging.DEBUG, 'cjn_PiTools.shared')


parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument('-t', '--test', default='0',
                    help="Test number to run (default 0) - 0 runs all tests")
parser.add_argument('-x', '--expand-exception', action='store_true',
                    help="Expand exceptions with trace stack for test debug")
parser.add_argument('--host', type=str, default=HOST_DEF,
                    help=f"Hostname for rgpio mode (Default <{HOST_DEF}>)")
parser.add_argument('--port', type=int, default=PORT_DEF,
                    help=f"Port number for rgpio mode (Default <{PORT_DEF}>)")
cli_args = parser.parse_args()


logging.warning (f"\n\n---- Test Init ------------------------------------------------------")

# Turn on power control relays which power devices plugged into the Board_1 I2C jacks, and un-reset the PCA9548
# For rgpio remote access these setups must be previously executed locally.
if cli_args.host == HOST_DEF:
    chip = l_sbc.gpiochip_open(0)
    l_sbc.gpio_claim_output(chip, RELAY_3V3_GPIO, 1)
    l_sbc.gpio_claim_output(chip, RELAY_5V0_GPIO, 1)
    time.sleep(0.1)
    l_sbc.gpio_claim_output(chip, RESET_GPIO, 1)
    time.sleep(0.1)
    l_sbc.gpiochip_close(chip)

# Get i2c bus and device handles
if cli_args.host == HOST_DEF:
    i2c_bus_smbus_h =       pi_i2c('smbus', bus_name='i2c_bus_smbus_h')
    i2c_bus_lgpio_h =       pi_i2c(l_sbc,   bus_name='i2c_bus_lgpio_h')
r_sbc =                     rgpio.sbc(host=cli_args.host, port=cli_args.port)
i2c_bus_rgpio_h =           pi_i2c(r_sbc,   bus_name='i2c_bus_rgpio_h')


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
    # Tests for i2c_write_device - i2c_bus_handle_smbus
    if check_tnum('1a'):
        dotest ("i2c_write_device write 1 byte - smbus api", "1",
                i2c_bus_smbus_h.i2c_write_device, PCA9548_RESBD['addr'], [0x55])


    if check_tnum('1b'):
        dotest ("i2c_write_device empty bytes_list - smbus api", "ValueError: i2c_write_device <i2c_bus_handle_smbus> write bus <1> addr <0x71> data <[ ]> ERROR:  Illegal bytes_list received",
                i2c_bus_smbus_h.i2c_write_device, PCA9548_RESBD['addr'], [])


    if check_tnum('1c'):
        dotest ("i2c_write_device invalid bytes_list - smbus api", "TypeError: 'str' object cannot be interpreted as an integer",
                i2c_bus_smbus_h.i2c_write_device, PCA9548_RESBD['addr'], ['help'])


    if check_tnum('1d'):
        def func():
            i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
            xx = i2c_bus_smbus_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x55])
            return xx
        dotest ("i2c_write_device target inaccessible - smbus api", "OSError: [Errno 5] Input/output error", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_device - i2c_bus_handle_lgpio
    if check_tnum('2a'):
        dotest ("i2c_write_device write 1 byte - lgpio api", "1",
                i2c_bus_lgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [0x55])


    if check_tnum('2b'):
        dotest ("i2c_write_device empty bytes_list - lgpio api", "ValueError: i2c_write_device <i2c_bus_handle_lgpio> write bus <1> addr <0x71> data <[ ]> ERROR:  Illegal bytes_list received",
                i2c_bus_lgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [])


    if check_tnum('2c'):
        dotest ("i2c_write_device invalid bytes_list - lgpio api", "TypeError: 'str' object cannot be interpreted as an integer",
                i2c_bus_lgpio_h.i2c_write_device, PCA9548_RESBD['addr'], ['help'])


    if check_tnum('2d'):
        def func():
            i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
            xx = i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x55])
            return xx
        dotest ("i2c_write_device target inaccessible - lgpio api", "error: 'i2c write failed'", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_device - i2c_bus_handle_rgpio
    if check_tnum('3a'):
        dotest ("i2c_write_device write 1 byte - rgpio api", "1",
                i2c_bus_rgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [0x55])


    if check_tnum('3b'):
        dotest ("i2c_write_device empty bytes_list - rgpio api", "ValueError: i2c_write_device <i2c_bus_handle_rgpio> write bus <1> addr <0x71> data <[ ]> ERROR:  Illegal bytes_list received",
                i2c_bus_rgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [])


    if check_tnum('3c'):
        dotest ("i2c_write_device invalid bytes_list - rgpio api", "TypeError: 'str' object cannot be interpreted as an integer",
                i2c_bus_rgpio_h.i2c_write_device, PCA9548_RESBD['addr'], ['help'])


    if check_tnum('3d'):
        def func():
            i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
            xx = i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x55])
            return xx
        dotest ("i2c_write_device target inaccessible - rgpio api", "error: 'i2c write failed'", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_read_device - i2c_bus_handle_smbus
    if check_tnum('4a'):
        logging.info ("------------------- setups for the following test -------------------")
        i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x01])
        i2c_bus_smbus_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x50])
        dotest ("i2c_read_device - smbus api", "(1, [80]) (0x50)", i2c_bus_smbus_h.i2c_read_device, 0x75, 1)


    if check_tnum('4b'):
        logging.info ("------------------- setups for the following test -------------------")
        i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
        dotest ("i2c_read_device target inaccessible - smbus api", "OSError: i2c_read_device <i2c_bus_handle_smbus> read bus <1> from addr <0x75> ERROR:  [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_read_device, 0x75, 1)


    #-------------------------------------------------------------------------
    # Tests for i2c_read_device - i2c_bus_handle_lgpio
    if check_tnum('5a'):
        logging.info ("------------------- setups for the following test -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x01])
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x50])
        dotest ("i2c_read_device - lgpio api", "(1, [80]) (0x50)", i2c_bus_lgpio_h.i2c_read_device, 0x75, 1)


    if check_tnum('5b'):
        logging.info ("------------------- setups for the following test -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
        dotest ("i2c_read_device target inaccessible - lgpio api", "OSError: i2c_read_device <i2c_bus_handle_lgpio> read bus <1> from addr <0x75> ERROR:  'i2c read failed'",
                i2c_bus_lgpio_h.i2c_read_device, 0x75, 1)


    #-------------------------------------------------------------------------
    # Tests for i2c_read_device - i2c_bus_handle_rgpio
    if check_tnum('6a'):
        logging.info ("------------------- setups for the following test -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x01])
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x50])
        dotest ("i2c_read_device - rgpio api", "(1, [80]) (0x50)", i2c_bus_rgpio_h.i2c_read_device, 0x75, 1)


    if check_tnum('6b'):
        logging.info ("------------------- setups for the following test -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
        dotest ("i2c_read_device target inaccessible - rgpio api", "OSError: i2c_read_device <i2c_bus_handle_rgpio> read bus <1> from addr <0x75> ERROR:  'i2c read failed'",
                i2c_bus_rgpio_h.i2c_read_device, 0x75, 1)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte & i2c_read_byte - i2c_bus_handle_smbus

    if check_tnum('7a'):
        def func():
            i2c_bus_smbus_h.i2c_write_byte (PCA9548_RESBD['addr'], 0xa5)
            return i2c_bus_smbus_h.i2c_read_byte (PCA9548_RESBD['addr'])
        dotest ("i2c_write_byte / i2c_read_byte - smbus api", "165 (0xA5)", func)


    if check_tnum('7b'):
        def func():
            i2c_bus_smbus_h.i2c_write_byte (PCA9548_RESBD['addr'], 0x80)
            return i2c_bus_smbus_h.i2c_read_byte (PCA9548_IRRBD['addr'])
        dotest ("i2c_read_byte target inaccessible - smbus api", "OSError: i2c_read_device <i2c_bus_handle_smbus> read bus <1> from addr <0x75> ERROR:  [Errno 5] Input/output error", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte & i2c_read_byte - i2c_bus_handle_lgpio

    if check_tnum('8a'):
        def func():
            i2c_bus_lgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0xa5)
            return i2c_bus_lgpio_h.i2c_read_byte (PCA9548_RESBD['addr'])
        dotest ("i2c_write_byte / i2c_read_byte - lgpio api", "165 (0xA5)", func)


    if check_tnum('8b'):
        def func():
            i2c_bus_lgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0x80)
            return i2c_bus_lgpio_h.i2c_read_byte (PCA9548_IRRBD['addr'])
        dotest ("i2c_read_byte target inaccessible - lgpio api", "OSError: i2c_read_device <i2c_bus_handle_lgpio> read bus <1> from addr <0x75> ERROR:  'i2c read failed'", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte & i2c_read_byte - i2c_bus_handle_rgpio

    if check_tnum('9a'):
        def func():
            i2c_bus_rgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0xa5)
            return i2c_bus_rgpio_h.i2c_read_byte (PCA9548_RESBD['addr'])
        dotest ("i2c_write_byte / i2c_read_byte - rgpio api", "165 (0xA5)", func)


    if check_tnum('9b'):
        def func():
            i2c_bus_rgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0x80)
            return i2c_bus_rgpio_h.i2c_read_byte (PCA9548_IRRBD['addr'])
        dotest ("i2c_read_byte target inaccessible - rgpio api", "OSError: i2c_read_device <i2c_bus_handle_rgpio> read bus <1> from addr <0x75> ERROR:  'i2c read failed'", func)


    #-------------------------------------------------------------------------
    # Temperature functions

    if check_tnum('15a'):
        dotest ("CtoF", "77.0", CtoF, 25)


    if check_tnum('15b'):
        dotest ("FtoC", "62.22222222222222", FtoC, 144)


    if check_tnum('15c'):
        dotest ("CtoK", "298.15", CtoK, 25)


    if check_tnum('15d'):
        dotest ("KtoC", "26.350000000000023", KtoC, 299.5)


    if check_tnum('15e'):
        dotest ("calculate_dew_point return C", "13.851583599891661", calculate_dew_point, 25.0, 50.0)


    if check_tnum('15f'):
        def func():
            return CtoF(calculate_dew_point(25, 50))
        dotest ("calculate_dew_point, return F", "56.93285047980499", func)


    if check_tnum('15m'):
        dotest ("CtoF arg error str", "TypeError: can't multiply sequence by non-int of type 'float'", CtoF, '25')


    if check_tnum('15n'):
        dotest ("CtoF arg error list", "TypeError: can't multiply sequence by non-int of type 'float'", CtoF, [25])


    if check_tnum('15o'):
        dotest ("calculate_dew_point invalid tempC", "TypeError: can't multiply sequence by non-int of type 'float'",
                calculate_dew_point, [25], 50)


    if check_tnum('15p'):
        dotest ("calculate_dew_point invalid RH", "TypeError: can't multiply sequence by non-int of type 'float'",
                calculate_dew_point, 25, '50')


    # #-------------------------------------------------------------------------
    # # Development/testing/debug
    if check_tnum('50', include0=False):
        def func():
                i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x51])
                print (f"0x{i2c_bus_smbus_h.i2c_read_device  (PCA9548_RESBD['addr'], 1)[1][0]:0>2x}") #

                i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x52])
                print (f"0x{i2c_bus_lgpio_h.i2c_read_device  (PCA9548_RESBD['addr'], 1)[1][0]:0>2x}") #}") #[1]:0>2x}")

                i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x53])
                print (f"0x{i2c_bus_rgpio_h.i2c_read_device  (PCA9548_RESBD['addr'], 1)[1][0]:0>2x}") #}") #[1]:0>2x}")
        dotest ("50", "", func)
        # func()

    #     logging.info ("Test 50 setup")
    #     remote_pio = pigpio.pi('testhost.cjn.lan')
    #     pio_i2c_bus_handle =     pi_i2c(remote_pio)
    #     sht3x_44_inst_pio =     SHT3x('sht3x44', 0x44, pio_i2c_bus_handle)
    #     sht3x_45_inst_pio =     SHT3x('sht3x45', 0x45, pio_i2c_bus_handle)


    #     def func():
    #         sht3x_44_inst_pio.soft_reset()
    #         return sht3x_44_inst_pio.single_shot()

    #     dotest ("Single Shot pigpio api remote (run from testhost2), default F, High, 16ms", "Pass", func)

    #     pio_i2c_bus_handle.close()
    #     remote_pio.stop()

    #     exit()


    logging.warning (f"\n\n---- Cleanup --------------------------------------------------------")

    i2c_bus_rgpio_h.pi_i2c_close()
    r_sbc.stop()

    if cli_args.host == HOST_DEF:
        i2c_bus_lgpio_h.pi_i2c_close()
        i2c_bus_smbus_h.pi_i2c_close()
   