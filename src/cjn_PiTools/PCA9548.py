#!/usr/bin/env python3
"""PCA9548 I2C port expander library for Raspberry Pi
"""
#==========================================================
#
#  Chris Nelson, Copyright 2026
#
#==========================================================

import sys
from cjnfuncs.core              import set_toolname, setuplogging, logging, set_logging_level
from .shared import I2C_ERROR

TOOLNAME =  'PCA9548'
PCA9548_ADDRS = [0x70, 0x71, 0x72, 0x73, 0x74, 0x75, 0x76, 0x77]

PCA9548_logger = logging.getLogger('cjn_PiTools.PCA9548')

#=====================================================================================
#=====================================================================================
#  C l a s s   P C A 9 5 4 8
#=====================================================================================
#=====================================================================================

class PCA9548:
    """
## Class PCA9548 (device_name, device_addr, pi_i2c_bus_handle) - PCA9548 I2C port expander library for Raspberry Pi

Create a PCA9548 device instance

### Args
`device_name` (str)
- User defined name for this instance, e.g., 'PCA9548'

`device_addr` (int)
- I2C bus address for this instance, e.g., 0x70
- Must be in the range of 0x70 to 0x77

`pi_i2c_bus_handle` (cjn_PiTools.shared.pi_i2c instance)
- Get an instance handle in the tools script code and pass it to this device instantiation

`monitor_ch` (int or str, default int 0)
- Setting the `monitor_ch` enables channel(s) to alway be enabled, and thus available for monitoring bus activity
- See `write_control_reg(write_value)` for allowed values


### Class instance variables
`device_name` (str)
- As from instantiation

`device_addr` (int)
- As from instantiation

`channel_enable_bitmap` (int)
- Current mask of enabled channels (1=enabled) - value range 0x00 to 0xFF

`monitor_ch_bitmap` (int)
- Decoded `monitor_ch` bitmap from instantiation


### Returns
- Handle to the PCA9548 instance on success
- Raises ValueError if args checks fail


### Behaviors and rules
- The device is not initialized, and need not be accessible, at instantiation (the control register is not set).
- Debug logging may be enabled in the tool script code by setting this module's logging level:

        logging.getLogger('cjn_PiTools.PCA9548').setLevel(logging.DEBUG)

    """
    def __init__ (self, device_name, device_addr, pi_i2c_bus_handle, monitor_ch=0x00):
        self.device_name =          device_name
        self.device_addr =          device_addr
        self.pi_i2c_bus_handle =    pi_i2c_bus_handle
        self.monitor_ch_bitmap =    0x00

        if not isinstance (self.device_name, str):
            raise ValueError (f"PCA9548 device.name must be str, received <{device_name}>")

        if self.device_addr not in PCA9548_ADDRS:
            raise ValueError (f"<{self.device_name}> PCA9548 device.addr must be 0x70 - 0x77, received <0x{device_addr:0>x}>")

        api = 'smbus'  if self.pi_i2c_bus_handle.api == 'smbus'  else 'l/rgpio'

        if monitor_ch:
            self.monitor_ch_bitmap =    self._build_bitmap(monitor_ch)
        PCA9548_logger.debug (f"<{self.device_name}> New PCA9548 device defined at addr <0x{self.device_addr:0>2x}> using api <{api}> on i2c bus <{self.pi_i2c_bus_handle.i2c_bus_num}>, Monitor channel(s) enabled: <{self._bitmap_to_channel_str(self.monitor_ch_bitmap)}>")


    #=====================================================================================
    #=====================================================================================
    #  w r i t e _ c o n t r o l _ r e g
    #=====================================================================================
    #=====================================================================================

    def write_control_reg (self, write_value):
        """
## write_control_reg (write_value) - Set the control register channel enable mask to the new write_value

***PCA9548 class member function***

The `write_value` is written to the control register and saved in `channel_enable_bitmap`


### Args
`write_value` (int or str)
- Value to be applied to the control register - resolves to between 0x00 and 0xFF
  - If int value:  Used directly as the channel enable mask
  - If str '-1':  Sets the channel enable mask to 0x00 (no channels enabled)
  - If str '0' to '7': Enables the individual channel, and disables all others, e.g., '2' resolves to 0b00000100
- The resolved value is also saved to the instance variable `channel_enable_bitmap`


### Returns
- `channel_enable_bitmap` value on success
- I2C_ERROR if unable to write to the control register
- Raises ValueError if `write_value` is not valid
        """
        channel_enable_bitmap = self._build_bitmap(write_value) | self.monitor_ch_bitmap

        if PCA9548_logger.isEnabledFor(logging.INFO):
            PCA9548_logger.info (f"<{self.device_name}> ***** write_control_reg()  New mask:    <0b{channel_enable_bitmap:0>8b}>, channels <{self._bitmap_to_channel_str(channel_enable_bitmap)}>")

        try:
            self.pi_i2c_bus_handle.i2c_write_byte(self.device_addr, channel_enable_bitmap)
            self.channel_enable_bitmap = channel_enable_bitmap
        except Exception as e:
            PCA9548_logger.debug (f"<{self.device_name}> exception:  {type(e).__name__}: {e}")
            return I2C_ERROR

        return channel_enable_bitmap


    #=====================================================================================
    #=====================================================================================
    #  r e a d _ c o n t r o l _ r e g
    #=====================================================================================
    #=====================================================================================

    def read_control_reg (self):
        """
## read_control_reg () - Get the current channel enable mask from the control register

***PCA9548 class member function***


### Returns
- Current control register value on success
- I2C_ERROR if unable to read from the control register
        """
        try:
            current_ch_enable_mask = self.pi_i2c_bus_handle.i2c_read_byte(self.device_addr)
            if current_ch_enable_mask < 0x00:
                PCA9548_logger.debug (f"<{self.device_name}> error code:  <{current_ch_enable_mask}>")
                return I2C_ERROR
            
        except Exception as e:
            PCA9548_logger.debug (f"<{self.device_name}> exception:  {type(e).__name__}: {e}")
            return I2C_ERROR

        if PCA9548_logger.isEnabledFor(logging.INFO):
            PCA9548_logger.info (f"<{self.device_name}> ***** read_control_reg()  Current mask: <0b{current_ch_enable_mask:0>8b}>, channels <{self._bitmap_to_channel_str(current_ch_enable_mask)}>")

        return current_ch_enable_mask



    #=====================================================================================
    #=====================================================================================
    #  private functions
    #=====================================================================================
    #=====================================================================================

    def _build_bitmap (self, channel_value):
        """
        Accepts channel_value
            int 0x00 to 0xFF:  Set channels per bit mask
            str -1:  Unset all channels (same as int 0x00)
            str 0-7:  Set individual channel

        Returns int value in range 0x00 to 0xFF
        Raises ValueError if channel_value cannot be converted to int between -1 to 7
        """

        if isinstance(channel_value, int):
            if channel_value < 0x00  or  channel_value > 0xFF:
                raise ValueError (f"<{self.device_name}> channel_value (int) must be int range 0x00 to 0xFF - received <{channel_value}> / <0x{channel_value:0>2x}>")
            return channel_value
        
        if isinstance(channel_value, str):  # Raises ValueError if not a valid int
            xx = int(channel_value)

            if xx < -1  or  xx > 7:
                raise ValueError (f"<{self.device_name}> channel_value (str) must be int range -1 to 7 - received <{channel_value}>")
            
            if xx == -1:
                return 0x00
            else:
                return 0x01 << int(xx)
            

    def _bitmap_to_channel_str(self, bit_mask):
        """
        returns str of enabled channels for logging
        e.g., 0b00000101 returns '0 2'
        """
        ch_str = ''
        bit_mask_str = f"{bit_mask:0>8b}"
        for x in range(0, 8):
            if bit_mask_str[7-x] == '1':
                ch_str += str(x) + ' '
        return ch_str[:-1]     # trim trailing space



#=====================================================================================
#=====================================================================================
#  c l i
#=====================================================================================
#=====================================================================================

def cli():
    """PCA9548 set/get channel setting for Raspberry Pi

Mask values for set command
    0-7 enables that specific channel
    -1 sets the control register to 0b00000000 (no channels enabled)
    0xNN or 0bNNNNNNN sets the control register to this specific bit_mask (range 0x00 to 0xFF)
"""

    import argparse
    import sys
    import importlib.metadata
    __version__ = importlib.metadata.version(__package__ or __name__)

    from cjn_PiTools.shared import pi_i2c


    PCA9548_NAME_DEF =  'PCA9548'
    PCA9548_ADDRS_STR = ['0x70', '0x71', '0x72', '0x73', '0x74', '0x75', '0x76', '0x77']
    API_DEF =           'rgpio'
    HOST_DEF =          'localhost'
    PORT_DEF =          '8889'


    parser = argparse.ArgumentParser(description=cli.__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('Command', choices=['set', 'get'],
                        help=f"Operation command:  set or get")
    parser.add_argument('Address', choices=PCA9548_ADDRS_STR,
                        help=f"I2C address of PCA9548 device 0x70 - 0x77")
    parser.add_argument('Mask', nargs='?',
                        help=f"Set control register to this value (required for set operation)")

    parser.add_argument('-n', '--name', default=PCA9548_NAME_DEF,
                        help=f"PCA9548 device/function name (default {PCA9548_NAME_DEF})")
    parser.add_argument('-A', '--api', choices=['smbus', 'lgpio', 'rgpio'], default=API_DEF,
                        help=f"Which API mode to use (default {API_DEF})")
    parser.add_argument('-H', '--host', default=HOST_DEF,
                        help=f"rgpio api target host (default {HOST_DEF})")
    parser.add_argument('-p', '--port', type=int, default=PORT_DEF,
                        help=f"rgpio api target host port number (default {PORT_DEF})")

    parser.add_argument('-v', '--verbose', action='count', default=0,
                        help="Print debug-level status and activity messages")
    parser.add_argument('-V', '--version', action='version', version='%(prog)s ' + __version__,
                        help="Print version number and exit")
    args = parser.parse_args()

    set_toolname(TOOLNAME)
    setuplogging(ConsoleLogFormat="{module:>35}.{funcName:30} - {levelname:>8}:  {message}")   
    set_logging_level([logging.INFO,    logging.INFO, logging.DEBUG][args.verbose], logger_name='cjn_PiTools.PCA9548')
    set_logging_level([logging.WARNING, logging.INFO, logging.DEBUG][args.verbose], logger_name='cjn_PiTools.shared')


    # Set up interface/api
    address = int (args.Address, 16)

    if args.api == 'rgpio':
        import rgpio
        api =           rgpio.sbc(host=args.host, port=args.port)
    elif args.api == 'lgpio':
        import lgpio as api
    else:
        api =           'smbus'

    pi_i2c_bus_h =      pi_i2c(api)
    PCA9548_instance =  PCA9548(args.name, address, pi_i2c_bus_h)


    # Commands
    if args.Command == 'set':
        if args.Mask is None:
            logging.error (f"Mask value required for set command - Aborting")
            sys.exit(1)
        try:
            mask = args.Mask
            if args.Mask.startswith('0x'):
                mask = int (mask, 16)
            elif args.Mask.startswith('0b'):
                mask = int (mask, 2)
            if isinstance(mask, int)  and  (mask < 0x00  or  mask > 0xFF):
                raise ValueError ("Hex or binary value out of range 0x00 to 0xFF")
        except Exception as e:
            logging.error (f"Illegal Mask value - received <{args.Mask}> - Aborting\n  {type(e).__name__}: {e}")
            sys.exit(1)
        
        PCA9548_instance.write_control_reg(mask)


    if args.Command == 'get':
        PCA9548_instance.read_control_reg()


    # Cleanup
    pi_i2c_bus_h.pi_i2c_close()

    if args.api == 'rgpio':
        api.stop()


if __name__ == '__main__':
    sys.exit(cli())
