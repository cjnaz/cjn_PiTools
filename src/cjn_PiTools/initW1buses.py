#!/usr/bin/env python3
"""initW1buses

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
"""

import importlib.metadata
__version__ = importlib.metadata.version(__package__ or __name__)


#==========================================================
#
#  Chris Nelson, Copyright 2024 - 2026
#
#==========================================================

import logging
import sys
import os
import time
import stat
import subprocess
from pathlib import Path
import argparse
import rgpio
import threading
import collections

from cjnfuncs.core                  import set_toolname, periodic_log
from cjnfuncs.configman             import config_item
from cjnfuncs.deployfiles           import deploy_files
from cjnfuncs.timevalue             import timevalue
from cjnfuncs.mungePath             import mungePath
from cjn_PiTools.rgpio_shared_gpios import rgpio_connect
import cjnfuncs.core as core

# Configs / Constants
TOOLNAME =                          'initW1buses'
CONFIG_FILE_DEF =                   'initW1buses.cfg'               # Abs, or relative to the core.tool.config_dir
PRINT_LOG_LENGTH_DEF =              40
W1_BUSES_ROOT_PATH =                Path('/sys/devices/')
STARTUP_DELAY_DEF =                 '10s'
SENSOR_CONTROL_FILES =              ['resolution', 'alarms', 'conv_time', 'eeprom_cmd']

set_toolname (TOOLNAME)
core.tool.config_dir =              '~/.config/cjn_PiTools'

def cli():
    parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('Command', nargs='?', choices=['status', 'taillog', ''], default='',
                        help="Commands (see --help)")

    parser.add_argument('--config-file', '-c', type=str, default=CONFIG_FILE_DEF,
                        help=f"Path to the config file (Default <{CONFIG_FILE_DEF}> in user config directory <{core.tool.config_dir}>)")
    parser.add_argument('--service', action='store_true',
                        help="Start the initW1buses initialization")
    parser.add_argument('--log-console', '-z', action='store_true',
                        help="Force server logging to the console, overriding config LogFile param")
    parser.add_argument('--verbose', '-v', action='count', default=0,
                        help="Log status and activity messages (-vv for debug logging)")

    parser.add_argument('--setup-user', action='store_true',
                        help=f"Install starter files in user space")
    parser.add_argument('-V', '--version', action='version', version=__version__,
                        help="Print version number and exit")
    args = parser.parse_args()

    core.tool.config_dir = '~/.config/cjn_PiTools'

    # ----------- s e t u p - u s e r -----------
    if args.setup_user:
        logging.getLogger('cjnfuncs.deployfiles').setLevel(logging.INFO)
        deploy_files([
            { 'source': 'initW1buses.cfg',     'target_dir': 'CONFIG_DIR', 'file_stat': 0o644},
            { 'source': 'initW1buses.service', 'target_dir': 'CONFIG_DIR', 'file_stat': 0o644},
            ]) #, overwrite=True)
        sys.exit()


    # Load config file and setup logging
    # core.tool.config_dir = '~/.config/cjn_PiTools'
    call_logfile_override = True  if args.log_console or not args.service   else False
    try:
        config = config_item(args.config_file)
        config.loadconfig(call_logfile_wins=call_logfile_override)
    except Exception as e:
        logging.exception(f"Failed loading config file <{args.config_file}> - Aborting\n  {type(e).__name__}: {e}")
        return 1


    logging.warning (f"========== {core.tool.toolname} ({__version__}), pid {os.getpid()} ==========")
    logging.warning (f"Config file <{config.config_full_path}>")


    command = args.Command.lower()

    # ----------- S T A T U S -----------
    if command == 'status':
        print ("--------- Service status --------------------")
        print (f"\n{subprocess.run(['systemctl', 'status', 'initW1buses.service'],  capture_output=True, text=True).stdout}")

        print ("--------- Found buses and sensors --------------------")
        buses_list = list(W1_BUSES_ROOT_PATH.glob('w1_bus*'))
        if len(buses_list) == 0:
            print("Found no W1 busses - Aborting")
        else:
            for bus in buses_list:
                print (bus)

                tbr = bus / 'therm_bulk_read'
                print (f"    {tbr}:   <{stat.filemode(tbr.stat().st_mode)}>")

                sensors_list = list(bus.glob('28*'))
                if len(sensors_list) == 0:
                    print ("Found no DS18B20 sensors on this bus")
                else:
                    print ("    Sensors")
                for sensor in sensors_list:
                    print (f"      {sensor}")
                    for control_file in SENSOR_CONTROL_FILES:
                        xx = sensor / control_file
                        print (f"        {control_file:10}:   <{stat.filemode(xx.stat().st_mode)}>")
        sys.exit()


    # ----------- T A I L L O G -----------
    if command == 'taillog':

        try:
            logfile = mungePath(config.getcfg('LogFile'), core.tool.log_dir_base).full_path
            nlines = config.getcfg("PrintLogLength", PRINT_LOG_LENGTH_DEF)
            print (f"Tail of  <{logfile}>:")
            _xx = collections.deque(logfile.open(), nlines)
            for line in _xx:
                print (line, end="")
        except Exception as e:
            print (f"Couldn't print the log file.  LogFile defined in the config file?\n  {type(e).__name__}: {e}")
        sys.exit()



    # ----------- S E R V I C E -----------
    if args.service:

        use_rpio_shared_gpios = config.getcfg('Use_rgpio_shared_gpios', False)
        if set_outputs := config.getcfg('Set_outputs', None):

            if use_rpio_shared_gpios:
                logging.debug ("Setting up rgpio_shared_gpios access")
                global chip_h, share_ID
                chip_h =                    None
                share_ID =                  None
                rgpio_connect_th =          None
                socket_path =               config.getcfg('socket_path')

                rgpio_connect_stop_event = threading.Event()
                if rgpio_connect_th is None:
                    logging.debug ("Set up thread for rgpio_connect to connect to rgpio_shared_gpios")
                    rgpio_connect_th = threading.Thread(
                        target=rgpio_connect,
                        kwargs={
                            'toolname':             TOOLNAME,
                            'pid':                  os.getpid(),
                            'socket_path':          socket_path,
                            'stop_event':           rgpio_connect_stop_event,
                            'rgpio_chip_callback':  rgpio_share_callback,
                        },
                        name='rgpio_connect_th',
                        daemon=True                 # daemon so that if the main thread errors this thread is auto-killed, avoiding hang
                    )
                    rgpio_connect_th.start()

                # Get gpiochip_open handle, share_ID, rgpio.sbc() handle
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
                        return 1
                except Exception as e:
                    logging.exception(f"rgpio sbc_h connect request failed - Aborting\n  {type(e).__name__}: {e}")
                    return 1

            else:   # Use RPi.GPIO api
                logging.debug ("Setting up RPi.GPIO access")
                import RPi.GPIO as GPIO
                GPIO.setmode(GPIO.BCM)
                GPIO.setwarnings(False)


            # Run thru Set_outputs operations
            for item in set_outputs:
                try:
                    if 'gpio' in item:
                        name =      item['name']
                        gpio_num =  item['gpio']
                        level =     item['level']
                        logging.info(f"Set GPIO <{name}> / <{gpio_num}> to drive <{level}>")
                        if use_rpio_shared_gpios:
                            sbc_h.gpio_write(chip_h, gpio_num, level)
                        else:   # Use RPi.GPIO api
                            GPIO.setup(gpio_num, GPIO.OUT)
                            GPIO.output(gpio_num, level)

                    elif 'delay' in item:
                        delay = timevalue(item['delay']).seconds
                        logging.info(f"Delay within Set_outputs <{delay}>")
                        time.sleep(delay)
                    else:
                        logging.error (f"Illegal Set_outputs line <{item}> - Aborting")
                        return 1
                except Exception as e:
                    logging.error (f"Error processing Set_outputs line <{item}> - Aborting\n  {type(e).__name__}: {e}")
                    return 1

            # Cleanup & exit rgpio api
            if use_rpio_shared_gpios:
                logging.debug ("Stop rgpio_connect_th")
                if rgpio_connect_th is not None  and  rgpio_connect_th.is_alive():
                    rgpio_connect_stop_event.set()
                    rgpio_connect_th.join(timeout=1)
                    if rgpio_connect_th.is_alive():
                        logging.warning("rgpio_connect_th did not terminate within 1sec - Continuing")
                logging.debug ("Stop sbc_h")
                sbc_h.stop()


        # Apply the Startup_delay
        try:
            startup_delay = config.getcfg('Startup_delay', STARTUP_DELAY_DEF)
            delay =         timevalue(startup_delay).seconds
            logging.info(f"Waiting {delay} seconds for W1 devices discovery")
            time.sleep (delay)
        except Exception as e:
            logging.error (f"Error processing Startup_delay <{startup_delay}> - Aborting\n  {type(e).__name__}: {e}")
            return 1


        # Fix permissions on therm sensor control files
        errored = False

        buses_list = list(W1_BUSES_ROOT_PATH.glob('w1_bus*'))
        if len(buses_list) == 0:
            logging.error("Found no W1 busses - Aborting")
            errored = True
    
        for bus in buses_list:
            try:
                tbr = bus / 'therm_bulk_read'
                os.chmod (tbr, 0o666)
                logging.info (f"Found and enabled write access to <{tbr}>")
            except Exception as e:
                logging.warning (f"Failed to enable write access to <{tbr}> - Skipping\n  {type(e).__name__}: {e}")
                errored = True

            sensors_list = list(bus.glob('28-*'))
            if len(sensors_list) == 0:
                logging.error(f"Found no temp sensors in <{bus}> - Skipping")
                errored = True

            for sensor in sensors_list:
                for control_file in SENSOR_CONTROL_FILES:
                    try:
                        xx = sensor / control_file
                        os.chmod (xx, 0o666)
                        logging.info (f"Found and enabled write access to <{xx}>")
                    except Exception as e:
                        logging.warning (f"Failed to enable write access to <{xx}> - Skipping\n  {type(e).__name__}: {e}")
                        errored = True

        if errored:
            return 1
        else:
            return 0    # Successful completion code monitored by systemd


    parser.print_help()


def rgpio_share_callback(r_chip, r_share_ID):
    global chip_h, share_ID
    chip_h =    r_chip
    share_ID =  r_share_ID
    logging.debug (f"Received chip_h <{chip_h}>, share_ID <{share_ID}>")


if __name__ == '__main__':
    sys.exit(cli())
