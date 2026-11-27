#!/usr/bin/env python3
"""Demo/test for shared

Produce / compare to golden results:
    ./shared-demo.py        compare to shared-golden.txt

    Expected differences:
        None

Execute rgpio tests from remote system:
    (Only tests tagged with `rgpio_test=True` will be run)
    ./shared-demo.py --host testhost    compare to shared-golden-remote.txt

    Expected differences:
        None

Running from a remote host using rgpio
- The target system rgpiod must be configured to allow remote access:
    Comment out 'DAEMON_OPTS="-l"' in /etc/default/rgpiod, and restart the daemon
"""

#==========================================================
#
#  Chris Nelson, Copyright 2026
#
# 1.1 261116 - Update for Trixie, lgpio/rgpio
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

PCA9548_RESBD =         {'addr': 0x71, 'name': 'PCA9548_Res'}
PCA9548_IRRBD =         {'addr': 0x75, 'name': 'PCA9548_Irr'}
ADC121_0X50 =           0x50
MCP23008_0X21 =         0x21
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

rgpio_remote = False  if cli_args.host == HOST_DEF  else True


logging.warning (f"\n\n---- Test Init ------------------------------------------------------")

# Get i2c bus and device handles
if cli_args.host == HOST_DEF:
    i2c_bus_smbus_h =       pi_i2c('smbus', bus_name='i2c_bus_smbus_h')
    i2c_bus_lgpio_h =       pi_i2c(l_sbc,   bus_name='i2c_bus_lgpio_h')
r_sbc =                     rgpio.sbc(host=cli_args.host, port=cli_args.port)
i2c_bus_rgpio_h =           pi_i2c(r_sbc,   bus_name='i2c_bus_rgpio_h')

# Turn on power control relays which power devices plugged into the Board_1 I2C jacks, and un-reset the PCA9548
chip_h = r_sbc.gpiochip_open(0)
r_sbc.gpio_claim_output(chip_h, RELAY_3V3_GPIO, 1)
r_sbc.gpio_claim_output(chip_h, RELAY_5V0_GPIO, 1)
time.sleep(0.1)
r_sbc.gpio_claim_output(chip_h, RESET_GPIO, 1)
time.sleep(0.1)
r_sbc.gpiochip_close(chip_h)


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
    tnum = tnum_in
    if cli_args.test == include0  or  cli_args.test == tnum_in:  #return True
        if rgpio_remote:
            if rgpio_test:
                return True
        else:
            return True

    try:
        if int(cli_args.test) == int(tnum_parse.match(tnum_in).group(1)):  #return True
            if rgpio_remote:
                if rgpio_test:
                    return True
            else:
                return True
    except:  pass
    return False


#===============================================================================================
if __name__ == '__main__':

    #-------------------------------------------------------------------------
    # Tests for i2c_write_device - i2c_bus_smbus_h
    if check_tnum('1a'):
        dotest ("i2c_write_device write 1 byte - smbus api", "1",
                i2c_bus_smbus_h.i2c_write_device, PCA9548_RESBD['addr'], [0x55])


    if check_tnum('1b'):
        dotest ("i2c_write_device empty bytes_list - smbus api",
                "ValueError: i2c_write_device <i2c_bus_smbus_h> Illegal bytes_list - Received <[]>",
                i2c_bus_smbus_h.i2c_write_device, PCA9548_RESBD['addr'], [])


    if check_tnum('1c'):
        dotest ("i2c_write_device invalid bytes_list - smbus api",
                "OSError: i2c_write_device <i2c_bus_smbus_h> bus <1> addr <0x71> ERROR:  TypeError: 'str' object cannot be interpreted as an integer",
                i2c_bus_smbus_h.i2c_write_device, PCA9548_RESBD['addr'], ['help'])


    if check_tnum('1d'):
        def func():
            print (i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80]))
            xx = i2c_bus_smbus_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x55])
            return xx
        dotest ("i2c_write_device target inaccessible - smbus api",
                "OSError: i2c_write_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_device - i2c_bus_lgpio_h
    if check_tnum('2a'):
        dotest ("i2c_write_device write 1 byte - lgpio api", "1",
                i2c_bus_lgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [0x55])


    if check_tnum('2b'):
        dotest ("i2c_write_device empty bytes_list - lgpio api",
                "ValueError: i2c_write_device <i2c_bus_lgpio_h> Illegal bytes_list - Received <[]>",
                i2c_bus_lgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [])


    if check_tnum('2c'):
        dotest ("i2c_write_device invalid bytes_list - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x71> ERROR:  TypeError: 'str' object cannot be interpreted as an integer",
                i2c_bus_lgpio_h.i2c_write_device, PCA9548_RESBD['addr'], ['help'])


    if check_tnum('2d'):
        def func():
            print(i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80]))
            xx = i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x55])
            return xx
        dotest ("i2c_write_device target inaccessible - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_device - i2c_bus_rgpio_h
    if check_tnum('3a', rgpio_test=True):
        dotest ("i2c_write_device write 1 byte - rgpio api", "1",
                i2c_bus_rgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [0x55])


    if check_tnum('3b', rgpio_test=True):
        dotest ("i2c_write_device empty bytes_list - rgpio api",
                "ValueError: i2c_write_device <i2c_bus_rgpio_h> Illegal bytes_list - Received <[]>",
                i2c_bus_rgpio_h.i2c_write_device, PCA9548_RESBD['addr'], [])


    if check_tnum('3c', rgpio_test=True):
        dotest ("i2c_write_device invalid bytes_list - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x71> ERROR:  TypeError: 'str' object cannot be interpreted as an integer",
                i2c_bus_rgpio_h.i2c_write_device, PCA9548_RESBD['addr'], ['help'])


    if check_tnum('3d', rgpio_test=True):
        def func():
            print(i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80]))
            xx = i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x55])
            return xx
        dotest ("i2c_write_device target inaccessible - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                func)


    #-------------------------------------------------------------------------
    # Tests for i2c_read_device - i2c_bus_smbus_h
    if check_tnum('4a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x01])
        i2c_bus_smbus_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x50])
        dotest ("i2c_read_device - smbus api", "(1, [80]) (0x50)", i2c_bus_smbus_h.i2c_read_device, 0x75, 1)


    if check_tnum('4b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
        dotest ("i2c_read_device target inaccessible - smbus api",
                "OSError: i2c_read_device <i2c_bus_smbus_h> read bus <1> from addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_read_device, 0x75, 1)


    #-------------------------------------------------------------------------
    # Tests for i2c_read_device - i2c_bus_lgpio_h
    if check_tnum('5a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x01])
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x50])
        dotest ("i2c_read_device - lgpio api", "(1, [80]) (0x50)", i2c_bus_lgpio_h.i2c_read_device, 0x75, 1)


    if check_tnum('5b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
        dotest ("i2c_read_device target inaccessible - lgpio api",
                "OSError: i2c_read_device <i2c_bus_lgpio_h> read bus <1> from addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_lgpio_h.i2c_read_device, 0x75, 1)


    #-------------------------------------------------------------------------
    # Tests for i2c_read_device - i2c_bus_rgpio_h
    if check_tnum('6a', rgpio_test=True):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x01])
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0x50])
        dotest ("i2c_read_device - rgpio api", "(1, [80]) (0x50)", i2c_bus_rgpio_h.i2c_read_device, 0x75, 1)


    if check_tnum('6b', rgpio_test=True):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x80])
        dotest ("i2c_read_device target inaccessible - rgpio api",
                "OSError: i2c_read_device <i2c_bus_rgpio_h> read bus <1> from addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_rgpio_h.i2c_read_device, 0x75, 1)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte & i2c_read_byte - i2c_bus_smbus_h

    if check_tnum('7a'):
        def func():
            print(i2c_bus_smbus_h.i2c_write_byte (PCA9548_RESBD['addr'], 0xa5))
            return i2c_bus_smbus_h.i2c_read_byte (PCA9548_RESBD['addr'])
        dotest ("i2c_write_byte / i2c_read_byte - smbus api", "165 (0xA5)", func)


    if check_tnum('7b'):
        def func():
            print(i2c_bus_smbus_h.i2c_write_byte (PCA9548_RESBD['addr'], 0x80))
            return i2c_bus_smbus_h.i2c_read_byte (PCA9548_IRRBD['addr'])
        dotest ("i2c_read_byte target inaccessible - smbus api",
                "OSError: i2c_read_device <i2c_bus_smbus_h> read bus <1> from addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte & i2c_read_byte - i2c_bus_lgpio_h

    if check_tnum('8a'):
        def func():
            print(i2c_bus_lgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0xa5))
            return i2c_bus_lgpio_h.i2c_read_byte (PCA9548_RESBD['addr'])
        dotest ("i2c_write_byte / i2c_read_byte - lgpio api", "165 (0xA5)", func)


    if check_tnum('8b'):
        def func():
            print(i2c_bus_lgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0x80))
            return i2c_bus_lgpio_h.i2c_read_byte (PCA9548_IRRBD['addr'])
        dotest ("i2c_read_byte target inaccessible - lgpio api",
                "OSError: i2c_read_device <i2c_bus_lgpio_h> read bus <1> from addr <0x75> ERROR:  error: 'i2c read failed'",
                func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte & i2c_read_byte - i2c_bus_rgpio_h

    if check_tnum('9a', rgpio_test=True):
        def func():
            print(i2c_bus_rgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0xa5))
            return i2c_bus_rgpio_h.i2c_read_byte (PCA9548_RESBD['addr'])
        dotest ("i2c_write_byte / i2c_read_byte - rgpio api", "165 (0xA5)", func)


    if check_tnum('9b', rgpio_test=True):
        def func():
            print(i2c_bus_rgpio_h.i2c_write_byte (PCA9548_RESBD['addr'], 0x80))
            return i2c_bus_rgpio_h.i2c_read_byte (PCA9548_IRRBD['addr'])
        dotest ("i2c_read_byte target inaccessible - rgpio api",
                "OSError: i2c_read_device <i2c_bus_rgpio_h> read bus <1> from addr <0x75> ERROR:  error: 'i2c read failed'",
                func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_byte_data & i2c_read_byte_data using ADC121C 8-bit config register

    CONFIG_REG_PTR =                0x02

    if check_tnum('10a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_1000])     # port 3 has ADC chip at addr 0x50

        def func():
            print(i2c_bus_smbus_h.i2c_write_byte_data (ADC121_0X50, CONFIG_REG_PTR, 0b101_101_00))     # 0xb4 (180 decimal)
            print(i2c_bus_smbus_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR))

            print(i2c_bus_smbus_h.i2c_write_byte_data (ADC121_0X50, CONFIG_REG_PTR, 0b010_010_01))     # 0x49 (73 decimal)
            return i2c_bus_smbus_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR)
        dotest ("i2c_write_byte_data / i2c_read_byte_data - smbus api", "73 (0x49)", func)


    if check_tnum('10a1'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_0000])     # No ports selected

        def func():
            print(i2c_bus_smbus_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR))
        dotest ("i2c_read_byte_data inaccessible - smbus api",
                "OSError: i2c_read_byte_data <i2c_bus_smbus_h> read bus <1> from addr <0x50> ERROR:  OSError: [Errno 121] Remote I/O error",
                func)


    if check_tnum('10b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_1000])     # port 3 has ADC chip at addr 0x50

        def func():
            print(i2c_bus_lgpio_h.i2c_write_byte_data (ADC121_0X50, CONFIG_REG_PTR, 0b101_101_00))     # 0xb4
            print(i2c_bus_lgpio_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR))
            print(i2c_bus_lgpio_h.i2c_write_byte_data (ADC121_0X50, CONFIG_REG_PTR, 0b010_010_01))     # 0x49 (73 decimal)
            return i2c_bus_lgpio_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR)
        dotest ("i2c_write_byte_data / i2c_read_byte_data - lgpio api", "73 (0x49)", func)


    if check_tnum('10c', rgpio_test=True):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_1000])     # port 3 has ADC chip at addr 0x50

        def func():
            print(i2c_bus_rgpio_h.i2c_write_byte_data (ADC121_0X50, CONFIG_REG_PTR, 0b101_101_00))     # 0xb4
            print(i2c_bus_rgpio_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR))
            print(i2c_bus_rgpio_h.i2c_write_byte_data (ADC121_0X50, CONFIG_REG_PTR, 0b010_010_01))     # 0x49 (73 decimal)
            return i2c_bus_rgpio_h.i2c_read_byte_data  (ADC121_0X50, CONFIG_REG_PTR)
        dotest ("i2c_write_byte_data / i2c_read_byte_data - rgpio api", "73 (0x49)", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_word_data / i2c_read_word_data using ADC121C 16-bit low limit register 
    
    LOW_LIMIT_REG_PTR = 0x03


    if check_tnum('11a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_1000])     # port 3 has ADC chip at addr 0x50

        def func():
            print(i2c_bus_smbus_h.i2c_write_word_data (ADC121_0X50, LOW_LIMIT_REG_PTR, 0x0aaa, little_endian=False))     # 2730 decimal
            print(i2c_bus_smbus_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False))
            print(i2c_bus_smbus_h.i2c_write_word_data (ADC121_0X50, LOW_LIMIT_REG_PTR, 0x0555, little_endian=False))     # 1365 decimal
            return i2c_bus_smbus_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False)
        dotest ("i2c_write_word_data / i2c_read_word_data - smbus api", "1365 (0x0555)", func)


    if check_tnum('11a1'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_0000])     # No ports selected

        def func():
            return i2c_bus_smbus_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False)
        dotest ("i2c_read_word_data inaccessible - smbus api",
                "OSError: i2c_read_word_data <i2c_bus_smbus_h> read bus <1> from addr <0x50> ERROR:  OSError: [Errno 5] Input/output error",
                func)


    if check_tnum('11b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_1000])     # port 3 has ADC chip at addr 0x50

        def func():
            print(i2c_bus_lgpio_h.i2c_write_word_data (ADC121_0X50, LOW_LIMIT_REG_PTR, 0x0aaa, little_endian=False))     # 2730 decimal
            print(i2c_bus_lgpio_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False))
            print(i2c_bus_lgpio_h.i2c_write_word_data (ADC121_0X50, LOW_LIMIT_REG_PTR, 0x0555, little_endian=False))     # 1365 decimal
            return i2c_bus_lgpio_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False)
        dotest ("i2c_write_word_data / i2c_read_word_data - lgpio api", "1365 (0x0555)", func)


    if check_tnum('11c', rgpio_test=True):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_1000])     # port 3 has ADC chip at addr 0x50

        def func():
            print(i2c_bus_rgpio_h.i2c_write_word_data (ADC121_0X50, LOW_LIMIT_REG_PTR, 0x0aaa, little_endian=False))     # 2730 decimal
            print(i2c_bus_rgpio_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False))
            print(i2c_bus_rgpio_h.i2c_write_word_data (ADC121_0X50, LOW_LIMIT_REG_PTR, 0x0555, little_endian=False))     # 1365 decimal
            return i2c_bus_rgpio_h.i2c_read_word_data  (ADC121_0X50, LOW_LIMIT_REG_PTR, little_endian=False)
        dotest ("i2c_write_word_data / i2c_read_word_data - rgpio api", "1365 (0x0555)", func)


    #-------------------------------------------------------------------------
    # Tests for i2c_write_i2c_block_data / i2c_read_i2c_block_data using MCP23008 sequential register access

    bytes_list = [0x00, 0x11, 0x22, 0x33, 0x44, 0x00, 0x66, 0x77, 0x88, 0x99, 0xaa]
    from cjn_PiTools.MCP23008 import MCP23008

    if check_tnum('12a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0001_0000])     # port 4 has MCP23008 chip at addr 0x21
        MCP23008_IO_lgpio_h = MCP23008('IO_device', MCP23008_0X21, i2c_bus_lgpio_h, init_settings={'IOCON':0x00})

        def func():
            print(i2c_bus_smbus_h.i2c_write_i2c_block_data (MCP23008_0X21, 0x00, bytes_list))
            return i2c_bus_smbus_h.i2c_read_i2c_block_data (MCP23008_0X21, 0x00, 11)
        dotest ("i2c_write_i2c_block_data / i2c_read_i2c_block_data - smbus api",
                "(11, [0, 17, 34, 51, 68, 0, 102, 0, 255, 170, 170])",
                func)


    if check_tnum('12a1'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0000_0000])     # No ports selected

        def func():
            return i2c_bus_smbus_h.i2c_read_i2c_block_data (MCP23008_0X21, 0x00, 11)
        dotest ("i2c_read_i2c_block_data inaccessible - smbus api",
                "OSError: i2c_read_i2c_block_data <i2c_bus_smbus_h> read bus <1> from addr <0x21> ERROR:  OSError: [Errno 5] Input/output error",
                func)


    if check_tnum('12b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0001_0000])     # port 4 has MCP23008 chip at addr 0x21
        MCP23008_IO_lgpio_h = MCP23008('IO_device', MCP23008_0X21, i2c_bus_lgpio_h, init_settings={'IOCON':0x00})

        def func():
            print(i2c_bus_lgpio_h.i2c_write_i2c_block_data (MCP23008_0X21, 0x00, bytes_list))
            return i2c_bus_lgpio_h.i2c_read_i2c_block_data (MCP23008_0X21, 0x00, 11)
        dotest ("i2c_write_i2c_block_data / i2c_read_i2c_block_data - lgpio api", 
                "(11, [0, 17, 34, 51, 68, 0, 102, 0, 255, 170, 170])",
                func)


    if check_tnum('12c', rgpio_test=True):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0b0000_0001])     # port 0
        i2c_bus_rgpio_h.i2c_write_device (PCA9548_IRRBD['addr'], [0b0001_0000])     # port 4 has MCP23008 chip at addr 0x21
        MCP23008_IO_lgpio_h = MCP23008('IO_device', MCP23008_0X21, i2c_bus_rgpio_h, init_settings={'IOCON':0x00})

        def func():
            print(i2c_bus_rgpio_h.i2c_write_i2c_block_data (MCP23008_0X21, 0x00, bytes_list))
            return i2c_bus_rgpio_h.i2c_read_i2c_block_data  (MCP23008_0X21, 0x00, 11)
        dotest ("i2c_write_i2c_block_data / i2c_read_i2c_block_data - rgpio api",
                "(11, [0, 17, 34, 51, 68, 0, 102, 0, 255, 170, 170])",
                func)


    #-------------------------------------------------------------------------
    # Tests for input errors
    if check_tnum('13a', rgpio_test=True):
        dotest ("Instantiation with bad bus_name",
                "ValueError: ERROR instantiating <Unknown bus_name>:  bus_name must be type str - Received <[]>, type <<class 'list'>>",
                pi_i2c, r_sbc, [], 5)

    if check_tnum('13b', rgpio_test=True):
        dotest ("Instantiation with bad api str name",
                "ValueError: ERROR instantiating <my_bus>:  api must <smbus> or a l/rgpio sbc handle - Received <smbus2>",
                pi_i2c, 'smbus2', 'my_bus', 5)

    if check_tnum('13c', rgpio_test=True):
        dotest ("Instantiation with bad i2c_bus_num",
                "ValueError: ERROR instantiating <my_bus>:  Expecting i2c_bus_num 0 or 1 - Received <5>",
                pi_i2c, r_sbc, 'my_bus', 5)

    if check_tnum('13d', rgpio_test=True):
        dotest ("Bad device address",
                "ValueError: i2c_write_device <i2c_bus_rgpio_h> target addr out of expected range 0x00-0x7f - Received <165>",
                i2c_bus_rgpio_h.i2c_write_device, 0xa5, [])

    if check_tnum('13e', rgpio_test=True):
        dotest ("Bad bytes_list",
                "ValueError: i2c_write_device <i2c_bus_rgpio_h> Illegal bytes_list - Received <[]>",
                i2c_bus_rgpio_h.i2c_write_device, 0x7f, [])

    if check_tnum('13f', rgpio_test=True):
        dotest ("Bad read_byte_count",
                "ValueError: i2c_read_device <i2c_bus_rgpio_h> read_byte_count expected range 1-32 - Received <-1>",
                i2c_bus_rgpio_h.i2c_read_device, 0x7f, -1)

    if check_tnum('13g', rgpio_test=True):
        dotest ("Bad byte_value",
                "ValueError: i2c_write_byte <i2c_bus_rgpio_h> byte_value expected range 0x00-0xff - Received <-1>",
                i2c_bus_rgpio_h.i2c_write_byte, 0x7f, -1)

    if check_tnum('13h', rgpio_test=True):
        dotest ("Bad reg value",
                "ValueError: i2c_write_byte_data <i2c_bus_rgpio_h> reg number expected range 0x00-0xff - Received <500>",
                i2c_bus_rgpio_h.i2c_write_byte_data, 0x7f, 500, 0x55)

    if check_tnum('13i', rgpio_test=True):
        dotest ("Bad word value",
                "ValueError: i2c_write_word_data <i2c_bus_rgpio_h> word_val expected range 0x0000-0xffff - Received <500000>",
                i2c_bus_rgpio_h.i2c_write_word_data, 0x7f, 0xaa, 500_000, False)

    if check_tnum('13j', rgpio_test=True):
        dotest ("Bad little_endian value",
                "ValueError: i2c_write_word_data <i2c_bus_rgpio_h> little_endian expected to be bool - Received <85>",
                i2c_bus_rgpio_h.i2c_write_word_data, 0x7f, 0xaa, 500, 0x55)


    #-------------------------------------------------------------------------
    # Tests for inaccessible exceptions - smbus

    if cli_args.host == HOST_DEF:
        logging.info (f"------------------- setups for the following test <14*> -------------------")
        i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x00])


    if check_tnum('14a'):
        dotest ("i2c_write_device inaccessible exception - smbus api",
                "OSError: i2c_write_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_write_device, 0x75, [1])

    if check_tnum('14b'):
        dotest ("i2c_read_device inaccessible exception - smbus api",
                "OSError: i2c_read_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_read_device, 0x75, 1)

    if check_tnum('14c'):
        dotest ("i2c_write_byte inaccessible exception - smbus api",
                "OSError: i2c_write_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_write_byte, 0x75, 1)

    if check_tnum('14d'):
        dotest ("i2c_read_byte inaccessible exception - smbus api",
                "OSError: i2c_read_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_read_byte, 0x75)

    if check_tnum('14e'):
        dotest ("i2c_write_byte_data inaccessible exception - smbus api",
                "OSError: i2c_write_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_write_byte_data, 0x75, 1, 1)

    if check_tnum('14f'):
        dotest ("i2c_read_byte_data inaccessible exception - smbus api",
                "OSError: i2c_read_byte_data <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 121] Remote I/O error",
                i2c_bus_smbus_h.i2c_read_byte_data, 0x75, 1)

    if check_tnum('14g'):
        dotest ("i2c_write_word_data inaccessible exception - smbus api",
                "OSError: i2c_write_device <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_write_word_data, 0x75, 1, 1)

    if check_tnum('14h'):
        dotest ("i2c_read_word_data inaccessible exception - smbus api",
                "OSError: i2c_read_word_data <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_read_word_data, 0x75, 1)

    if check_tnum('14i'):
        dotest ("i2c_write_i2c_block_data inaccessible exception - smbus api",
                "OSError: i2c_write_i2c_block_data <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 5] Input/output error",
                i2c_bus_smbus_h.i2c_write_i2c_block_data, 0x75, 1, [1])

    if check_tnum('14j'):
        dotest ("i2c_read_i2c_block_data inaccessible exception - smbus api",
                "OSError: i2c_read_i2c_block_data <i2c_bus_smbus_h> bus <1> addr <0x75> ERROR:  OSError: [Errno 121] Remote I/O error",
                i2c_bus_smbus_h.i2c_read_i2c_block_data, 0x75, 1, 1)


    #-------------------------------------------------------------------------
    # Tests for inaccessible exceptions - lgpio

    if cli_args.host == HOST_DEF:
        logging.info (f"------------------- setups for the following test <15*> -------------------")
        i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x00])


    if check_tnum('15a'):
        dotest ("i2c_write_device inaccessible exception - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_write_device, 0x75, [1])

    if check_tnum('15b'):
        dotest ("i2c_read_device inaccessible exception - lgpio api",
                "OSError: i2c_read_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_lgpio_h.i2c_read_device, 0x75, 1)

    if check_tnum('15c'):
        dotest ("i2c_write_byte inaccessible exception - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_write_byte, 0x75, 1)

    if check_tnum('15d'):
        dotest ("i2c_read_byte inaccessible exception - lgpio api",
                "OSError: i2c_read_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_lgpio_h.i2c_read_byte, 0x75)

    if check_tnum('15e'):
        dotest ("i2c_write_byte_data inaccessible exception - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_write_byte_data, 0x75, 1, 1)

    if check_tnum('15f'):
        dotest ("i2c_read_byte_data inaccessible exception - lgpio api",
                "OSError: i2c_read_byte_data <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_lgpio_h.i2c_read_byte_data, 0x75, 1)

    if check_tnum('15g'):
        dotest ("i2c_write_word_data inaccessible exception - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_write_word_data, 0x75, 1, 1)

    if check_tnum('15h'):
        dotest ("i2c_read_word_data inaccessible exception - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_read_word_data, 0x75, 1)

    if check_tnum('15i'):
        dotest ("i2c_write_i2c_block_data inaccessible exception - lgpio api",
                "OSError: i2c_write_i2c_block_data <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_write_i2c_block_data, 0x75, 1, [1])

    if check_tnum('15j'):
        dotest ("i2c_read_i2c_block_data inaccessible exception - lgpio api",
                "OSError: i2c_write_device <i2c_bus_lgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_lgpio_h.i2c_read_i2c_block_data, 0x75, 1, 1)


    #-------------------------------------------------------------------------
    # Tests for inaccessible exceptions - rgpio

    logging.info (f"------------------- setups for the following test <16*> -------------------")
    i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x00])


    if check_tnum('16a', rgpio_test=True):
        dotest ("i2c_write_device inaccessible exception - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_write_device, 0x75, [1])

    if check_tnum('16b', rgpio_test=True):
        dotest ("i2c_read_device inaccessible exception - rgpio api",
                "OSError: i2c_read_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_rgpio_h.i2c_read_device, 0x75, 1)

    if check_tnum('16c', rgpio_test=True):
        dotest ("i2c_write_byte inaccessible exception - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_write_byte, 0x75, 1)

    if check_tnum('16d', rgpio_test=True):
        dotest ("i2c_read_byte inaccessible exception - rgpio api",
                "OSError: i2c_read_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_rgpio_h.i2c_read_byte, 0x75)

    if check_tnum('16e', rgpio_test=True):
        dotest ("i2c_write_byte_data inaccessible exception - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_write_byte_data, 0x75, 1, 1)

    if check_tnum('16f', rgpio_test=True):
        dotest ("i2c_read_byte_data inaccessible exception - rgpio api",
                "OSError: i2c_read_byte_data <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c read failed'",
                i2c_bus_rgpio_h.i2c_read_byte_data, 0x75, 1)

    if check_tnum('16g', rgpio_test=True):
        dotest ("i2c_write_word_data inaccessible exception - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_write_word_data, 0x75, 1, 1)

    if check_tnum('16h', rgpio_test=True):
        dotest ("i2c_read_word_data inaccessible exception - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_read_word_data, 0x75, 1)

    if check_tnum('16i', rgpio_test=True):
        dotest ("i2c_write_i2c_block_data inaccessible exception - rgpio api",
                "OSError: i2c_write_i2c_block_data <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_write_i2c_block_data, 0x75, 1, [1])

    if check_tnum('16j', rgpio_test=True):
        dotest ("i2c_read_i2c_block_data inaccessible exception - rgpio api",
                "OSError: i2c_write_device <i2c_bus_rgpio_h> bus <1> addr <0x75> ERROR:  error: 'i2c write failed'",
                i2c_bus_rgpio_h.i2c_read_i2c_block_data, 0x75, 1, 1)


    #-------------------------------------------------------------------------
    # Temperature functions

    if check_tnum('20a'):
        dotest ("CtoF", "77.0", CtoF, 25)


    if check_tnum('20b'):
        dotest ("FtoC", "62.22222222222222", FtoC, 144)


    if check_tnum('20c'):
        dotest ("CtoK", "298.15", CtoK, 25)


    if check_tnum('20d'):
        dotest ("KtoC", "26.350000000000023", KtoC, 299.5)


    if check_tnum('20e'):
        dotest ("calculate_dew_point return C", "13.851583599891661", calculate_dew_point, 25.0, 50.0)


    if check_tnum('20f'):
        def func():
            return CtoF(calculate_dew_point(25, 50))
        dotest ("calculate_dew_point, return F", "56.93285047980499", func)


    if check_tnum('20m'):
        dotest ("CtoF arg error str", "TypeError: can't multiply sequence by non-int of type 'float'", CtoF, '25')


    if check_tnum('20n'):
        dotest ("CtoF arg error list", "TypeError: can't multiply sequence by non-int of type 'float'", CtoF, [25])


    if check_tnum('20o'):
        dotest ("calculate_dew_point invalid tempC", "TypeError: can't multiply sequence by non-int of type 'float'",
                calculate_dew_point, [25], 50)


    if check_tnum('20p'):
        dotest ("calculate_dew_point invalid RH", "TypeError: can't multiply sequence by non-int of type 'float'",
                calculate_dew_point, 25, '50')


    # #-------------------------------------------------------------------------
    # # Development/testing/debug
    if check_tnum('50', include0=False, rgpio_test=True):

        # from cjn_PiTools.MCP23008 import MCP23008
        # i2c_bus_smbus_h =       pi_i2c('smbus', bus_name='i2c_bus_smbus_h')
        # i2c_bus_lgpio_h =       pi_i2c(l_sbc,   bus_name='i2c_bus_lgpio_h')
        MCP_0X21 =              0x21
        set_logging_level(logging.DEBUG, 'cjn_PiTools.MCP23008')
        bytes_list1 = [0x00, 0x11, 0x22, 0x33, 0x44, 0x00, 0x66, 0x77, 0x88, 0x99, 0xaa]
        bytes_list2 = [0xaa, 0x99, 0x88, 0x77, 0x66, 0x00, 0x44, 0x33, 0x22, 0x11, 0x00]
        init_up = {
            'IODIR':    0,
            'IPOL':     1,
            'GPINTEN':  2,
            'DEFVAL':   3,
            'INTCON':   4,
            'IOCON':    5,
            'GPPU':     6,
            'INTF':     7,
            'INTCAP':   8,
            'GPIO':     9,
            'OLAT':     0x0a
            }

        init_down = {
            'IODIR':    0x0a,
            'IPOL':     9,
            'GPINTEN':  8,
            'DEFVAL':   7,
            'INTCON':   6,
            'IOCON':    5,
            'GPPU':     4,
            'INTF':     3,
            'INTCAP':   2,
            'GPIO':     1,
            'OLAT':     0
            }


        # MCP_h = MCP23008('MCP_lgpio', MCP_0X21, i2c_bus_lgpio_h, init_settings={'IOCON':0x00, 'OLAT':0x55})
        MCP_sm = MCP23008('MCP_smbus', MCP_0X21, i2c_bus_smbus_h, init_settings=init_down)
        MCP_lp = MCP23008('MCP_lgpio', MCP_0X21, i2c_bus_lgpio_h, init_settings=init_up)
        # # MCP_smbus_h = MCP23008('MCP_smbus', MCP_0X21, i2c_bus_smbus_h, init_settings={'IOCON':0x00})
        # print (MCP_lp.registers_dump())
        # print (MCP_sm.registers_dump())
        


        print ("=======================  t50 start  ===========================")
        i2c_bus_lgpio_h.i2c_write_byte_data(MCP_0X21, 0x03, 0xa0)
        i2c_bus_lgpio_h.i2c_read_byte_data(MCP_0X21, 0x03)
        i2c_bus_lgpio_h.i2c_read_i2c_block_data(MCP_0X21, 0x00, 11)
        # i2c_bus_smbus_h.i2c_write_byte_data(MCP_0X21, 0x03, 0xa0)
        # i2c_bus_smbus_h.i2c_read_byte_data(MCP_0X21, 0x03)
        # i2c_bus_smbus_h.i2c_read_i2c_block_data(MCP_0X21, 0x00, 11)


        # print (MCP_lgpio_h.registers_dump())
        # i2c_bus_smbus_h.i2c_write_byte_data(MCP_0X21, 0x03, 0xaa)
        # i2c_bus_smbus_h.i2c_read_i2c_block_data(MCP23008_0X21, 0x00, 11)
        # i2c_bus_smbus_h.i2c_read_byte_data (MCP_0X21, 0x03)
        # print (MCP_sm.registers_dump())
        # print (MCP_lp.registers_dump())

        # print(i2c_bus_lgpio_h.i2c_write_i2c_block_data (MCP_0X21, 0x00, bytes_list1))
        # print(i2c_bus_smbus_h.i2c_read_i2c_block_data  (MCP_0X21, 0x00, 11))
        # print(i2c_bus_lgpio_h.i2c_write_i2c_block_data (MCP_0X21, 0x00, bytes_list2))
        # print(i2c_bus_smbus_h.i2c_read_i2c_block_data  (MCP_0X21, 0x00, 11))
        # print(i2c_bus_lgpio_h.i2c_write_byte(MCP_0X21, 0x00))
        # print(i2c_bus_lgpio_h.i2c_read_device(MCP_0X21, 11))
        # # print(i2c_bus_smbus_h.i2c_read_byte(MCP_0X21))



        # chip_h = r_sbc.gpiochip_open(0)
        # r_sbc.gpio_write(chip_h, RELAY_3V3_GPIO, 0)
        # r_sbc.gpio_write(chip_h, RELAY_5V0_GPIO, 0)
        # time.sleep(0.1)
        # r_sbc.gpio_write(chip_h, RESET_GPIO, 0)
        # time.sleep(0.1)
        # r_sbc.gpiochip_close(chip_h)



        # def func():
        #         i2c_bus_smbus_h.i2c_write_device (PCA9548_RESBD['addr'], [0x51])
        #         print (f"0x{i2c_bus_smbus_h.i2c_read_device  (PCA9548_RESBD['addr'], 1)[1][0]:0>2x}") #

        #         i2c_bus_lgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x52])
        #         print (f"0x{i2c_bus_lgpio_h.i2c_read_device  (PCA9548_RESBD['addr'], 1)[1][0]:0>2x}") #}") #[1]:0>2x}")

        #         i2c_bus_rgpio_h.i2c_write_device (PCA9548_RESBD['addr'], [0x53])
        #         print (f"0x{i2c_bus_rgpio_h.i2c_read_device  (PCA9548_RESBD['addr'], 1)[1][0]:0>2x}") #}") #[1]:0>2x}")
        # dotest ("50", "", func)
        # func()



    logging.warning (f"\n\n---- Cleanup --------------------------------------------------------")

    i2c_bus_rgpio_h.pi_i2c_close()
    r_sbc.stop()

    if cli_args.host == HOST_DEF:
        i2c_bus_lgpio_h.pi_i2c_close()
        i2c_bus_smbus_h.pi_i2c_close()
   