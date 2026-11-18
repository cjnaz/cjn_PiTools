# _shared_ library for cjn_PiTools

Skip to the [API documentation](#links)

This module contains a collection of classes and functions that are shared across the cjn_PiTools package.

- These functions will remain stable and are supported for use in user code.

- This module's I2C APIs are modeled after the lg library APIs, and also support the smbus-style underlying API. The notable difference between smbus and lg APIs is that for the smbus APIs the target I2C device address is passed on every API call, while for the lg APIs the address is bundled with the I2C bus number (typically 1) as a handle at bus/device-address instantiation time, and not passed on each API call.  To make both of these systems work, the pi_i2c class APIs follow the lg-style APIs but also require the device address to be passed.  Internally, the pi_i2c class maintains the instantiated bus/device-address handles.

- The `pi_i2c` class provides a wrapper on top of the smbus and lgpio/rgpio APIs. These methods support most any I2C bus transaction needed **:

  - The tool script must create a `pi_i2c` instance, which is an I2C bus handle for a specified bus number (i2c_bus_num=1 is the default) and which api to use, e.g., 

        # Using smbus - smbus is imported within pi_i2c, so not imported in the user tool script
        smbus_pi_i2c_bus_handle =  pi_i2c('smbus', bus_name='i2c_bus_smbus')

        or

        # Using lgpio
        import lgpio as sbc       
        lgpio_pi_i2c_bus_handle =  pi_i2c(sbc, bus_name='i2c_bus_lgpio')

        or

        # Using rgpio
        import rgpio
        sbc = rgpio.sbc() 
        rgpio_pi_i2c_bus_handle =  pi_i2c(sbc, bus_name='i2c_bus_rgpio')

  - In the tool script cleanup/exit code close the `pi_i2c` instance, e.g.,

        # Using smbus - close the smbus connection
        smbus_pi_i2c_bus_handle.pi_i2c_close()

        or

        # Using lgpio or rgpio
        lgpio_pi_i2c_bus_handle.pi_i2c_close()  # Release the i2c instance handles
        sbc.stop()                              # Release the connection the the lgpio/rgpio sbc driver

<br>

** Note that these lgpio/rgpio APIs are not supported.  I have no devices that use these protocols, so I can't create test cases.
- i2c_read_block_data(reg)
  - For this API the device responds with Count and NACKs on last byte.  This requires picking out the count and comparing it to the number of bytes actually received.  
- i2c_write_quick(addr, bit)
  - This API writes a single bit.  All currently supported APIs work with bytes.
- i2c_zip
  - This API bundles I2C transactions into a set with a mini-language and executes them as a set in a single user call.


- Temperature related functions: `CtoF()`, `FtoC()`, `CtoK()`, `KtoC()`, and `calculate_dew_point()`

<br>

## Testing boards configuration

Validation testing is done on a set of boards with the following configuration.  Consider this an FYI.

    Board_1 (connected directly to RPi I2C bus 1 and GPIOs)
      GPIOs
          27  Button 1 input - configured with internal pullup, button push pulls to gnd
          22  Button 2 input - configured with internal pullup, button push pulls to gnd
          23  Button 3 input - configured with internal pullup, button push pulls to gnd
          16  V12_SENSE_GPIO input - Senses state of the 12V supply voltage
          4   BLU_LED output - sources current to blue LED when output high
          17  RED_LED output - sources current to red LED when output high
          20  YEL_LED output - sources current to yellow LED when output high
          21  RELAY_3V3_GPIO output - When high turns on 3.3V supply relay to loads
          26  RELAY_5V0_GPIO output - When high turns on 5.0V supply relay to loads
          25  RESET_GPIO output - When high deasserts reset on on-board PCA9548

      PCA9548 address 0x71
          Channel 0:  Connected to Board_2 PCA9548
          Channel 1:  Connected to SHT3x at address 0x44
          Channel 2:  Connected to SHT3x at address 0x45
          Channel 6:  Connected to HTU21D at address 0x40

    Board_2 (connected to Board_1 PCA9548 Channel 0)
      PCA9548 address 0x75
          Channel 0:  Jack I2C1 with SHT3x at address 0x44
          Channel 1:  Jack I2C2
          Channel 2:  Jack I2C3
          Channel 3:  ADC121C ADC1 at address 0x50, Jack SOIL 1
              ADC121C chips use 4.2V reference
          Channel 3:  ADC121C ADC2 at address 0x51, Jack SOIL 2 - ADC test pullup/pulldown ckt
          Channel 4:  MCP23008_IO_ADDR at address 0x20 
              Bit 0: OUT 1
              Bit 1: OUT 2 - ADC test pulldown
              Bit 2: OUT 3 - ADC test pullup
              Bit 3: OUT 4
              Bit 4: S1 input with weak pullup
              Bit 5: S2 input with weak pullup
              Bit 6: S3 input with weak pullup
              Bit 7: NC
          Channel 4:  MCP23008_7SEG_ADDR at address 0x21
              All bits as outputs serving as pulldowns on common anode 7-segment display
              Segment selects in DIG_2_SEG are inverted when written to MCP23008_7SEG_ADDR
          Channel 5:  ADC121C ADC3 at address 0x52, Jack SOIL 3
          Channel 5:  ADC121C ADC4 at address 0x50, Jack SOIL 4
          Channels 6 and 7: No connect

<br>

## References

- The lg archive documentation: https://abyz.me.uk/lg/
- smbus2 package documentation: https://smbus2.readthedocs.io/en/latest/
- smbus V2.0 documentation: https://www.smbus.org/specs/smbus20.pdf
- py-smbus implementation in C: https://github.com/Gadgetoid/py-smbus/blob/master/library/smbusmodule.c
- kernel.org documentation of i2c/SMBus subsystems and protocols: https://docs.kernel.org/i2c/index.html


<a id="links"></a>
         
<br>

---

# Links to classes, methods, and functions

- [pi_i2c](#pi_i2c)
- [i2c_write_device](#i2c_write_device)
- [i2c_read_device](#i2c_read_device)
- [i2c_write_byte](#i2c_write_byte)
- [i2c_read_byte](#i2c_read_byte)
- [i2c_write_byte_data](#i2c_write_byte_data)
- [i2c_read_byte_data](#i2c_read_byte_data)
- [i2c_write_word_data](#i2c_write_word_data)
- [i2c_read_word_data](#i2c_read_word_data)
- [i2c_write_i2c_block_data](#i2c_write_i2c_block_data)
- [i2c_read_i2c_block_data](#i2c_read_i2c_block_data)
- [pi_i2c_close](#pi_i2c_close)
- [CtoF](#CtoF)
- [FtoC](#FtoC)
- [CtoK](#CtoK)
- [KtoC](#KtoC)
- [calculate_dew_point](#calculate_dew_point)



<br/>

<a id="pi_i2c"></a>

---

# Class pi_i2c (api, bus_name='i2c_bus', i2c_bus_num=1) - Get a pi_i2c handle for the specified I2C bus and api

Supports smbus, lgpio, and rgpio api modes


### Args
`api` (str 'smbus' (case insensitive), or an lgpio or rgpio.sbc handle)
- Pass str 'smbus' if using the smbus2 api
- For lgpio mode, pass `sbc` from `import lgpio as sbc`
- For rgpio mode, pass `sbc` returned from `sbc = rgpio.sbc()`

`bus_name` (str, default 'i2c_bus')
- This name is provided in logging from cjn_PiTools related i2c calls

`i2c_bus_num` (int 0 or 1, default 1)
- Bus 1 is the typical user I2C bus
- Bus 0 is often reserved for comm with HAT boards, but may be used as well


### Returns
- pi_i2c handle for I2C communication using the specified api and bus
- Raises ValueError for invalid args
    
<br/>

<a id="i2c_write_device"></a>

---

# i2c_write_device (addr, bytes_list, quiet=False) - Write a list of bytes to the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`bytes_list` (list of ints, length 1 to 32)
- Data to be written to the target device register, e.g., [ 0x55, 0xaa ]
- Minimal data validity checking - some invalid data may result in a write failure exception

`quiet` (bool, default False)
- If False, debug logging and value checks are enabled
- If True, checks and logging are disabled.  Internally used when called from other class methods.


### Returns
- On success, returns how many bytes written: length of bytes_list
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, or invalid data in `bytes_list`)


### Behaviors and rules
- Commonly, the first byte in the `bytes_list` is taken as a register number to which the following bytes are written. 
  Note that this behavior is device-type specific.  The contents of `bytes_list` will simply be sent out after 
  the device at `addr` has been addressed for writing.
- Uses smbus write_byte_data/write_i2c_block_data(), or l/rgpio i2c_write_device().
- The resultant i2c bus traffic is:  `S Addr Wr [A] data0 [A] data1 [A] ... [A] dataN [A] P`
        
<br/>

<a id="i2c_read_device"></a>

---

# i2c_read_device (addr, read_byte_count, quiet=False) - Read a number of bytes from the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`read_byte_count` (int, range 1 to 32)
- Number of bytes to read from the target device

`quiet` (bool, default False)
- If False, debug logging and value checks are enabled
- If True, checks and logging are disabled.  Internally used when called from other class methods.


### Returns
- On success, returns tuple (actual_read_count, [bytes_list]), e.g., `(3, [0x01, 0x02, 0x03])`
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).
- If using the l/rgpio api, if the returned byte count is negative this error code is passed within a raised OSError exception.


### Behaviors and rules
- Uses smbus i2c_msg.read() / i2c_rdwr, or l/rgpio i2c_read_device()
- The resultant i2c bus traffic is:  `S Addr Rd [A] [Data] A [Data] A ... A [Data] NA P`
        
<br/>

<a id="i2c_write_byte"></a>

---

# i2c_write_byte (addr, byte_value) - Write one byte to the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`byte_value` (int, range 0x00 to 0xff)
- Data to be written to the target device, e.g., `0x55`


### Returns
- On success, returns 1 (meaning one byte written)
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [byte_value])`
- The resultant i2c bus traffic is `S Addr Wr [A] byte_value [A] P`.
        
<br/>

<a id="i2c_read_byte"></a>

---

# i2c_read_byte (addr) - Read one byte from the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device


### Returns
- On success, returns one byte read from the target device, e.g., int 0xAA
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_read_device(addr, 1)[1][0]` (read 1 byte from addr).
Note that `i2c_read_device(addr, 1)` returns a tuple `(actual_read_count, [bytes_list])` (actual_read_count = 1, and the length
of [bytes_list] is 1).  From this tuple the returned byte is extracted from the tuple bytes_list and returned.
- The resultant i2c bus traffic is:  `S Addr Rd [A] [Data] NA P`.
        
<br/>

<a id="i2c_write_byte_data"></a>

---

# i2c_write_byte_data (addr, reg, byte_value) - Write one byte to the target `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`reg` (int, range 0x00 to 0xff)
- Target device register number/address

`byte_value` (int, range 0x00 to 0xff)
- Data to be written to the target device, e.g., `0x55`


### Returns
- On success, returns how many bytes written: 2 (reg + byte_value)
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [reg, byte_value])`
- The resultant i2c bus traffic is `S Addr Wr [A] reg [A] byte_value [A] P`.
        
<br/>

<a id="i2c_read_byte_data"></a>

---

# i2c_read_byte_data (addr, reg) - Read one byte from `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`reg` (int, range 0x00 to 0xff)
- Target device register number/address


### Returns
- On success, returns one byte read from the target device register, e.g., int 0xAA
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- For the smbus api smbus.read_byte_data() is called.
- For l/rgpio api this method is implemented by calling pi_i2c class member functions
  - `i2c_write_device(addr, [reg])` (write 1 byte to the target register of the device at `addr`), followed by
  - `i2c_read_device(addr, 1)[1][0]` (read 1 byte from the device at `addr`).
- The resultant i2c bus traffic is:  `S Addr Wr [A] reg [A], S Addr Rd [A] [Data] NA P`.
        
<br/>

<a id="i2c_write_word_data"></a>

---

# i2c_write_word_data (addr, reg, word_value) - Write a two-byte word to `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`reg` (int, range 0x00 to 0xff)
- Target device register number/address

`word_value` (int, range 0 to 0xFFFF)
- Data to be written to the target device register, e.g., int 1000

`little_endian` (bool, default True)
- If True, the first byte written is the LSB, followed by the MSB  (SMBus spec standard)
- If False, the first byte written is the MSB, followed by the LSB


### Returns
- On success, returns how many bytes written: 3 (reg + 2 bytes of word_val)
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [reg + low_byte + high_byte])` (with little_endian=True)
- The resultant i2c bus traffic is `S Addr Wr [A] reg [A] low_byte [A] high_byte [A] P`
- i2c_smbus_write_word_data / i2c_smbus_read_word_data transfer the DataLow byte as the first byte transferred, while some devices
(eg, SHT3x and ADC121C) implement the MSB as the first byte transferred.  `little_endian` defaults to True to be consistent with
the SMBus specification.  If `little_endian` is set False then the MSB is transfer first, followed by the LSB.
        
<br/>

<a id="i2c_read_word_data"></a>

---

# i2c_read_word_data (addr, reg) - Read a two-byte word from `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`reg` (int, range 0x00 to 0xff)
- Target device register number/address

`little_endian` (bool, default True)
- If True, the first byte written is the LSB, followed by the MSB  (SMBus spec standard)
- If False, the first byte written is the MSB, followed by the LSB


### Returns
- On success, returns one 16-bit int value read from the target device register, e.g., int 0xAA55
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- For the smbus api smbus.read_word_data() is called.
- For l/rgpio api this method is implemented by calling pi_i2c class member functions
  - `i2c_write_device(addr, [reg])` (write 1 byte to the target register of the device at `addr`), followed by
  - `i2c_read_device(addr, 2)` (read 2 bytes from the device at `addr`).
- The resultant i2c bus traffic is:  `S Addr Wr [A] reg [A], S Addr Rd [A] [Byte_MSB] [A] [Byte_LSB] NA P`.
- i2c_smbus_write_word_data / i2c_smbus_read_word_data transfer the DataLow byte as the first byte transferred, while some devices
(eg, SHT3x and ADC121C) implement the MSB as the first byte transferred.  `little_endian` defaults to True to be consistent with
the SMBus specification.  If `little_endian` is set False then the MSB is transfer first, followed by the LSB.
        
<br/>

<a id="i2c_write_i2c_block_data"></a>

---

# i2c_write_i2c_block_data (addr, reg, bytes_list) - Write N bytes to the target `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`reg` (int, range 0x00 to 0xff)
- Target device register number/address

`bytes_list` (list of ints, length 1 to 32)
- Data to be written to the target device register, e.g., [ 0x55, 0xaa ]
- Minimal data validity checking - some invalid data may result in a write failure exception


### Returns
- On success, returns how many bytes written: length of bytes_list + 1 (reg)
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member function `i2c_write_device(addr, [reg + bytes_list])`
- The resultant i2c bus traffic is `S Addr Wr [A] reg [A] bytes_list0 [A] bytes_list1 [A] ... [A] bytes_listN [NA] P`.
        
<br/>

<a id="i2c_read_i2c_block_data"></a>

---

# i2c_read_i2c_block_data (addr, reg, count) - Read `count` bytes from `reg` of the target device at `addr`

***pi_i2c class member function***


### Args
`addr` (int, range 0x00 to 0x7F)
- i2c address of target device

`reg` (int, range 0x00 to 0xff)
- Target device register number/address

`read_byte_count` (int, range 1 to 32)
- Number of bytes to read from the target device


### Returns
- On success, returns a tuple `(actual_read_count, [bytes_list])`, e.g., `(3, [0xaa, 0x5a, 0x55])`
- Raises ValueError for invalid args
- On fail, raises exception (actually raised by underlying `api` call, e.g., I2C IO error, OSError, etc.).


### Behaviors and rules
- This method is implemented by calling pi_i2c class member functions
  - `i2c_write_device(addr, [reg])` (write 1 byte to the target `reg` of the device at `addr`), followed by 
  - `i2c_read_device(addr, count)` (read count bytes from the device at `addr`).
- The resultant i2c bus traffic is:  `S Addr Wr [A] reg [A], S Addr Rd [A] [Byte_0] [A] [Byte_1] [A] [Byte_N] NA P`.
        
<br/>

<a id="pi_i2c_close"></a>

---

# pi_i2c_close () - Close all connections associated with this pi_i2c handle

***pi_i2c class member function***


### Returns
- Returns 0


### Behaviors and rules
- When using the smbus api this method calls the smbus handle `close()` method.
- When using the lgpio/rgpio apis the individual i2c bus handles are closed by this method with calls to `i2c_close()`.
The sbc handle itself is owned by and must be stopped in the tool script code.
        
<br/>

<a id="CtoF"></a>

---

# CtoF (tempC) - Convert temperature value in Celsius to Fahrenheit

### Arg
`tempC` (float)
- Temperature value in Celsius
- Value not validated

### Returns
- Returns float temperature value in Fahrenheit
    
<br/>

<a id="FtoC"></a>

---

# FtoC (tempF) - Convert temperature value in Fahrenheit to Celsius

### Arg
`tempF` (float)
- Temperature value in Fahrenheit
- Value not validated

### Returns
- Returns float temperature value in Celsius
    
<br/>

<a id="CtoK"></a>

---

# CtoK (tempC) - Convert temperature value in Celsius to Kelvin

### Arg
`tempC` (float)
- Temperature value in Celsius
- Value not validated

### Returns
- Returns float temperature value in Kelvin
    
<br/>

<a id="KtoC"></a>

---

# KtoC (tempK) - Convert temperature value in Kelvin to Celsius

### Arg
`tempK` (float)
- Temperature value in Kelvin
- Value not validated

### Returns
- Returns float temperature value in Celsius
    
<br/>

<a id="calculate_dew_point"></a>

---

# calculate_dew_point (tempC, RH) - Calculate the dew point given tempC and relative humidity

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
    