# rgpio_shared_gpios - Sharing Raspberry Pi GPIOs across processes

Skip to the [API documentation](#links)

Normally, each GPIO may be claimed by only one process.  This module enables shared GPIOs, and is comprised of 
two primary pieces:

- `rgpio_connect` - Called from tool scripts to gain access to shared GPIOs by connecting to the server
- `shared_gpios_server` - Started at system boot to claim ownership of shared GPIOs and share them with connected client tool scripts

Why might you need this capability?  In my applications I have relay control outputs, LED outputs (written by PiBlinky), and button inputs
that are used by a few concurrent tool scripts.  Without this shared GPIOs mechanism, only one tool script could function at a time.

Note that rgpio/rgpiod must be used for enabling sharing (not lgpio or RPi.GPIO).  The Linux kernel enforces the GPIO one-controlling-process rule.  This constraint 
does not apply to I2C and SPI interfaces, and individual GPIOs that are not shared across processes may be claimed and controlled by 
their respective tool scripts.

Supports:
- Claiming individual shared Output, Input, and Alert GPIOs
  - Which GPIOs and how they are initialized is defined in a config file
- Connections from tool scripts to gain access to the shared GPIOs (sharing the chip_h handle and ShareID)
  - Dropped connections and reconnects from tool scripts are handled transparently
- For GPIOs defined as Alerts, notifications of edge transitions are sent to all sharing tool scripts with negligible latency
- Detailed debug-level visibility on operations

Tested on Python 3.13, Trixie (Linux 6.18.60+rpt-rpi-v8 #1 SMP PREEMPT Debian 1:6.18.60-1+rpt1 (2026-11-03) aarch64 GNU/Linux)


<br>

## Installation / setup

### 1) To install the server

After `cjn_PiTools` has been successfully installed, run `rgpio_shared_gpios --setup-user`.  This will place two files in `~/.config/cjn_PiTools`:

  - `rgpio_shared_gpios.cfg` is an example/starter config file for defining shared GPIO pin configs:

        # rgpio_shared_gpios.cfg V2.0

        LogFile =       /<path_to>/rgpio_shared_gpios.log
        LogLevel =      20
        socket_path =   /<path_to>/rgpio.sock
        share_ID =      12345
        gpiochip =      0


        gpio_Ins =      ['V12_Sense']
        V12_Sense =     {'name':'V12_Sense', 'gpio':16}

        gpio_Alerts =   ['Button1', 'Button2', 'Button3']
        Button1 =       {'name':1, 'gpio':27, 'lFlags':'SET_PULL_UP', 'debounce_us':50_000}
        Button2 =       {'name':2, 'gpio':22, 'lFlags':'SET_PULL_UP', 'debounce_us':50_000}
        Button3 =       {'name':3, 'gpio':23, 'lFlags':'SET_PULL_UP', 'debounce_us':50_000}

        gpio_Outs =     ['BLU_LED', 'RED_LED', 'YEL_LED', 'RELAY_3V3_GPIO', 'RELAY_5V0_GPIO', 'RESET_GPIO']
        BLU_LED =       {'name':'BLU_LED',          'gpio':4,  'level':0, 'lFlags':0}
        RED_LED =       {'name':'RED_LED',          'gpio':17, 'level':0}
        YEL_LED =       {'name':'YEL_LED',          'gpio':20, 'level':0}
        RELAY_3V3_GPIO= {'name':'RELAY_3V3_GPIO',   'gpio':21, 'level':0}
        RELAY_5V0_GPIO= {'name':'RELAY_5V0_GPIO',   'gpio':26, 'level':0}
        RESET_GPIO =    {'name':'RESET_GPIO',       'gpio':25, 'level':0}

    - Adjust `LogFile` and `socket_path` params to point to a tmpfs (ramdrive) location for speed and to avoid SD card wear.
    - Adjust `gpio_Ins`, `gpio_Alerts`, and `gpio_Outs` lists as needed. Comment out these params if not needed (or set the value to an empty list `[]`). These are expected keywords, while the param names they list are user defined (and only used in this .cfg file).
      - Each GPIO pin requires defining its `'name'` and `'gpio'` number
      - A GPIO Input may optionally define `'lFlags'` (default 0), for example to turn on weak pull-ups.  See the [rgpio documentation](https://abyz.me.uk/lg/py_rgpio.html) for lFlags values (search for 'Line modifiers').
      - A GPIO output must also define `'level'`, and may optionally define `'lFlags'` (default 0).
      - A GPIO Alert must also define `'debounce_us'`, and may optionally define `'lFlags'` (default 0). The user's callback function will be notified on both rising and falling edges.

<br>

  - `rgpio_shared_gpios.service` is a systemd service file that starts up the `shared_gpios_server` at boot after rgpiod has started:

        [Unit]
        Description=    Enable sharing of GPIOs across processes
        Requires=       rgpiod.service
        After=          rgpiod.service

        [Service]
        Type=           notify
        NotifyAccess=   main
        ExecStart=      /<path_to>/rgpio_shared_gpios
        Restart=        on-failure
        User=           me
        Group=          me

        [Install]
        WantedBy=       multi-user.target


    - Adust the `ExecStart` path (based on `which rgpio_shared_gpios`), and `User` and `Group` names.
    - This service file uses the systemd unit `notify` mechanism.  Successful start is only indicated after all of the GPIOs have been initialized, and therefore starting dependent processes is gated until this server startup has completed.
    - Install this service file, enable it at boot, and start it (or reboot).

<br>

### 2) Configure the client tool script

A complete demo example is available https://github.com/cjnaz/cjn_PiTools/blob/main/tests/rgpio_connect_demo.py.  A teaser snip from the demo:

    rgpio_connect_demo

    This demo serves as reference example for tool script code.  It makes all the connections, then runs PiBlinky streams
    on three LEDs based on three button pushes.  Proper setup and cleanup is shown.

Notable blocks in user-code include:

1) Create a rgpio_connect thread:

        # Connect to rgpio_connect / rgpio_shared_gpios
        global rgpio_connect_th, rgpio_connect_stop_event
        rgpio_connect_stop_event = threading.Event()
        if rgpio_connect_th is None:
            logging.debug ("Set up thread for rgpio_connect to connect to rgpio_shared_gpios")
            rgpio_connect_th = threading.Thread(
                target=rgpio_connect,
                kwargs={
                    'toolname':             TOOLNAME,
                    'pid':                  os.getpid(),
                    'socket_path':          SOCKET_PATH,
                    'stop_event':           rgpio_connect_stop_event,
                    'rgpio_chip_callback':  rgpio_share_callback,
                    'alerts_callback':      i2c_swbd_button_callback,
                },
                name='rgpio_connect_th',
                daemon=True                 # daemon so that if the main thread errors this thread is auto-killed, avoiding hang
            )
            rgpio_connect_th.start()

    - the `socket_path` must match the server's config file definition.
    - The `rgpio_chip_callback` will be called when the connection to rgpio_connect is made, and will receive back the `chip_h` handle and `shareID` (as defined in the server's config file).
    - The `alerts_callback` is optional, and will be called when any event happens on the defined Alert pins.

2) Using the `shareID`, establish the connection to the shared GPIOs:

        # Get gpiochip_open handle, share_ID, rgpio.sbc() handle
        global sbc_h
        time.sleep (0.2)
        while chip_h == None:
            periodic_log(f"Waiting for <chip_h> to be initialized by rgpio_connect", log_level=logging.INFO,
                            category='rgpio_connect', log_interval='5m')
            time.sleep (0.2)
        while share_ID == None:
            periodic_log(f"Waiting for <share_ID> to be initialized by rgpio_connect", log_level=logging.INFO,
                            category='rgpio_connect', log_interval='5m')
            time.sleep (0.2)

        try:
            sbc_h = rgpio.sbc()
            sbc_h.use_share_id(share_ID)
            if not sbc_h.connected:
                logging.error(f"rgpio sbc_h connect request failed - Aborting")
                sys.exit(1)
        except Exception as e:
            logging.exception(f"rgpio sbc_h connect request failed - Aborting\n  {type(e).__name__}: {e}")
            sys.exit(1)

    - There will be a small latency during the server connection process.  The demo code waits until `chip_h` and `shareID` are initialized.

3) Access/control shared GPIOs as needed using the shared `chip_h`:

        # Configure I2C Switch Bd hardware
        logging.debug ("Configure I2C Switch Bd hardware")
        sbc_h.gpio_write(chip_h, RELAY_3V3_GPIO, 1)                 # Turn on 3.3V and 5.0V relays on I2C Switch Bd
        sbc_h.gpio_write(chip_h, RELAY_5V0_GPIO, 1)
        time.sleep(0.1)
        sbc_h.gpio_write(chip_h, RESET_GPIO, 1)                     # De-assert reset on I2C Switch Bd pca9548
        time.sleep(0.1)

4) Implement your `alerts_callback` function, as needed:

        def i2c_swbd_button_callback (chip, gpio, level, tick):

            button_num = button_map[gpio]

            if level == 0:
                # Save the press time
                all_buttons[button_num]['down_tick'] = tick
                return

            pressed_time = tick - all_buttons[button_num]['down_tick']
            duration = 'short'  if pressed_time < LONG_PRESS_NS  else 'long'
            logging.debug (f"Received button_num <{button_num}>, duration <{duration}> ({pressed_time/1e6:5.1f}ms)")

            ...

    - The `alerts_callback` will receive on both rising and falling events:
        - `chip` - which GPIO chip the event occurred on (typically 0)
        - `gpio` - which GPIO number on the chip that the event occurred on
        - `level` - The new GPIO pin state (1 or 0)
        - `tick` - timestamp of the event
    - In the provided example, the code responds to button press times, so when a button is initially pressed the tick time is captured, and total pressed time is determined on button release.  Implement your `alerts_callback` function, as needed.

5) Provide the `rgpio_chip_callback` function:

        def rgpio_share_callback(r_chip, r_share_ID):
            global chip_h, share_ID
            chip_h =    r_chip
            share_ID =  r_share_ID
            logging.debug (f"Received chip_h <{chip_h}>, share_ID <{share_ID}>")
    
    - This function will be called on the initial connection to the `shared_gpios_server`, and any reconnects, so that the tool script code has the current share info.
    - Your tool script code may need to handle gpio read/write failures due to lost connections.

6) Lastly, cleanly exit:

        logging.debug ("Stop rgpio_connect_th")
        global rgpio_connect_th
        if rgpio_connect_th is not None  and  rgpio_connect_th.is_alive():
            rgpio_connect_stop_event.set()
            rgpio_connect_th.join(timeout=1)
            if rgpio_connect_th.is_alive():
                logging.warning("rgpio_connect_th did not terminate within 1sec - Continuing")
            rgpio_connect_th = None                                 # Support reconnect after cleanup


        logging.debug ("Stop the local rgpio.sbc connection to rgpiod")
        sbc_h.stop()                                                # Don't call gpiochip_close()

<br>

## Enabling debug logging

To enabled debug logging from this module's classes/functions, add this to your tool script code:

    logging.getLogger('cjn_PiTools.rgpio_connect').setLevel(logging.DEBUG)

- Note that the logging level for the server is controlled via its config file.

<a id="links"></a>
         
<br>

---

# Links to classes, methods, and functions

- [rgpio_connect](#rgpio_connect)



<br/>

<a id="rgpio_connect"></a>

---

# rgpio_connect (toolname, pid, socket_path, stop_event, rgpio_chip_callback, alerts_callback=None) - Register for access to shared GPIOs, and register for alert callback events

The rgpio_shared_gpios module provides access to all GPIOs to more than one tool script.  It is the responsibility
of each tool script to coordinate access.

Call this function in a threading.Thread target.  This function runs continuously, servicing GPIO alerts.

The initial configuration of outputs, inputs, and alert GPIOs is defined in the rgpio_shared_gpios server's config file.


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
- Any exceptions during operation results in dropping the connection to `rgpio_shared_gpios`, which may then try to immediately 
reconnect.  These events are periodically logged at the WARNING level once per hour.


### Behaviors and rules
- See cjn_PiTools / tests / rgpio_connect_demo.py for a full working example
