# initW1buses - Initialize W1 buses for access to DS18B20 thermal sensors by non-privileged users

Why?  On a fresh boot the kernel will scan for W1 devices on the buses defined in /`boot/config.txt`.  This leaves two problems:
  1. If the power to the W1 devices was not yet turned on at boot then no devices will be found, and
  2. In the case of the DS18B20 temp sensors, the `bulk_convert_trigger` function cannot be used because the `therm_bulk_read` file is write protected,
     along with sensor _feature control files_ (such as `resolution`).

The initW1buses module addresses these two problems by:
  1. Optionally setting GPIOs to enable access to the W1 sensors (e.g., power them up)
  2. Setting world-write permission (`-rw-rw-rw-`) on the `therm_bulk_read` file(s), and DS18B20-specific feature control files 'resolution', 'alarms', 'conv_time', and 'eeprom_cmd'
     - NOTE:  If a DS18B20 sensor drops out and the kernel finds it again later then permissions on its feature control files will be reset to `-rw-r--r--`, thus blocking APIs attempting to set these features.  Read APIs will continue to work properly, once the sensor is rediscovered.  Check `initW1buses status` for sensor permissions.

<br>

## Setup / Installation

1. Run the initial user setup:  `initW1buses --setup-user`.  This will extract files from the package distribution to `/home/<me>/.config/cjn_PiTools/`.
   - `initW1buses.service` 
   - `initW1buses.cfg`

1. Adjust `initW1buses.service` for the path to the initW1buses file stub/alias (per `which initW1buses`), and to the config file in `/home/me/.config/cjn_PiTools`.  Full paths are needed since the service is run by user root.

1. Adjust `initW1buses.service` for rgpio_shared_gpios dependency if it is also active _and_ some GPIOs need to be configured for initW1buses to function correctly (uncomment a couple lines).
   - These GPIOs also need to be added to the `rgpio_shared_gpios.cfg` file

1. Adjust `initW1buses.cfg`
   - Configure the LogFile and LogLevel
   - If using rgpio_shared_gpios, uncomment and configure the `socket_path` to match what's defined in `rgpio_shared_gpios.cfg`
   - Adjust the `Set_outputs` list as needed.
   - If `Set_outputs` is defined and `Use_rgpio_shared_gpios` is commented out then `RPi.GPIO` will be used to apply the `Set_outputs` sequence
   - Set the `Startup_delay` (the time given for the kernel to discover DS18B20 devices on the W1 buses)

1. Install `initW1buses.service` into systemd:
   - `sudo cp initW1buses.service /etc/systemd/system; sudo systemctl daemon-reload; sudo systemctl enable --now initW1buses.service`


<br>

## CLI

```
$ initW1buses --help
usage: initW1buses [-h] [--config-file CONFIG_FILE] [--service] [--log-console] [--verbose] [--setup-user] [-V] [{status,taillog,}]

initW1buses

Initialize W1 buses for access to DS18B20 thermal sensors by non-privileged users

Per the config file:
    1. Optionally sequence GPIO pins to enable power to the W1 bus(es) (for example)
    2. Delay to allow the kernel to scan for W1 devices
    3. Set user write permissions on therm_bulk_read for each found bus, and feature control files for each found sensor

Interactive commands:
    status - print the status of:
        - The systemd service status (should show "active (exited)")
        - Full path to each therm_bulk_read file (with <-rw-rw-rw-> permissions) for each found W1 bus with a DS18B20 sensor
        - For each found sensor, it full path and each of the feature control files (with <-rw-rw-rw-> permissions)

    taillog - print the tail end of the log file

See the config file for settings details.
Run with `--service` at boot via systemd as root user.
2.0

positional arguments:
  {status,taillog,}     Commands (see --help)

options:
  -h, --help            show this help message and exit
  --config-file, -c CONFIG_FILE
                        Path to the config file (Default <initW1buses.cfg> in user config directory <~/.config/cjn_PiTools>)
  --service             Start the initW1buses initialization
  --log-console, -z     Force server logging to the console, overriding config LogFile param
  --verbose, -v         Log status and activity messages (-vv for debug logging)
  --setup-user          Install starter files in user space
  -V, --version         Print version number and exit
```

The status output should look like this:

```
$ initW1buses status
    initW1buses.cli                  -  WARNING:  ========== initW1buses (2.0b8), pid 1440 ==========
    initW1buses.cli                  -  WARNING:  Config file </home/cjn/.config/cjn_PiTools/initW1buses.cfg>
--------- Service status --------------------

● initW1buses.service - Initialize W1 bus DS18B20 thermal sensors for access by non-root users
     Loaded: loaded (/etc/systemd/system/initW1buses.service; enabled; preset: enabled)
     Active: active (exited) since Tue 2026-11-24 20:42:53 MST; 32min ago
 Invocation: 1f158fbf293646bda77ea1428c740cdf
    Process: 1284 ExecStart=/home/cjn/devel/venvs/pydev/bin/initW1buses --service --config /home/cjn/.config/cjn_PiTools/initW1buses.cfg (code=exited, status=0/SUCCESS)
   Main PID: 1284 (code=exited, status=0/SUCCESS)
        CPU: 1.100s

Nov 24 20:42:50 testhost systemd[1]: Starting initW1buses.service - Initialize W1 bus DS18B20 thermal sensors for access by non-root users...
Nov 24 20:42:53 testhost systemd[1]: Finished initW1buses.service - Initialize W1 bus DS18B20 thermal sensors for access by non-root users.

--------- Found buses and sensors --------------------
/sys/devices/w1_bus_master1
    /sys/devices/w1_bus_master1/therm_bulk_read:   <-rw-rw-rw->
    Sensors
      /sys/devices/w1_bus_master1/28-0b228004203c
        resolution:   <-rw-rw-rw->
        alarms    :   <-rw-rw-rw->
        conv_time :   <-rw-rw-rw->
        eeprom_cmd:   <-rw-rw-rw->
      /sys/devices/w1_bus_master1/28-0b2280337113
        resolution:   <-rw-rw-rw->
        alarms    :   <-rw-rw-rw->
        conv_time :   <-rw-rw-rw->
        eeprom_cmd:   <-rw-rw-rw->
```

NOTE:  You may see an "Error attempting to open logging to..." message during interactive usage.  This is caused by the log file being owned by root, while running initW1buses interactively by a non-root user attempts to open
the log file for appending.  Just ignore this error in interactive usage.  All interactive output goes to the console.
