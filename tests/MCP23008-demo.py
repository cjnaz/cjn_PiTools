#!/usr/bin/env python3
"""Demo/test for MCP23008

Produce / compare to golden results:
    ./MCP23008-demo.py      compare to MCP23008-golden.txt

    Expected differences:
        During init, GPIO may read 0b11110000 due to floating input pins pulled high in prior testing, otherwise 0b00000000
        pi_i2c object addresses in test 13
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
TOOLNAME =      'MCP23008_demo'

import argparse
import re
import time
import lgpio as l_sbc
import rgpio

from cjnfuncs.core              import set_toolname, setuplogging, logging, set_logging_level
from cjn_PiTools.shared         import pi_i2c
from cjn_PiTools.PCA9548        import PCA9548
from cjn_PiTools.MCP23008       import MCP23008


PCA9548_RESBD =         {'addr': 0x71, 'name': 'PCA9548_Res'}
PCA9548_IRRBD =         {'addr': 0x75, 'name': 'PCA9548_Irr'}
PCA_IRRBD_MCP_IO_CH=    '4'
MCP23008_IO_ADDR =      0x20
RESET_GPIO =            25
RELAY_3V3_GPIO =        21
RELAY_5V0_GPIO =        26


set_toolname(TOOLNAME)
setuplogging(ConsoleLogFormat="{module:>35}.{funcName:30} - {levelname:>8}:  {message}")
set_logging_level(logging.DEBUG)
set_logging_level(logging.DEBUG, 'cjn_PiTools.shared')
set_logging_level(logging.DEBUG, 'cjn_PiTools.PCA9548')
set_logging_level(logging.DEBUG, 'cjn_PiTools.MCP23008')


parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument('-t', '--test', default='0',
                    help="Test number to run (default 0) - 0 runs all tests")
parser.add_argument('-x', '--expand-exception', action='store_true',
                    help="Expand exceptions with trace stack for test debug")
cli_args = parser.parse_args()


logging.warning (f"\n\n---- Test Init ------------------------------------------------------")

# Turn on power control relays which power devices plugged into the Board_1 I2C jacks, and de-assert reset on the PCA9548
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

# Instantiate and configure I2C bus switches
pca9548_resBd_lgpio_h =     PCA9548(PCA9548_RESBD['name'], PCA9548_RESBD['addr'], i2c_bus_lgpio_h)
pca9548_resBd_lgpio_h.write_control_reg ('0')
pca9548_irrBd_lgpio_h =     PCA9548(PCA9548_IRRBD['name'], PCA9548_IRRBD['addr'], i2c_bus_lgpio_h)

# Instantiate and configure MCP IO
pca9548_irrBd_lgpio_h.write_control_reg (PCA_IRRBD_MCP_IO_CH)
MCP23008_IO_smbus_h =       MCP23008('IO_device', MCP23008_IO_ADDR, i2c_bus_smbus_h)
MCP23008_IO_lgpio_h =       MCP23008('IO_device', MCP23008_IO_ADDR, i2c_bus_lgpio_h)
MCP23008_IO_rgpio_h =       MCP23008('IO_device', MCP23008_IO_ADDR, i2c_bus_rgpio_h)

unique_value_per_register = {
            'IODIR':    1,
            'IPOL':     2,
            'GPINTEN':  3,
            'DEFVAL':   4,
            'INTCON':   5,
            'IOCON':    6,
            'GPPU':     7,
            'INTF':     8,
            'INTCAP':   9,
            'GPIO':     10,
            'OLAT':     11
            }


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
    # Basic demo write/read pass cases
    if check_tnum('1a'):
        def func():
            logging.info (f"\nSet unique value in each register")
            MCP23008_IO_smbus_h.set_registers(unique_value_per_register)
            logging.info (f"\nRegisters with unique values:{MCP23008_IO_smbus_h.registers_dump()}")
            logging.info (f"\nReinitialize")
            MCP23008_IO_smbus_h.initialize()
            logging.info (f"\nRegisters after reinitialize:{MCP23008_IO_smbus_h.registers_dump()}")
            logging.info (f"\nSet bits in IODIR reg - Expect 11001111")
            MCP23008_IO_smbus_h.set_bits('IODIR', bits=0b11001100, mask= 0b00111100)
            logging.info (f"\nRead IODIR reg: 0b{MCP23008_IO_smbus_h.read_reg('IODIR'):8>0b}")
        dotest ("Unique value in each register with smbus api", "None", func)


    if check_tnum('1b'):
        def func():
            logging.info (f"\nSet unique value in each register")
            MCP23008_IO_lgpio_h.set_registers(unique_value_per_register)
            logging.info (f"\nRegisters with unique values:{MCP23008_IO_lgpio_h.registers_dump()}")
            logging.info (f"\nReinitialize")
            MCP23008_IO_lgpio_h.initialize()
            logging.info (f"\nRegisters after reinitialize:{MCP23008_IO_lgpio_h.registers_dump()}")
            logging.info (f"\nSet bits in IODIR reg - Expect 11001111")
            MCP23008_IO_lgpio_h.set_bits('IODIR', bits=0b11001100, mask= 0b00111100)
            logging.info (f"\nRead IODIR reg: 0b{MCP23008_IO_lgpio_h.read_reg('IODIR'):8>0b}")
        dotest ("Unique value in each register with lgpio api", "None", func)


    if check_tnum('1c'):
        def func():
            logging.info (f"\nSet unique value in each register")
            MCP23008_IO_rgpio_h.set_registers(unique_value_per_register)
            logging.info (f"\nRegisters with unique values:{MCP23008_IO_rgpio_h.registers_dump()}")
            logging.info (f"\nReinitialize")
            MCP23008_IO_rgpio_h.initialize()
            logging.info (f"\nRegisters after reinitialize:{MCP23008_IO_rgpio_h.registers_dump()}")
            logging.info (f"\nSet bits in IODIR reg - Expect 11001111")
            MCP23008_IO_rgpio_h.set_bits('IODIR', bits=0b11001100, mask= 0b00111100)
            logging.info (f"\nRead IODIR reg: 0b{MCP23008_IO_rgpio_h.read_reg('IODIR'):8>0b}")
        dotest ("Unique value in each register with rgpio api", "None", func)

    
    #-------------------------------------------------------------------------
    # Instantiation test cases
    if check_tnum('2a'):
        def func():
            xx = MCP23008('MyXX', 0x20, i2c_bus_lgpio_h, init_settings=unique_value_per_register)
            logging.info (f"Instance name:  {xx.device_name}")
            logging.info (f"Instance addr:  0x{xx.device_addr:2>0x}")
            logging.info (f"DEFVAL addr:    0x{xx.registers['DEFVAL']['addr']:0>2x},  init: 0b{xx.registers['DEFVAL']['init']:0>8b},  cached: 0b{xx.registers['DEFVAL']['cached']:0>8b}")
        dotest ("Instantiation with unique values per reg with lgpio api", "None", func)


    #-------------------------------------------------------------------------
    # Instantiation error cases
    if check_tnum('13a'):
        dotest ("Instantiation with illegal device name",
                "ValueError: device_name must be str - Received <{'whatever': 5}>",
                MCP23008, {'whatever':5}, 0x20, i2c_bus_lgpio_h)

    if check_tnum('13b'):
        dotest ("Instantiation with illegal device addr",
                "ValueError: <MyXX> Device address must be in range of 0x20 to 0x27.  Received <48>",
                MCP23008, 'MyXX', 0x30, i2c_bus_lgpio_h)

    if check_tnum('13c'):
        dotest ("Instantiation with malformed init_settings",
                "ValueError: <MyXX> Malformed init_settings - Received <whatever>",
                MCP23008, 'MyXX', 0x20, i2c_bus_lgpio_h, init_settings='whatever')

    if check_tnum('13d'):
        dotest ("Instantiation with invalid register name",
                "ValueError: <MyXX> Invalid register name - Received <IODIRx>",
                MCP23008, 'MyXX', 0x20, i2c_bus_lgpio_h, init_settings={'IODIRx': 0x1FF})

    if check_tnum('13e'):
        dotest ("Instantiation with illegal register value",
                "ValueError: <MyXX> <IODIR> init_settings illegal value - Received <511>",
                MCP23008, 'MyXX', 0x20, i2c_bus_lgpio_h, init_settings={'IODIR': 0x1FF})

    if check_tnum('13f'):
        dotest ("Instantiation with illegal register value",
                "ValueError: <MyXX> <IODIR> init_settings illegal value - Received <[5]>",
                MCP23008, 'MyXX', 0x20, i2c_bus_lgpio_h, init_settings={'IODIR': [5]})

    if check_tnum('13g'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("Instantiate unavailable device - smbus",
                "OSError: <MyXX> I2C communication error",
                MCP23008, 'MyXX', 0x20, i2c_bus_smbus_h)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)
        
    if check_tnum('13h'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("Instantiate unavailable device - lgpio",
                "OSError: <MyXX> I2C communication error",
                MCP23008, 'MyXX', 0x20, i2c_bus_lgpio_h)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)
        

    #-------------------------------------------------------------------------
    # set_registers error cases
    if check_tnum('14a'):
        dotest ("Malformed reg_dict", "ValueError: <IO_device> Malformed reg_dict - Received <whatever>",
                MCP23008_IO_lgpio_h.set_registers, reg_dict='whatever')

    if check_tnum('14b'):
        dotest ("Invalid register name", "ValueError: <IO_device> Invalid register name - Received <IODIRx>",
                MCP23008_IO_lgpio_h.set_registers, reg_dict={'IODIRx': 0x1FF})

    if check_tnum('14c'):
        dotest ("Illegal register value", "ValueError: <IO_device> <IODIR> Illegal value - Received <511>",
                MCP23008_IO_lgpio_h.set_registers, reg_dict={'IODIR': 0x1FF})

    if check_tnum('14d'):
        dotest ("Illegal register value", "ValueError: <IO_device> <IODIR> Illegal value - Received <[5]>",
                MCP23008_IO_lgpio_h.set_registers, reg_dict={'IODIR': [5]})

    if check_tnum('14e'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("Unavailable device - smbus", "-256",
                MCP23008_IO_smbus_h.set_registers, reg_dict={'IODIR': 0x55})
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)
        
    if check_tnum('14f'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("Unavailable device - lgpio", "-256",
                MCP23008_IO_lgpio_h.set_registers, reg_dict={'IODIR': 0x55})
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)
        


    #-------------------------------------------------------------------------
    # set_bits error cases
    if check_tnum('15a'):
        dotest ("Invalid register name", "ValueError: <IO_device> Invalid register name - Received <IODIRx>",
                MCP23008_IO_lgpio_h.set_bits, reg_name='IODIRx', bits=0x1FF, mask=0x1FF)

    if check_tnum('15b'):
        dotest ("Illegal bits value", "ValueError: <IO_device> Invalid bits value - Received <511>",
                MCP23008_IO_lgpio_h.set_bits, reg_name='IODIR', bits=0x1FF, mask=0x1FF)

    if check_tnum('15c'):
        dotest ("Illegal mask value", "ValueError: <IO_device> Invalid mask value - Received <511>",
                MCP23008_IO_lgpio_h.set_bits, reg_name='IODIR', bits=0xFF, mask=0x1FF)

    if check_tnum('15d'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("Unavailable device - smbus", "-256",
                MCP23008_IO_smbus_h.set_bits, reg_name='IODIR', bits=0xFF, mask=0xFF)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)
        
    if check_tnum('15e'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("Unavailable device - lgpio", "-256",
                MCP23008_IO_lgpio_h.set_bits, reg_name='IODIR', bits=0xFF, mask=0xFF)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)
        

    #-------------------------------------------------------------------------
    # registers_dump I2C error cases
    if check_tnum('16a'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("registers_dump() Unavailable device - smbus", "-256",
                MCP23008_IO_smbus_h.registers_dump)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)

    if check_tnum('16b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("registers_dump() Unavailable device - lgpio", "-256",
                MCP23008_IO_lgpio_h.registers_dump)
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)


    #-------------------------------------------------------------------------
    # read_reg I2C error cases
    if check_tnum('17a'):
        dotest ("Invalid register name", "ValueError: <IO_device> Invalid register name - Received <IODIRx>",
                MCP23008_IO_lgpio_h.read_reg, reg_name='IODIRx')

    if check_tnum('17b'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("read_reg() Unavailable device - smbus", "-256",
                MCP23008_IO_smbus_h.read_reg, reg_name='IODIR')
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)

    if check_tnum('17c'):
        logging.info (f"------------------- setups for the following test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg('0')
        dotest ("registers_dump() Unavailable device - lgpio", "-256",
                MCP23008_IO_lgpio_h.read_reg, reg_name='IODIR')
        logging.info (f"------------------- cleanup after test <{tnum}> -------------------")
        pca9548_irrBd_lgpio_h.write_control_reg(PCA_IRRBD_MCP_IO_CH)



    #-------------------------------------------------------------------------
    # Development/testing/debug
    if check_tnum('50', include0=False):
        def func():
            xx = MCP23008('My_MCP23008', 0x20, i2c_bus_lgpio_h,
                          init_settings={'IODIR': 0b11110000, 'GPPU': 0b11110000, 'OLAT': 0b00000000})
        dotest ("Clear outputs", "None", func)



    logging.warning (f"\n\n---- Cleanup --------------------------------------------------------")

    i2c_bus_rgpio_h.pi_i2c_close()
    r_sbc.stop()

    i2c_bus_lgpio_h.pi_i2c_close()
    i2c_bus_smbus_h.pi_i2c_close()
