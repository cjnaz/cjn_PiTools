# rgpio_shared_gpios

run after rgpiod starts

why... GPIOs can only be claimed / owned by one process.  This module enables shared access to gpio pins
i2c, spi interfaces do not apply

service file
rgpio_connect doc

example
config file
debug logging


- See https://github.com/cjnaz/cjn_PiTools/blob/main/shared.md for GPIO connection details.


# See gpio_get_mode() in rgpio documentation for kernel bit map
# SET_ACTIVE_LOW    :  0x004
# SET_OPEN_DRAIN    :  0x008
# SET_OPEN_SOURCE   :  0x010
# SET_PULL_UP       :  0x020
# SET_PULL_DOWN     :  0x040
# SET_PULL_NONE     :  0x080

# RISING_EDGE       :  0x001  Bit 17
# FALLING_EDGE      :  0x002  Bit 18
# BOTH_EDGES        :  0x003  Bit 19







- A threaded, multiple LED driver for Raspberry Pi

Skip to the [API documentation](#links)

Why?  To run an LED on a RaspberryPi is done simply by turning a GPIO pin on and off.  Often, that's just fine, but if you want more scheduling capability and features, then this driver may be what you're looking for.

Features

- Multiple concurrent LEDs supported, each with their own independent on/off sequences and timing.
- A flashing sequence can be set once, rather than your main code having to turn the LED on and off on a schedule.
- Supports both RPi.GPIO and pigpio driver libraries.  pigpio supports running LEDs on remote systems.
- LED flashing sequences are completely user defined, including the bit-sequence, bit-time, and number of times to play the sequence (or indefinitely).
- Advanced features include saving the currently running sequence, then applying a new sequence, and later restoring the saved sequence.  Useful if two different operations need to share an LED.
- Setup and usage in your code is simple.  No external dependencies, other than the RPi.GPIO or pigpio driver.

For example, one of my apps flashes a yellow LED for 50ms once per loop of the measurement thread (1s loop time) to indicate that the thread is still alive, flashes a blue LED 0.5s on / 0.5s off continuously while watering is running, and turns a red LED on solid if there are any detected problems, or on exit of the app.  Normally, I should see the yellow LED flash once per seconds, see the blue LED flash while watering, and never see the red LED.

<br>

## Command interface

Commands to a PiBlinky instance are passed (as a list) thru a queue to the thread managing the given LED - one thread and queue per LED.  See the API documentation, below, for details of the command structure.

<br/>

## Usage example

The LED is connected from GPIO pin 4 to ground through an appropriate current limiting resistor. When the output is high the LED is on.

```
#!/usr/bin/env python3
# PiBlinky_README_ex.py available in the docs directory in the github repo

# Set up a PiBlinky instance
from cjn_PiTools.PiBlinky import PiBlinky, CMD_EXIT, CMD_SAVE, CMD_RESTORE
import queue
import time

BLU_LED_GPIO    = 4
BLU_LED_q       = queue.Queue()
BLU_LED_inst    = PiBlinky("BLU", 'GPIO', BLU_LED_GPIO, BLU_LED_q)
BLU_LED_th      = BLU_LED_inst.start()

print ("Produce the bit stream <1000> with a period of 50ms for each bit, played 3 times")
BLU_LED_q.put ([50, "1000", 3])                 # Conclude with the LED off.
time.sleep (2)

# Save a blink pattern, apply a new one, then restore the prior one:
print ("1s x2 blinks (2 blinks with on and off times = 500ms)")
BLU_LED_q.put ([500, "10", 2])
time.sleep (3)

print ("A 50ms blink over 400ms, played 2 times, while saving above 1s blinks")
BLU_LED_q.put ([50, "1000 0000", 2, CMD_SAVE])
time.sleep (3)

print ("Re-execute the prior saved 1s x2 blinks")
BLU_LED_q.put ([0,"0",0, CMD_RESTORE])
time.sleep (3)

print ("Re-execute the prior saved 1s x2 blinks again")
BLU_LED_q.put ([0,"0",0, CMD_RESTORE])
time.sleep (3)

# Terminate gracefully
print ("Off solid (no blink)")
BLU_LED_q.put ([0, "0", 1, CMD_EXIT])
BLU_LED_th.join()
```

<br>

## PiBlinky-demo.py

PiBlinky-demo.py is the validation testing script for PiBlinky.  Test '1a' runs three LEDs concurrently.  See the github repo tests directory for this demo program.

    /<path to tests dir>/PiBlinky-demo.py --test 1a

<br>

## Enabling debug logging

To enabled debug logging from this module's classes/functions, add this to your tool script code:

     logging.getLogger('cjn_PiTools.PiBlinky').setLevel(logging.DEBUG)


<a id="links"></a>
         
<br>

---

# Links to classes, methods, and functions

- [rgpio_connect](#rgpio_connect)



<br/>

<a id="rgpio_connect"></a>

---

# rgpio_connect (toolname, pid, socket_path, stop_event, rgpio_chip_callback, alerts_callback=None) - Register for access to shared GPIOs, and register for alert callback events.

The rgpio_shared_gpios module provides access to all GPIOs to more than one tool script.  It is the responsibility
of each tool script to coordinate access.

Call this function in a threading.Thread target.  This function runs continuously, servicing GPIO alerts.

The initial configuration of outputs, inputs, and alert GPIOs is defined in the server's config file.


### Args
`toolname` (str)
- The name of the tool script is logged when connecting and disconnecting

`pid` (int)
- The tool script's pid, as returned from `os.getpid()`, is logged

`socket_path` (str)
- The full path to the socket file
- Must match the `socket_path` defined in the server's config file
- The socket file should be on a tmpfs for speed and to avoid SD card wear

`stop_event` (returned from threading.Event())
- Force termination of the rgpio_connect(ion) by setting the stop event (e.g., `rgpio_connect_stop_event.set()`)

`rgpio_chip_callback` (function pointer)
- This function will be called during initial connection to pass back the chip_h and share_ID
- Suggested implementation of the callback function:
        def rgpio_share_callback(r_chip, r_share_ID):
            global chip_h, share_ID
            chip_h =    r_chip
            share_ID =  r_share_ID
            logging.debug (f"Received chip_h <{chip_h}>, share_ID <{share_ID}>")

`alerts_callback` (function pointer or None, default None)
- If not None, this function will be called on every alert event (typically a button push)
- The called function will receive:
  - `chip` - The chip number of the gpio that is alerting
  - `gpio` - The gpio number that is alerting
  - `level` - int 0 or 1, indicating the new state of the alerting gpio
  - `tick` - timestamp of the alert event
- Note that call backs will occur on both rising and falling edges.  User code must interpret the alert events.


### Returns
- This function does not return until signaled to exit by setting the `stop_event`
- Any exceptions during operation results in dropping the connection to `rgpio_shared_gpios`, which will then be immediately 
reconnected.  These events are periodically logged at the WARNING level once per hour.


### Behaviors and rules
- See cjn_PiTools / tests / rgpio_connect_demo.py for a full working example
