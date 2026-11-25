#!/usr/bin/env python3
"""DS18B20 library/driver for Raspberry Pi using the w1_therm kernel driver
"""

#==========================================================
#
#  Chris Nelson, Copyright 2024 - 2026
#
#==========================================================

import importlib.metadata
__version__ = importlib.metadata.version(__package__ or __name__)

import os
import sys
import logging
from pathlib import Path

from cjnfuncs.core  import set_toolname
from .shared        import READ_ERROR, CRC_ERROR, CtoF, CtoK

# Configs / Constants
TOOLNAME =      'DS18B20'
ALARM_MIN =     -55
ALARM_MAX =     125
w1_root_path =  Path('/sys/bus/w1/devices/')


ds18b20_logger = logging.getLogger('cjn_PiTools.DS18B20')


#=====================================================================================
#=====================================================================================
#  C l a s s   D S 1 8 B 2 0
#=====================================================================================
#=====================================================================================

class DS18B20:
    """
## Class DS18B20 (device_id, device_name='DS18B20') - DS18B20 temperature sensor library/driver for Raspberry Pi using the w1_therm kernel driver

Create an DS18B20 device instance

### Parameters
`device_id` (str)
- As listed in /sys/bus/w1/devices/, eg '28-0b228004203c'

`device_name` (str, default 'DS18B20')
- User friendly name for the sensor


### Class instance variables

`device_id` (str)
- device_id from sensor instantiation

`device_name` (str, default 'DS18B20')
- device_name from sensor instantiation

`sensor_path` (Path)
- full pathlib path to the sensor directory

`bus_master_path` (Path)
- full pathlib path to the w1 bus master for the sensor


### Behaviors and rules
- *__The initW1buses module should be run at boot, which will make all interfaces to these sensors controllable by non-root users.__*
- Debug logging from this module may be enabled in the tool script code by setting this module's logging level:

    logging.getLogger('cjn_PiTools.DS18B20').setLevel(logging.DEBUG)
    """

    def __init__(self, device_id, device_name='DS18B20'):
        self.device_id =        device_id
        self.device_name =      device_name
        self.sensor_path =      w1_root_path / device_id
        self.bus_master_path =  w1_root_path / (os.readlink(self.sensor_path).replace('../../../devices/', '').split('/')[0])


#=====================================================================================
#=====================================================================================
#  r e a d _ t e m p e r a t u r e
#=====================================================================================
#=====================================================================================

    def read_temperature(self, tempunits='C'):
        """
## read_temperature (tempunits='C') - Return the temperature from the w1_slave file, with CRC check

***DS18B20 class member function***


### Args
`tempunits` (str, default 'C')
- Must be 'C', 'F' or 'K' (case insensitive), else ValueError is raised


### Returns
- (float) Temperature in tempunits
- (int) -255:  CRC_ERROR
- (int) -256:  READ_ERROR
- Raises `ValueError` if `tempunits` is not valid
        """

        try:
            w1_slave_text = (self.sensor_path / 'w1_slave').read_text()
                # 8d 01 32 ce 7f ff 7f 10 03 : crc=03 YES
                # 8d 01 32 ce 7f ff 7f 10 03 t=24812
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> w1_slave file content:\n{w1_slave_text[:-1]}")    # trim off trailing '\n'
        except Exception as e:
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> w1_slave read failed.\n  {e}")
            return READ_ERROR

        if 'YES' not in w1_slave_text:
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> w1_slave read CRC failed")
            return CRC_ERROR
        
        try:
            temp = w1_slave_text.split('\n')[1].split('t=')[1]
            temp = float(temp) / 1000
        except Exception as e:
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> failed extracting temperature from w1_slave.\n  {e}")
            return READ_ERROR

        _tempunits = tempunits.lower()
        if _tempunits == 'f':
            temp = CtoF(temp)
        elif _tempunits == 'k':
            temp = CtoK(temp)
        elif _tempunits == 'c':
            pass
        else:
            raise ValueError (f"<{self.device_id} / {self.device_name}> tempunits must be 'C', 'F', or 'K' - received <{tempunits}>")

        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Temperature:  {temp:7.3f} {tempunits}")
        return temp


#=====================================================================================
#=====================================================================================
#  b u l k _ c o n v e r t _ t r i g g e r
#=====================================================================================
#=====================================================================================

    def bulk_convert_trigger(self):
        """
## bulk_convert_trigger () - Trigger parallel temp conversions for all sensors on this sensor's bus

***DS18B20 class member function***

Install the `initW1buses.service` to run at boot to set write permission on the therm_bulk_read file.

Follow with calls to `<sensor>.read_temperature2()` for each sensor on the bus.


### Returns
- (int) 1 on successful trigger.  Returns after the parallel conversion time of all sensors on the bus.
- (int) 0 if trigger was not successful
- (int) -1 if at least one sensor is still in conversion
- Raises PermissionError if unable to write to the therm_bulk_read file
        """
        # https://docs.kernel.org/w1/slaves/w1_therm.html
        # A bulk read of all devices on the bus could be done writing trigger to therm_bulk_read 
        # entry at w1_bus_master level. This will send the convert command to all devices on the 
        # bus, and if parasite powered devices are detected on the bus (and strong pullup is enabled 
        # in the module), it will drive the line high during the longer conversion time required 
        # by parasited powered device on the line. Reading therm_bulk_read will return 0 if no bulk 
        # conversion pending, -1 if at least one sensor still in conversion, 1 if conversion is 
        # complete but at least one sensor value has not been read yet. Result temperature is then 
        # accessed by reading the temperature entry of each device, which may return empty if 
        # conversion is still in progress. Note that if a bulk read is sent but one sensor is not 
        # read immediately, the next access to temperature on this device will return the 
        # temperature measured at the time of issue of the bulk read command (not the current 
        # temperature).

        therm_bulk_read_file = self.bus_master_path / 'therm_bulk_read'
        try:
            therm_bulk_read_file.write_text('trigger\n')
        except Exception as e:
            ds18b20_logger.warning (f"Failed to trigger the sensors bulk conversion.  Usually this is caused by no user permission for the therm_bulk_read file.  See instructions.\n  {type(e).__name__}: {e}")
            raise
        ds18b20_logger.debug ("therm_bulk_read triggered")
        return self.bulk_convert_status()


#=====================================================================================
#=====================================================================================
#  b u l k _ c o n v e r t _ s t a t u s
#=====================================================================================
#=====================================================================================

    def bulk_convert_status(self):
        """
## bulk_convert_status () - Return the status of bulk/parallel sensor conversions and reading on this sensor's bus

***DS18B20 class member function***

### Returns
- (int) 1 if any sensor on this sensor's bus has not yet been read with `read_temperature2()`
- (int) 0 if all sensors on this sensor's bus have been read
- (int) -1 if at least one sensor is still in conversion
        """
        therm_bulk_read_file = self.bus_master_path / 'therm_bulk_read'
        status = int(therm_bulk_read_file.read_text()[:-1])
        ds18b20_logger.debug (f"therm_bulk_read status  {status}")
        return status


#=====================================================================================
#=====================================================================================
#  r e a d _ t e m p e r a t u r e 2
#=====================================================================================
#=====================================================================================

    def read_temperature2(self, tempunits='C'):
        """
## read_temperature2 (tempunits='C') - Return the temperature from temperature file - used with bulk_convert_trigger()

***DS18B20 class member function***

If a bulk_convert_trigger() was previously executed, return the previously captured temperature, else take
and return a new measurement.  No CRC check is possible.


### Args
`tempunits` (str, default 'C')
- Must be 'C', 'F' or 'K' (case insensitive), else ValueError is raised


### Returns
- (float) Temperature in tempunits
- (int) -256:  READ_ERROR
- Raises `ValueError` if `tempunits` is not valid
        """

        try:
            temperature = (self.sensor_path / 'temperature').read_text()
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> temperature file content:  {temperature[:-1]}")
        except Exception as e:
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> temperature read failed.\n  {e}")
            return READ_ERROR

        try:
            temp = float(temperature) / 1000
        except Exception as e:
            ds18b20_logger.debug(f"<{self.device_id} / {self.device_name}> failed extracting temperature from temperature file.\n  {e}")
            return READ_ERROR

        _tempunits = tempunits.lower()
        if _tempunits == 'f':
            temp = CtoF(temp)
        elif _tempunits == 'k':
            temp = CtoK(temp)
        elif _tempunits == 'c':
            pass
        else:
            raise ValueError (f"<{self.device_id} / {self.device_name}> tempunits must be 'C', 'F', or 'K' - received <{tempunits}>")

        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Temperature:  {temp:7.3f} {tempunits}")
        return temp


#=====================================================================================
#=====================================================================================
#  r e a d _ s c r a t c h p a d
#=====================================================================================
#=====================================================================================

    def read_scratchpad(self):
        """
## read_scratchpad () - Forces a new temperature conversion and returns the w1_slave file line 1

***DS18B20 class member function***

With debug logging, logs full w1_slave file, temperature (bytes 0 & 1), TH and TL (bytes 2 & 3), and resolution in the configuration register (byte 4).

### Returns
- (str) Just line 1 (9 bytes and CRC calc/confirmation) from the w1_slave file (not the second line which include 't=xxxxx')
- (int) -256:  READ_ERROR
        """
        try:
            w1_slave_text = (self.sensor_path / 'w1_slave').read_text()
                # 8d 01 32 ce 7f ff 7f 10 03 : crc=03 YES
                # 8d 01 32 ce 7f ff 7f 10 03 t=24812
            ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> w1_slave file content:\n{w1_slave_text[:-1]}")
        except:
            ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> w1_slave file read failed")
            return READ_ERROR
        
        line = w1_slave_text.split('\n')[0].split()

        # Decode temperature bytes 0 and 1
        msB = int(line[1], base=16)
        lsB = int(line[0], base=16)
        temp_bytes = ((msB & 0x07) << 8) + lsB
        tempC = (float(temp_bytes)/16-128)  if msB & 0x80  else (temp_bytes/16)
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> temperature code:  {line[1]} {line[0]}  {tempC:7.3f} C,  {CtoF(tempC):7.3f} F,  {CtoK(tempC):7.3f} K")

        # Decode TH and TL bytes 2 and 3
        TH_byte = int(line[2], base=16)
        TH = -(TL_byte & 0x7f)-128  if TH_byte & 0x80  else TH_byte
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> High alarm limit:  {line[2]}     {TH:3} C,      {CtoF(TH):7.3f} F,  {CtoK(TH):7.3f} K")
        TL_byte = int(line[3], base=16)
        TL = (TL_byte & 0x7f)-128  if TL_byte & 0x80  else TL_byte
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Low  alarm limit:  {line[3]}     {TL:3} C,      {CtoF(TL):7.3f} F,  {CtoK(TL):7.3f} K")

        # Decode resolution code from configuration register
        resolution = (int(line[4], base=16) >> 5) + 9
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Resolution:        {line[4]}      {resolution}")

        # Log paths
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Sensor root directory:     {self.sensor_path}")
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Bus master root directory: {self.bus_master_path}")

        return line


#=====================================================================================
#=====================================================================================
#  g e t _ r e s o l u t i o n
#=====================================================================================
#=====================================================================================

    def get_resolution(self):
        """
## get_resolution () - Return the current resolution setting in the configuration register

***DS18B20 class member function***

### Returns
- (int) Current resolution setting in the configuration register, eg 12
        """
        resolution = int(((self.sensor_path / 'resolution')).read_text()[:-1])
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Current resolution setting:    {resolution}")
        return resolution
    

#=====================================================================================
#=====================================================================================
#  s e t _ r e s o l u t i o n
#=====================================================================================
#=====================================================================================

    def set_resolution(self, resolution):
        """
## set_resolution (resolution) - Set the configuration register resolution field

Install the `initW1buses.service` to run at boot to set write permission on the resolution file.

***DS18B20 class member function***

### Args
`resolution` (int or str)
- 9, 10, 11, or 12

### Returns
- (int) New resolution setting, eg 12
- Raises PermissionError if unable to write to the resolution file
- Raises `ValueError` if `resolution` value is not valid
        """
        try:
            resolution = str(resolution)
        except:
            raise ValueError (f"<{self.device_id} / {self.device_name}> resolution value must be int or str 9, 10, 11 or 12 - received <{resolution}>")
        if resolution not in ['9', '10', '11', '12']:
            raise ValueError (f"<{self.device_id} / {self.device_name}> resolution value must be int or str 9, 10, 11 or 12 - received <{resolution}>")
        (self.sensor_path / 'resolution').write_text(resolution)
        return self.get_resolution()


#=====================================================================================
#=====================================================================================
#  g e t _ a l a r m _ t e m p s
#=====================================================================================
#=====================================================================================

    def get_alarm_temps(self):
        """
## get_alarm_temps () - Return the current <TH TL> alarm threshold settings

***DS18B20 class member function***

### Returns
- (str) Current <TL TH> alarm settings pair, eg '-15 20'
- Values are in degrees C
        """

        alarm_temps = ((self.sensor_path / 'alarms')).read_text()[:-1]
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Current alarm TL TH settings:  {alarm_temps}")
        return alarm_temps
    

#=====================================================================================
#=====================================================================================
#  s e t _ a l a r m _ t e m p s
#=====================================================================================
#=====================================================================================

    def set_alarm_temps(self, TL, TH):
        """
## set_alarm_temps (TL, TH) - Set the alarm threshold TL and TH registers

***DS18B20 class member function***

Values must be between -55C and +125C.  w1_therm sets TL to the lower of the two passed-in temps, TH to the higher.

Install the `initW1buses.service` to run at boot to set write permission on the alarms file.


### Parameters
`TL` (int or str)
- Low temp alarm threshold in degrees C

`TH` (int or str)
- High temp alarm threshold in degrees C

### Returns
- (str) The newly set <TL TH> alarm settings pair, eg '-15 20'
- Raises `ValueError` if TL or TH value is not valid or out of range
- Raises PermissionError if unable to write to the alarms file


        """

        try:
            TL = int(TL)
        except:
            raise ValueError (f"<{self.device_id} / {self.device_name}> alarm temps must be int or str values between {ALARM_MIN} C and {ALARM_MAX} C - received <{TL}, {TH}>")
        if TL < ALARM_MIN or TL > ALARM_MAX:
            raise ValueError (f"<{self.device_id} / {self.device_name}> alarm temps must be int or str values between {ALARM_MIN} C and {ALARM_MAX} C - received <{TL}, {TH}>")
        try:
            TH = int(TH)
        except:
            raise ValueError (f"<{self.device_id} / {self.device_name}> alarm temps must be int or str values between {ALARM_MIN} C and {ALARM_MAX} C - received <{TL}, {TH}>")
        if TH < ALARM_MIN or TH > ALARM_MAX:
            raise ValueError (f"<{self.device_id} / {self.device_name}> alarm temps must be int or str values between {ALARM_MIN} C and {ALARM_MAX} C - received <{TL}, {TH}>")
        alarm_temps = f"{str(TL)} {str(TH)}"
        (self.sensor_path / 'alarms').write_text(alarm_temps)
        return self.get_alarm_temps()


#=====================================================================================
#=====================================================================================
#  g e t _ c o n v _ t i m e
#=====================================================================================
#=====================================================================================

    def get_conv_time(self):
        """
## get_conv_time () - Return the current conversion time setting

***DS18B20 class member function***

### Returns
- (int) Currently set conversion time in milliseconds, eg 750
        """
        conv_time = int(((self.sensor_path / 'conv_time')).read_text()[:-1])
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> Current conversion time:   {conv_time}")
        return conv_time


#=====================================================================================
#=====================================================================================
#  s e t _ c o n v _ t i m e
#=====================================================================================
#=====================================================================================

    def set_conv_time(self, conv_setting):
        r"""
## set_conv_time (conv_setting) - Set the conversion time for temperature measurements

***DS18B20 class member function***

Install the `initW1buses.service` to run at boot to set write permission on the conv_time file.


### Args
`conv_setting` (int or str)
- 0: Set the default conversion time from the datasheet based on the current resolution (eg 750ms for 12-bit resolution)
- 1: Trigger measurement of the actual required conversion time, and set future conversions
  to the measured time.  Note that this value is guardbanded 20% higher than the actual measured
  time, and thus may be higher than the specification time.
- \>1: Set conversion time to `conv_setting`, resolution milliseconds

### Returns
- (int) Currently set conversion time in milliseconds as a result of the `conv_setting` operation
- Raises PermissionError if unable to write to the conf_time file
- Raises `ValueError` if `conv_setting` value is not valid
        """
        try:
            conv_setting = int(conv_setting)
        except:
            raise ValueError (f"<{self.device_id} / {self.device_name}> conv_setting value must be int or str => 0")
        if conv_setting < 0:
            raise ValueError (f"<{self.device_id} / {self.device_name}> conv_setting value must be int or str => 0")
        (self.sensor_path / 'conv_time').write_text(str(conv_setting))
        return self.get_conv_time()


#=====================================================================================
#=====================================================================================
#  g e t _ e x t _ p o w e r
#=====================================================================================
#=====================================================================================

    def get_ext_power(self):
        """
## get_ext_power () - Return the external power status

***DS18B20 class member function***

### Returns
- (int) 0: Parasitic powered
- (int) 1: Externally powered
        """
        ext_power = int(((self.sensor_path / 'ext_power')).read_text()[:-1])
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> External power status:     {ext_power}")
        return ext_power


#=====================================================================================
#=====================================================================================
#  c o p y _ s c r a t c h p a d
#=====================================================================================
#=====================================================================================

    def copy_scratchpad(self):
        """
## copy_scratchpad () - write scratchpad TH, TL, and resolution to EEPROM

***DS18B20 class member function***

Install the `initW1buses.service` to run at boot to set write permission on the eeprom_cmd file.


### Returns
- None
- Raises PermissionError if unable to write to the eeprom_cmd file
        """
        (self.sensor_path / 'eeprom_cmd').write_text('save\n')
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> scratchpad saved to EEPROM")
    

#=====================================================================================
#=====================================================================================
#  r e c a l l _ E 2
#=====================================================================================
#=====================================================================================

    def recall_E2(self):
        """
## recall_E2 () - Restore EEPROM TH, TL, and resolution to scratchpad

***DS18B20 class member function***

Install the `initW1buses.service` to run at boot to set write permission on the eeprom_cmd file.


### Returns
- None
- Raises PermissionError if unable to write to the eeprom_cmd file
        """
        (self.sensor_path / 'eeprom_cmd').write_text('restore\n')
        ds18b20_logger.debug (f"<{self.device_id} / {self.device_name}> EEPROM restored to scratchpad")



#=====================================================================================
#=====================================================================================
#  c l i
#=====================================================================================
#=====================================================================================

def cli():
    """DS18B20 driver and CLI/demo for Raspberry Pi

Modes:
    0:  Dump info for all sensors (-m 0)  (DeviceID is optional & ignored for mode 0 only)
    1:  Get current temp (<DeviceID> -m 1)
    2:  Read scratchpad (<DeviceID> -m 2)
    3:  Get current resolution (<DeviceID> -m 3)
    4:  Set resolution (<DeviceID> -m 4 -r 9)
    5:  Get current alarm temps (<DeviceID> -m 5)
    6:  Set alarm temps (<DeviceID> -m 6 -L 20 -H 30)
    7:  Send bulk_convert_trigger (<DeviceID> -m 7)
    8:  Save scratchpad to EEPROM (<DeviceID> -m 8)
    9:  Restore EEPROM to scratchpad (<DeviceID> -m 9)
    10: Get current conversion time (<DeviceID> -m 10)
    11: Set conversion time or start measurement (<DeviceID> -m 11 -c 1)
    12: Get parasitic/external power status (<DeviceID> -m 12)

    20: Minimal example for README (<DeviceID> -m 20)
    21: Demonstrate saving alarm/resolution to EEPROM and restoring (<DeviceID> -m 21)
    22: Demonstrate bulk/parallel temperature conversions and sensor reads (<DeviceID> -m 22) (Supply the DeviceID of one of the sensors on the bus of interest.)
"""
    import time
    import argparse
    import datetime
    import sys
    import importlib.metadata
    __version__ = importlib.metadata.version(__package__ or __name__)

    set_toolname (TOOLNAME)

    DEFAULT_NAME = "DS18B20"

    parser = argparse.ArgumentParser(description=cli.__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('DeviceID', nargs='?', default='NOT-SPECIFIED',
                        help=f"ID of target device, eg 28-0b2280337113")
    parser.add_argument('-m', '--mode', type=int, default=0,
                        help=f"Test mode select (default 0, you probably also want -v or -vv)")
    parser.add_argument('-n', '--name', type=str, default=DEFAULT_NAME,
                        help=f"Name of the sensor to be displayed (default {DEFAULT_NAME})")
    parser.add_argument('-r', '--resolution', type=int, default=12,
                        help=f"Resolution value (9, 10, 11, or 12) to be set with --mode 4 (default 12)")
    parser.add_argument('-L', '--TL', type=int, default=-25,
                        help=f"TL alarm value (degrees C) to be set with --mode 6 (default -25)")
    parser.add_argument('-H', '--TH', type=int, default=50,
                        help=f"TH alarm value (degrees C) to be set with --mode 6 (default 50)")
    parser.add_argument('-c', '--conv-time', type=int, default=0,
                        help=f"Conversion time setting or trigger measurement operation  (default 0 - set to spec value)")

    parser.add_argument('-v', '--verbose', action='count', default=0,
                        help="Print info-level (-v) and debug-level (-vv) status and activity messages")
    parser.add_argument('-V', '--version', action='version', version='%(prog)s ' + __version__,
                        help="Print version number and exit")
    args = parser.parse_args()

    logging.getLogger().setLevel([logging.INFO, logging.INFO, logging.DEBUG][args.verbose])
    ds18b20_logger.setLevel([logging.WARNING, logging.INFO, logging.DEBUG][args.verbose])

    if args.mode == 0:                      # Dump info for all sensors (-m 0)  (DeviceID is optional, ignored)
        ds18b20_logger.setLevel(logging.DEBUG)
        sensor_list = sorted(w1_root_path.glob('28*'))
        for sens in sensor_list:
            sensor = DS18B20(sens.stem)
            logging.info (f"Sensor <{sens}> on bus master <{sensor.bus_master_path}>:")
            sensor.read_scratchpad()
            sensor.get_conv_time()
            sensor.get_ext_power()
        sys.exit()

    if args.DeviceID == 'NOT-SPECIFIED':
        logging.error (f"DeviceID must be specified for all modes but mode 0 - Aborting")
        sys.exit(1)

    sensor = DS18B20(args.DeviceID, args.name)

    if args.mode == 1:                      # Get current temp (-m 1)
        start_dt = datetime.datetime.now()
        temp = sensor.read_temperature()
        logging.info (f"<{temp:7.3f}> C  from read_temperature()  Elapsed time  {(datetime.datetime.now() - start_dt).total_seconds()}\n")
        temp = sensor.read_temperature(tempunits='F')
        logging.info (f"<{temp:7.3f}> F  from read_temperature()  Elapsed time  {(datetime.datetime.now() - start_dt).total_seconds()}\n")
        temp = sensor.read_temperature(tempunits='K')
        logging.info (f"<{temp:7.3f}> K  from read_temperature()  Elapsed time  {(datetime.datetime.now() - start_dt).total_seconds()}\n")
        temp = sensor.read_temperature2()
        logging.info (f"<{temp:7.3f}> C  from read_temperature2() Elapsed time  {(datetime.datetime.now() - start_dt).total_seconds()}\n")


    if args.mode == 2:                      # Read scratchpad (-m 2)
        logging.info (sensor.read_scratchpad())


    if args.mode == 3:                      # Get current resolution (-m 3)
        logging.info (sensor.get_resolution())


    if args.mode == 4:                      # Set resolution (-m 4 -r 9)
        logging.info (sensor.set_resolution(args.resolution))


    if args.mode == 5:                      # Get current alarm temps (-m 5)
        logging.info (sensor.get_alarm_temps())


    if args.mode == 6:                      # Set alarm temps (-m 6 -L 20 -H 30)
        logging.info (sensor.set_alarm_temps(args.TL, args.TH))


    if args.mode == 7:                      # Send bulk_convert_trigger (-m 7)
        logging.info (sensor.bulk_convert_trigger())


    if args.mode == 8:                      # Save scratchpad to EEPROM (-m 8)
        logging.info (sensor.copy_scratchpad())


    if args.mode == 9:                      # Restore EEPROM to scratchpad (-m 9)
        logging.info (sensor.recall_E2())


    if args.mode == 10:                     # Get current conversion time (-m 10)
        logging.info (sensor.get_conv_time())


    if args.mode == 11:                     # Set conversion time or start measurement (-m 11 -c 1)
        logging.info (sensor.set_conv_time(args.conv_time))

    if args.mode == 12:                     # Get parasitic/external power status (-m 12)
        logging.info (sensor.get_ext_power())


    if args.mode == 20:                     # Minimal example for README
        sensor = DS18B20(args.DeviceID, args.name)
        logging.info (f"Current temperature for sensor {sensor.device_name} / {sensor.device_id}:  {sensor.read_temperature(tempunits='F'):7.3f} F")


    if args.mode == 21:                     # Demonstrate saving alarm/resolution to EEPROM and restoring (-m 21)
        logging.info ("\n\nInitial state")
        sensor.read_scratchpad()

        logging.info ("\n\nSet scratchpad to alarms -5 +5 and resolution 9, then save to EEPROM")
        sensor.set_alarm_temps(-5, 5)
        sensor.set_resolution(9)
        sensor.read_scratchpad()
        sensor.copy_scratchpad()
        time.sleep(1)

        logging.info ("\n\nSet scratchpad to alarms -50 +50 and resolution 11")
        sensor.set_alarm_temps(-50, 50)
        sensor.set_resolution(11)
        sensor.read_scratchpad()

        logging.info ("\n\nRestore settings from EEPROM to scratchpad")
        sensor.recall_E2()
        time.sleep(1)
        sensor.read_scratchpad()

        logging.info ("\n\nReset to alarms 15 60 and resolution 12, save to EEPROM")
        sensor.set_alarm_temps(15, 60)
        sensor.set_resolution(12)
        sensor.copy_scratchpad()


    if args.mode == 22:                     # Demonstrate bulk/parallel temperature conversions and sensor reads (-m 22)
        slaves_on_this_bus = ((sensor.bus_master_path / 'w1_master_slaves').read_text()).split('\n')[:-1]   # Throw away last entry blank line
        print (f"Slaves on this bus: {slaves_on_this_bus}")

        start_dt = datetime.datetime.now()
        sensor.bulk_convert_trigger()
        logging.info (f"Elapsed time after bulk_convert_trigger:                     {(datetime.datetime.now() - start_dt).total_seconds()}\n")

        for slave in slaves_on_this_bus:
            _sensor = DS18B20(slave)
            logging.info (_sensor.read_temperature2())
            logging.info (f"Elapsed time after {slave} read:                     {(datetime.datetime.now() - start_dt).total_seconds()}")
            logging.info (f"Expecting <1> until last sensor read:                        {_sensor.bulk_convert_status()}\n")


if __name__ == '__main__':
    sys.exit(cli())
