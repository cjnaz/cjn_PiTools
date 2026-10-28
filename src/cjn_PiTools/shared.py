#!/usr/bin/env python3
"""Shared functions library for cjn_PiTools
"""

#==========================================================
#
#  Chris Nelson, Copyright 2026
#
#==========================================================

import importlib.metadata
__version__ = importlib.metadata.version(__package__ or __name__)

import math
import logging


I2C_ERROR =         -256
CRC_ERROR =         -255

shared_logger =     logging.getLogger('cjn_PiTools.shared')


#=====================================================================================
#=====================================================================================
#  C l a s s   p i _ i 2 c
#=====================================================================================
#=====================================================================================

class pi_i2c:
    """
## Class pi_i2c (api, bus_name='i2c_bus', i2c_bus_num=1) - Get a pi_i2c handle for the specified I2C bus and api

Supports 'smbus', lgpio, and rgpio api modes


### Args
`api` (str 'smbus', or an lgpio or rgpio.sbc handle)
- Pass str 'smbus' if using the smbus api
- For lgpio mode, pass `sbc` from `import lgpio as sbc`
- For rgpio mode, pass `sbc` returned from `sbc = rgpio.sbc()`

`bus_name` (str, default 'i2c_bus')
- This name is provided in logging from cjn_PiTools related i2c calls

`i2c_bus_num` (int 0 or 1, default 1)
- Bus 1 is the typical user I2C bus
- Bus 0 is often reserved for comm with HAT boards, but may be used as well
- `i2c_bus_num` is not validity checked


### Returns
- pi_i2c handle for I2C communication using the specified api and bus
    """

    def __init__(self, api, bus_name='i2c_bus', i2c_bus_num=1):
        global i2c_msg
        self.api =                  api
        self.bus_name =             bus_name
        self.i2c_bus_num =          i2c_bus_num
        
        self.i2c_device_handles =   {}

        if self.api == 'smbus':
            shared_logger.debug (f"Setting up bus <{self.bus_name}> in <smbus>   mode for i2c_bus_num <{self.i2c_bus_num}>")
            from smbus2.smbus2 import SMBus, i2c_msg
            self.smbus_handle = SMBus(self.i2c_bus_num)
        else:
            shared_logger.debug (f"Setting up bus <{self.bus_name}> in <l/rgpio> mode for i2c_bus_num <{self.i2c_bus_num}>")


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ w r i t e _ d e v i c e
    #=====================================================================================
    #=====================================================================================

    def i2c_write_device (self, addr, bytes_list):
        """
## i2c_write_device (addr, bytes_list) - Write a list of bytes to the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`bytes_list` (list of bytes)
- Data to be written to the target device, e.g., `[0x05, 0xFF]`
- Minimal data validity checking - some invalid data results in write failure


### Returns
- On success, returns number of bytes written (length of `bytes_list`)
- Raises ValueError if `bytes_list` is not a list or is an empty list.
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, or invalid data in `bytes_list`)


### Behaviors and rules
- Commonly, the first byte in the `bytes_list` is taken as a register address to which the following bytes are written. 
  Note that this behavior is device-type specific.  The contents of `bytes_list` will simply be sent out after 
  the device at `addr` has been addressed for writing.
- Uses smbus write_i2c_block_data(), or l/rgpio i2c_write_device()
- The resultant i2c bus traffic is:  `S Addr Wr [A] data0 [A] data1 [A] ... [A] dataN [A] P`
        """

        if not isinstance(bytes_list, list)  or  len(bytes_list) == 0:
            raise ValueError (f"i2c_write_device <{self.bus_name}> write bus <{self.i2c_bus_num}> addr <0x{addr:0>2x}> data <{_bytes_to_str(bytes_list)}> ERROR:  Illegal bytes_list received")
        if shared_logger.isEnabledFor(logging.DEBUG):
            shared_logger.debug (f"<{self.bus_name}> write bus <{self.i2c_bus_num}> addr <0x{addr:0>2x}> data <{_bytes_to_str(bytes_list)}>")

        if self.api == 'smbus':
            b0 = bytes_list[0]
            b1plus = bytes_list[1:]
            self.smbus_handle.write_i2c_block_data(addr, b0, b1plus)    # returns None

        else:   # l/rgpio API
            i2c_device_handle = self.get_lrgpio_i2c_device_handle(addr)
            xx = self.api.i2c_write_device(i2c_device_handle, bytes_list)
    
            if xx < 0:
                raise OSError (f"i2c_write_device failed - error code <{xx}>")

        return len(bytes_list)


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ r e a d _ d e v i c e
    #=====================================================================================
    #=====================================================================================

    def i2c_read_device (self, addr, read_byte_count):
        """
## i2c_read_device (addr, read_byte_count) - Read a number of bytes from the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`read_byte_count` (int)
- Number of bytes to read from the target device
- No validity checking


### Returns
- On success, returns tuple (actual_read_count, [bytes_list]), e.g., `(3, [0x01, 0x02, 0x03])`
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).
- If using the l/rgpio api, if the returned byte count is negative this error code is passed within a raised OSError exception.


### Behaviors and rules
- Uses smbus i2c_msg.read() / i2c_rdwr, or l/rgpio i2c_read_device()
- The resultant i2c bus traffic is:  `S Addr Rd [A] [Data] A [Data] A ... A [Data] NA P`
        """

        if self.api == 'smbus':
            msg = i2c_msg.read(addr, read_byte_count)
            try:
                self.smbus_handle.i2c_rdwr(msg)
            except Exception as e:
                raise OSError (f"i2c_read_device <{self.bus_name}> read bus <{self.i2c_bus_num}> from addr <0x{addr:0>2x}> ERROR:  {e}")

            count =         read_byte_count
            bytes_list =    list(msg)

        else:   # l/rgpio API
            i2c_device_handle = self.get_lrgpio_i2c_device_handle(addr)
            try:
                count, data = self.api.i2c_read_device(i2c_device_handle, read_byte_count)
            except Exception as e:
                raise OSError (f"i2c_read_device <{self.bus_name}> read bus <{self.i2c_bus_num}> from addr <0x{addr:0>2x}> ERROR:  {e}")

            if count < 0:
                raise OSError (f"i2c_read_device <{self.bus_name}> read bus <{self.i2c_bus_num}> from addr <0x{addr:0>2x}> ERROR:  error code {count}")

            bytes_list = list(data)

        if shared_logger.isEnabledFor(logging.DEBUG):
            shared_logger.debug (f"<{self.bus_name}> read bus <{self.i2c_bus_num}> from addr <0x{addr:0>2x}>:  {count} bytes / <{_bytes_to_str(bytes_list)}>")

        return count, bytes_list


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ w r i t e _ b y t e
    #=====================================================================================
    #=====================================================================================

    def i2c_write_byte (self, addr, byte_value):
        """
## i2c_write_byte (addr, byte_value) - Write one byte to the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`byte_value` (int)
- Data to be written to the target device, e.g., `0x55`
- The value is check to be an int in the range of 0x00 to 0xFF


### Returns
- On success, returns 1 (meaning one byte written)
- Raises ValueError if `byte_value` is not an int in the range of 0x00 to 0xFF
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [byte_value])`
- The resultant i2c bus traffic is `S Addr Wr [A] byte_value [A] P`.
        """

        return self.i2c_write_device(addr, [byte_value])


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ r e a d _ b y t e
    #=====================================================================================
    #=====================================================================================

    def i2c_read_byte (self, addr):
        """
## i2c_read_byte (addr) - Read one byte from the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity


### Returns
- On success, returns one byte read from the target device, e.g., int 0xAA
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_read_device(addr, 1)[1][0]` (read 1 byte from addr).
Note that `i2c_read_device(addr, 1)` returns a tuple `(actual_read_count, [bytes_list])` (actual_read_count = 1, and the length
of [bytes_list] is 1).  From this tuple the returned byte is extracted from the tuple byte list and returned.
- The resultant i2c bus traffic is:  `S Addr Rd [A] [Data] NA P`.
        """

        return self.i2c_read_device(addr, 1)[1][0]


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ w r i t e _ b y t e _ d a t a
    #=====================================================================================
    #=====================================================================================

    def i2c_write_byte_data(self, addr, reg, byte_value):
        """
## i2c_write_byte_data (addr, reg, byte_value) - Write one byte to the target `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`reg` (int)
- Target device register number/address - range 0x00 to 0xFF
- No validity checks in order to minimize overhead - the caller should confirm the register number/address validity

`byte_value` (int)
- Data to be written to the target device register, e.g., `0x55`
- The value is checked to be an int in the range of 0x00 to 0xFF


### Returns
- On success, returns 2 (meaning two bytes written)
- Raises ValueError if `byte_value` is not an int in the range of 0x00 to 0xFF
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [reg, byte_value])`
- The resultant i2c bus traffic is `S Addr Wr [A] reg [A] byte_value [A] P`.
        """

        self.i2c_write_device(addr, [reg, byte_value])


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ r e a d _ b y t e _ d a t a
    #=====================================================================================
    #=====================================================================================

    def i2c_read_byte_data(self, addr, reg):
        """
## i2c_read_byte_data (addr, reg) - Read one byte from `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`reg` (int)
- Target device register number/address - range 0x00 to 0xFF
- No validity checks in order to minimize overhead - the caller should confirm the register number/address validity


### Returns
- On success, returns one byte read from the target device register, e.g., int 0xAA
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member functions
  - `i2c_write_device(addr, [reg])` (write 1 byte to the target register of the device at `addr`), followed by
  - `i2c_read_device(addr, 1)[1][0]` (read 1 byte from the device at `addr`).
- The resultant i2c bus traffic is:  `S Addr Wr [A] reg [A], S Addr Rd [A] [Data] NA P`.
        """

        self.i2c_write_device(addr, [reg])
        count, data = self.i2c_read_device(addr, 1)
        return data[0]


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ w r i t e _ w o r d _ d a t a
    #=====================================================================================
    #=====================================================================================

    def i2c_write_word_data(self, addr, reg, word_val):
        """
## i2c_write_word_data (addr, reg, word_val) - Write a two-byte word to `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`reg` (int)
- Target device register number/address - range 0x00 to 0xFF
- No validity checks in order to minimize overhead - the caller should confirm the register number/address validity

`word_val` (ints, range 0 to 0xFFFF)
- The 2-bytes of data to be written to the device, e.g., 0xABCD
- Data to be written to the target device register, e.g., [ 0x55, 0xaa ]
- `word_val` is split into 2 bytes using bit masking.  For a value greater than 0xFFFF the upper bits are discarded.  No error is flagged.


### Returns
- On success, returns the length of `bytes_list` (how many bytes were written)
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [reg + low_byte + high_byte])`
- The resultant i2c bus traffic is `S Addr Wr [A] reg [A] low_byte [A] high_byte [A] P`
        """

        _data = [reg].extend(word_val & 0xff).extend((word_val & 0xff00) >> 8)
        self.i2c_write_device(addr, _data)


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ r e a d _ w o r d _ d a t a
    #=====================================================================================
    #=====================================================================================

    def i2c_read_word_data(self, addr, reg):
        """
## i2c_read_word_data (addr, reg) - Read a two-byte word from `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`reg` (int)
- Target device register number/address - range 0x00 to 0xFF
- No validity checks in order to minimize overhead - the caller should confirm the register number/address validity


### Returns
- On success, returns one composite 16-bit int value read from the target device register, e.g., int 0xAA55
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member functions
  - `i2c_write_device(addr, [reg])` (write 1 byte to the target register of the device at `addr`), followed by
  - `i2c_read_device(addr, 2)[1][0]` (read 1 byte from the device at `addr`).
- The resultant i2c bus traffic is:  `S Addr Wr [A] reg [A], S Addr Rd [A] [Byte_MSB] [A] [Byte_LSB] NA P`.
        """

        self.i2c_write_device(addr, [reg])
        count, data = self.i2c_read_device(addr, 2)
        return (data[0] << 8 | data[1])


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ w r i t e _ i 2 c _ b l o c k _ d a t a
    #=====================================================================================
    #=====================================================================================

    def i2c_write_i2c_block_data(self, addr, reg, bytes_list):
        """
## i2c_write_i2c_block_data (addr, reg, bytes_list) - Write N bytes to the target `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`reg` (int)
- Target device register number/address - range 0x00 to 0xFF
- No validity checks in order to minimize overhead - the caller should confirm the register number/address validity

`bytes_list` (list of ints, length 1 to 32)
- Data to be written to the target device register, e.g., [ 0x55, 0xaa ]
- The value of each byte is checked to be an int in the range of 0x00 to 0xFF


### Returns
- On success, returns the length of `bytes_list` (how many bytes were written)
- Raises ValueError if each data item is not an int in the range of 0x00 to 0xFF
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [reg + bytes_list])`
- The resultant i2c bus traffic is `S Addr Wr [A] reg [A] bytes_list0 [A] bytes_list1 [A] ... [A] bytes_listN [NA] P`.
        """

        _data = [reg].extend(bytes_list)
        self.i2c_write_device(addr, _data)


    #=====================================================================================
    #=====================================================================================
    #  i 2 c _ r e a d _ i 2 c _ b l o c k _ d a t a
    #=====================================================================================
    #=====================================================================================

    def i2c_read_i2c_block_data(self, addr, reg, count):
        """
## i2c_read_i2c_block_data (addr, reg, count) - Read `count` bytes from `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int)
- i2c address of target device - range 0x00 to 0x7F
- No validity checks in order to minimize overhead - the caller should confirm address validity

`reg` (int)
- Target device register number/address - range 0x00 to 0xFF
- No validity checks in order to minimize overhead - the caller should confirm the register number/address validity

`count` (int)
- Number of bytes to read - >= 1


### Returns
- On success, returns a tuple `(actual_read_count, [bytes_list])`, e.g., `(3, [0xaa, 0x5a, 0x55])`
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member functions
  - `i2c_write_device(addr, [reg])` (write 1 byte to the target `reg` of the device at `addr`), followed by 
  - `i2c_read_device(addr, count)` (read count bytes from the device at `addr`).
- The resultant i2c bus traffic is:  `S Addr Wr [A] reg [A], S Addr Rd [A] [Byte_0] [A] [Byte_1] [A] [Byte_N] NA P`.
        """

        self.i2c_write_device(addr, [reg])
        rd_count, data = self.i2c_read_device(addr, count)
        return [rd_count, data]


    #=====================================================================================
    #=====================================================================================
    #  c l o s e
    #=====================================================================================
    #=====================================================================================

    def pi_i2c_close(self):
        """
## pi_i2c_close () - Close all connections associated with this pi_i2c handle

***pi_i2c class member function***


### Returns
- Returns 0


### Behaviors and rules
- When using the smbus api this method calls the smbus handle `close()` method.
- When using the lgpio/rgpio apis the individual i2c bus handles are closed by this method with calls to `i2c_close()`.
The sbc handle itself is owned by and must be stopped in the tool script code.
        """

        if self.api == 'smbus':
            shared_logger.debug (f"Closing bus <{self.bus_name}>")
            self.smbus_handle.close()
        else:
            for addr in self.i2c_device_handles:
                i2c_device_handle, addr = self.i2c_device_handles[addr]
                shared_logger.debug (f"Closing bus <{self.bus_name}> i2c_device_handle <{i2c_device_handle}> / addr <0x{addr:0>2x}>")
                self.api.i2c_close(i2c_device_handle)
        return 0


    #=====================================================================================
    #=====================================================================================
    #  g e t _ l r g p i o _ i 2 c _ d e v i c e _ h a n d l e
    #=====================================================================================
    #=====================================================================================

    # Private method

    def get_lrgpio_i2c_device_handle (self, addr):
        """_get_gpio_i2c_device_handle manages the allocation and reuse of lgpio/rgpio i2c device handles
        """
        if not addr in self.i2c_device_handles:
            self.i2c_device_handles[addr] = [self.api.i2c_open(self.i2c_bus_num, addr), addr]
            i2c_device_handle = self.i2c_device_handles[addr][0]
            shared_logger.debug (f"New i2c_device_handle: <{i2c_device_handle}> / addr <0x{addr:0>2x}> for bus handle <{self.bus_name}> ")

        i2c_device_handle = self.i2c_device_handles[addr][0]
        shared_logger.debug (f"Got i2c_device_handle: <{i2c_device_handle}> / addr <0x{addr:0>2x}> for bus handle <{self.bus_name}> ")
        return i2c_device_handle
    


#=====================================================================================
#=====================================================================================
#  T e m p e r a t u r e   c o n v e r s i o n
#=====================================================================================
#=====================================================================================

def CtoF(tempC):
    """
## CtoF (tempC) - Convert temperature value in Celsius to Fahrenheit

### Arg
`tempC` (float)
- Temperature value in Celsius
- Value not validated

### Returns
- Returns float temperature value in Fahrenheit
    """
    return tempC*1.8 +32.0


def FtoC(tempF):
    """
## FtoC (tempF) - Convert temperature value in Fahrenheit to Celsius

### Arg
`tempF` (float)
- Temperature value in Fahrenheit
- Value not validated

### Returns
- Returns float temperature value in Celsius
    """
    return (tempF -32.0) / 1.8


def CtoK(tempC):
    """
## CtoK (tempC) - Convert temperature value in Celsius to Kelvin

### Arg
`tempC` (float)
- Temperature value in Celsius
- Value not validated

### Returns
- Returns float temperature value in Kelvin
    """
    return tempC + 273.15


def KtoC(tempK):
    """
## KtoC (tempK) - Convert temperature value in Kelvin to Celsius

### Arg
`tempK` (float)
- Temperature value in Kelvin
- Value not validated

### Returns
- Returns float temperature value in Celsius
    """
    return tempK - 273.15


def calculate_dew_point(tempC, RH):
    """
## calculate_dew_point (tempC, RH) - Calculate the dew point given tempC and relative humidity

Uses the Mangus formula - [Wikipedia](https://en.wikipedia.org/wiki/Dew_point)

### Arg
`tempC` (float)
- Temperature value in Celsius
- Value not validated

RH (float)
- Relative humidity in percent
- Value not validated

### Returns
- Returns dew point temperature value in Celsius.  Pass the returned temperature thru CtoF() if the dew
point in Fahrenheit is needed, e.g., `dp_f = CtoF(calculate_dew_point(22.6, 31.2))`
    """
    # Magnus formula constants
    a = 17.62
    b = 243.12

    # Calculate gamma
    gamma = (a * tempC) / (b + tempC) + math.log(RH / 100.0)

    # Calculate dew point in Celsius
    dew_point_c = (b * gamma) / (a - gamma)
    return dew_point_c


#=====================================================================================
#=====================================================================================
#  P r i v a t e   f u n c t i o n s
#=====================================================================================
#=====================================================================================

def _bytes_to_str(_bytes):
    # Expects one byte or list of bytes
    # Returns str hex representation
    # If can't convert, then return _bytes

    try:
        if isinstance(_bytes, int):
            return f"0x{_bytes:0>2x}"
        else:   # Must be list of bytes
            xx = '['
            for item in _bytes:
                xx += f" 0x{item:0>2x}"
            return xx + ' ]'
    except:
        return _bytes
    
