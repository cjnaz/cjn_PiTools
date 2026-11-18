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

## A note on running the shared test cases

If you are using the `rgpio_shared_gpios` module this process must be stopped before running the shared and I2C test modules. 
This is necessary to avoid a conflict in controlling the Board 1 power relays and reset signal.

<br>

## References

- The lg archive documentation: https://abyz.me.uk/lg/
- smbus2 package documentation: https://smbus2.readthedocs.io/en/latest/
- smbus V2.0 documentation: https://www.smbus.org/specs/smbus20.pdf
- py-smbus implementation in C: https://github.com/Gadgetoid/py-smbus/blob/master/library/smbusmodule.c
- kernel.org documentation of i2c/SMBus subsystems and protocols: https://docs.kernel.org/i2c/index.html
