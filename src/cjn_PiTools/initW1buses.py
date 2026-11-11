#!/usr/bin/env python3
"""initW1busses

1. Optionally enable power to the W1 bus(es) by setting a GPIO to 1 or 0
2. Delay to allow the kernel to scan for W1 devices, and 
3. Set user write permissions on therm_bulk_read for each found bus.

Run at boot via systemd.
"""

import importlib.metadata
__version__ = importlib.metadata.version(__package__ or __name__)


#==========================================================
#
#  Chris Nelson, Copyright 2024 - 2026
#
#  TODO does it make any sense for this to support other than shared gpios rgpio?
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
# import RPi.GPIO as GPIO

from cjnfuncs.core          import set_toolname, periodic_log
from cjnfuncs.deployfiles   import deploy_files
from cjn_PiTools.rgpio_shared_gpios import rgpio_connect

# Configs / Constants
TOOLNAME =                  'initW1buses'
RSG_SOCKET_PATH_DEF =       '/mnt/RAMDRIVE/rgpio.sock'      # rgpio_shared_gpios default socket file

w1_buses_root_path =        Path('/sys/devices/')

set_toolname (TOOLNAME)


def cli():
    parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('-G', '--GPIO', type=int,
                        help="Optional GPIO pin number to be set to drive --HiLo before the delay time")
    parser.add_argument('-S', '--HiLo', type=int, default=1, choices=[0, 1],
                        help="Set the --GPIO pin drive state to 0 or 1 (default 1)")
    parser.add_argument('-d', '--delay', type=int, default=20,
                        help="Delay time in seconds before setting therm_bulk_read permission (default 20)")

    parser.add_argument('-s', '--status', action='store_true',
                        help=f"Display status of W1 buses initialization")
    parser.add_argument('--setup-user', action='store_true',
                        help=f"Install starter files in user space")
    parser.add_argument('-V', '--version', action='version', version=__version__,
                        help="Print version number and exit")
    args = parser.parse_args()

    # Deploy starter files
    if args.setup_user:
        logging.getLogger('cjnfuncs.deployfiles').setLevel(logging.INFO)
        deploy_files([
            { 'source': 'initW1buses.service', 'target_dir': 'USER_CONFIG_DIR', 'file_stat': 0o644},
            ]) #, overwrite=True)
        sys.exit()


    # Status
    if args.status:
        print ("--------- Service status --------------------")
        print (f"\n{subprocess.run(['systemctl', 'status', 'initW1buses.service'],  capture_output=True, text=True).stdout}")

        print ("--------- Found buses and sensors --------------------")
        buses_list = list(w1_buses_root_path.glob('w1_bus*'))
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
                    print (f"        {sensor}")

        sys.exit()


    # Do the initialization

    # Connect to rgpio_connect / rgpio_shared_gpios         TODO debug log each setup step
    # global rgpio_connect_th, rgpio_connect_stop_event

    global chip_h, share_ID
    chip_h =                    None
    share_ID =                  None
    rgpio_connect_th =          None

    rgpio_connect_stop_event = threading.Event()
    if rgpio_connect_th is None:
        logging.debug ("Set up thread for rgpio_connect to connect to rgpio_shared_gpios")
        rgpio_connect_th = threading.Thread(
            target=rgpio_connect,
            kwargs={
                'toolname':             TOOLNAME,
                'pid':                  os.getpid(),
                'socket_path':          RSG_SOCKET_PATH_DEF,
                'stop_event':           rgpio_connect_stop_event,
                'rgpio_chip_callback':  rgpio_share_callback,
            },
            name='rgpio_connect_th',
            daemon=True                 # daemon so that if the main thread errors this thread is auto-killed, avoiding hang
        )
        rgpio_connect_th.start()

    # Get gpiochip_open handle, share_ID, rgpio.sbc() handle
    # global sbc_h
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
            logging.error(f"rgpio sbc_h request failed - Aborting")
            sys.exit(1)
    except Exception as e:
        logging.exception(f"rgpio sbc_h request failed - Aborting\n  {type(e).__name__}: {e}")
        sys.exit(1)



    if args.GPIO:
        gpio = args.GPIO
        sbc_h.gpio_write(chip_h, gpio, args.HiLo)
        # GPIO.setmode(GPIO.BCM)
        # GPIO.setwarnings(False)
        # GPIO.setup(gpio, GPIO.OUT)
        # GPIO.output(gpio, args.HiLo)
        logging.warning(f"Set GPIO <{gpio}> to drive <{args.HiLo}>")

    logging.debug ("Stop rgpio_connect_th")
    # global rgpio_connect_th
    if rgpio_connect_th is not None  and  rgpio_connect_th.is_alive():
        rgpio_connect_stop_event.set()
        rgpio_connect_th.join(timeout=1)
        if rgpio_connect_th.is_alive():
            logging.warning("rgpio_connect_th did not terminate within 1sec - Continuing")
        rgpio_connect_th = None                                 # Support reconnect after cleanup


    logging.debug ("Close i2c_bus_rgpio_h and Stop sbc_h")
    sbc_h.stop()



    logging.warning(f"Waiting {args.delay} seconds for W1 devices discovery")
    time.sleep (args.delay)

    buses_list = list(w1_buses_root_path.glob('w1_bus*'))
    if len(buses_list) == 0:
        logging.error("Found no W1 busses - Aborting")
        return 1
    
    errored = False
    for bus in buses_list:
        try:
            tbr = bus / 'therm_bulk_read'
            os.chmod (tbr, 0o666)
            logging.warning (f"Found and enabled write access to <{tbr}>")
        except Exception as e:
            logging.warning (f"Failed to enable write access to <{tbr}> - Skipping\n  {type(e).__name__}: {e}")
            errored = True
    
    if errored:
        return 1
    else:
        return 0    # Successful completion code monitored by systemd


def rgpio_share_callback(r_chip, r_share_ID):
    global chip_h, share_ID
    chip_h =    r_chip
    share_ID =  r_share_ID
    logging.debug (f"Received chip_h <{chip_h}>, share_ID <{share_ID}>")


if __name__ == '__main__':
    sys.exit(cli())
