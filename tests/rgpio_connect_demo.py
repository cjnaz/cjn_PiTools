#!/usr/bin/env python3
"""************************
rgpio_shared_gpios_demo

Call rgpio_connect (provided by cjn_PiTools.rgpio_shared_gpios) in a thread, which connects to rgpio_shared_gpios.
    rgpio_shared_gpios runs as a daemon process, managing multiple rqpio_connect processes (from various tool
    scripts that need to share GPIOs)
    Each rqpio_connect process is informed of the gpiochip_h and share_ID via socket connections.
rgpio_owner initializes specific output (LED) GPIOs and initializes and services events from specific alert input (button) GPIOs.
    Button events are communicated to multiple tool script processes via socket connections and callbacks.

This demo makes all the connections, then runs PiBlinky streams on the 3 LEDs based on button pushes.
Proper setup and cleanup is shown (reference example for tool script code).

To run this demo (in either order):
    - In one terminal run       rgpio_shared_gpios -vv
    - In another terminal run   rgpio_shared_gpios_demo.py -vv
************************
"""

__version__ =   '1.1'

import time
import threading
import sys
import os
import queue
import signal

import rgpio

from cjnfuncs.core                  import set_toolname, setuplogging, logging, set_logging_level, periodic_log
import cjnfuncs.core as core

from cjn_PiTools.PiBlinky           import PiBlinky, CMD_EXIT, CMD_SAVE, CMD_RESTORE
from cjn_PiTools.rgpio_shared_gpios import rgpio_connect

TOOLNAME =                  'rgpio_shared_gpios_demo'
SOCKET_PATH_DEF=            '/mnt/RAMDRIVE/rgpioX.sock'
BLU_LED_GPIO =              4
RED_LED_GPIO =              17
YEL_LED_GPIO =              20

RESET_GPIO =                25
RELAY_3V3_GPIO =            21
RELAY_5V0_GPIO =            26

LONG_PRESS_NS =             500_000_000     # ticks are in ns (500ms)


YEL_LED_th =                None
BLU_LED_th =                None
RED_LED_th =                None

setup_complete =            False

chip_h =                    None
share_ID =                  None
rgpio_connect_th =          None


def setup():
    global setup_complete

    ll = [logging.WARNING, logging.INFO, logging.DEBUG][args.verbose]
    set_logging_level (ll)
    set_logging_level (ll, 'cjn_PiTools.PiBlinky')
    set_logging_level (ll, 'cjn_PiTools.rgpio_connect')


    logging.info("***** Setup *****")
    setup_complete = False              # if not True then cleanup() aborts

    # Connect to rgpio_connect / rgpio_owner
    global rgpio_connect_th
    if rgpio_connect_th is None:
        logging.debug ("Set up thread for rgpio_connect to connect to rgpio_shared_gpios")
        rgpio_connect_th = threading.Thread(
            target=rgpio_connect,
            kwargs={
                'toolname':             TOOLNAME,
                'pid':                  os.getpid(),
                'socket_path':          args.socket_path,
                'alerts_callback':      i2c_swbd_button_callback,
                'rgpio_chip_callback':  rgpio_share_callback,
            },
            name='rgpio_connect_th',
            daemon=True,
        )
        rgpio_connect_th.start()


    # Get gpiochip_open handle, share_ID, rgpio.sbc() handle
    global sbc_h

    time.sleep (0.05)
    while chip_h == None:
        periodic_log(f"Waiting for <chip_h> to be initialized by rgpio_connect", log_level=logging.INFO,
                        category='rgpio_connect', log_interval='5m')
        time.sleep (1)
    while share_ID == None:
        periodic_log(f"Waiting for <share_ID> to be initialized by rgpio_connect", log_level=logging.INFO,
                        category='rgpio_connect', log_interval='5m')
        time.sleep (1)

    try:
        sbc_h = rgpio.sbc()
        sbc_h.use_share_id(share_ID)
        if not sbc_h.connected:
            logging.error(f"rgpio sbc handle request failed - Aborting")
            sys.exit(1)
    except Exception as e:
        logging.exception(f"rgpio sbc handle request failed - Aborting\n  {type(e).__name__}: {e}")
        sys.exit(1)


    # Set up status LED threads
    logging.debug ("Instantiate the Status LED threads")
    global YEL_LED_q, YEL_LED_th
    if YEL_LED_th is None  or  not YEL_LED_th.is_alive():       # Exited in cleanup()
        YEL_LED_q       = queue.Queue()
        YEL_LED_inst    = PiBlinky('YEL', 'rgpio', YEL_LED_GPIO, YEL_LED_q, gpiochip_h=chip_h, sbc_h=sbc_h)
        YEL_LED_th      = YEL_LED_inst.start()
        YEL_LED_q.put ([0, '1', 1])                             # Turn on during setup

    global BLU_LED_q, BLU_LED_th
    if BLU_LED_th is None  or  not BLU_LED_th.is_alive():       # Exited in cleanup()
        BLU_LED_q       = queue.Queue()
        BLU_LED_inst    = PiBlinky('BLU', 'rgpio', BLU_LED_GPIO, BLU_LED_q, gpiochip_h=chip_h, sbc_h=sbc_h)
        BLU_LED_th      = BLU_LED_inst.start()
        BLU_LED_q.put ([0, '0', 1])                             # Turn off for good measure

    global RED_LED_q, RED_LED_th
    if RED_LED_th is None  or  not RED_LED_th.is_alive():       # Exited in cleanup()
        RED_LED_q       = queue.Queue()
        RED_LED_inst    = PiBlinky('RED', 'rgpio', RED_LED_GPIO, RED_LED_q, gpiochip_h=chip_h, sbc_h=sbc_h)
        RED_LED_th      = RED_LED_inst.start()
        RED_LED_q.put ([0, '0', 1])                             # Turn off from prior process exit


    # Configure I2C Switch Bd hardware                          # Used in gws, tempmon
    logging.debug ("Configure I2C Switch Bd hardware")
    sbc_h.gpio_write(chip_h, RELAY_3V3_GPIO, 1)                 # Turn on 3.3V and 5.0V relays on I2C Switch Bd
    sbc_h.gpio_write(chip_h, RELAY_5V0_GPIO, 1)
    time.sleep(0.1)
    sbc_h.gpio_write(chip_h, RESET_GPIO, 1)                     # De-assert reset on I2C Switch Bd pca9548
    time.sleep(0.1)

    setup_complete = True
    YEL_LED_q.put ([0, '0', 1])


def main():

    setup()

    logging.debug ("Output a heartbeat blip on BLU")
    BLU_LED_q.put ([50, '1000_0000 0000_0000', -1])
    while 1:
        time.sleep (1)


button_map = {              # gpio number to button number
    27: 1,
    22: 2,
    23: 3,
}

all_buttons = {
    1:{'down_tick':-1},     # Tick values are 1ns resolution, rollover every 72 minutes
    2:{'down_tick':-1},
    3:{'down_tick':-1}
    }


def i2c_swbd_button_callback (chip, gpio, level, tick):

    button_num = button_map[gpio]


    if level == 0:
        # Save the press time
        all_buttons[button_num]['down_tick'] = tick
        return

    pressed_time = tick - all_buttons[button_num]['down_tick']
    duration = 'short'  if pressed_time < LONG_PRESS_NS  else 'long'


    logging.debug (f"Received button_num <{button_num}>, duration <{duration}> ({pressed_time/1e6:5.1f}ms)")

    per = 50  if duration == 'short'  else 150

    if button_num == 1:
        BLU_LED_q.put ([per, '10', 4, CMD_SAVE])
        time.sleep (1.5)
        BLU_LED_q.put ([0, '', 0, CMD_RESTORE])

    if button_num == 2:
        RED_LED_q.put ([per, '10', 4])

    if button_num == 3:
        YEL_LED_q.put ([per, '10', 4])



def rgpio_share_callback(r_chip, r_share_ID):
    global chip_h, share_ID
    chip_h=     r_chip
    share_ID=   r_share_ID
    logging.debug (f"Received chip_h <{chip_h}>, share_ID <{share_ID}>")


def int_handler(sig, frame):
    logging.warning(f"Signal {sig} received")
    cleanup()
    sys.exit(0)

signal.signal(signal.SIGINT,  int_handler)      # Ctrl-C  ( 2)      # TODO double ctrl-C causes hang
signal.signal(signal.SIGTERM, int_handler)      # kill    (15)


def cleanup():
    if not setup_complete:
        logging.warning("Cleanup aborting since setup was not complete")
        return

    logging.debug ("Close piblinky threads")
    BLU_LED_q.put ([0, '0', 1, CMD_EXIT])                       # Off solid (no blink) and exit thread
    YEL_LED_q.put ([0, '0', 1, CMD_EXIT])                       # Off solid (no blink) and exit thread
    RED_LED_q.put ([50, '1001001001001001', 1, CMD_EXIT])       # Flash to indicate process exited

    # Close rgpio_connect_th
    # rgpio_connect_th.join()     # TODO need message to th to terminate

    logging.debug ("Stop the local rgpio.sbc connection to rgpiod")   #Don't call gpiochip_close()
    time.sleep (1)                                              # Wait for RED_LED thread to exit
    sbc_h.stop()


def cli():
    import argparse

    global args

    set_toolname(TOOLNAME)
    setuplogging(ConsoleLogFormat="{module:>25}.{funcName:25} - {levelname:>8}:  {message}")

    parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('-s', '--socket_path', default=SOCKET_PATH_DEF,
                        help=f"Path to the socket file (default <{SOCKET_PATH_DEF}>)")
    parser.add_argument('-v', '--verbose', action='count', default=0,
                        help="Print debug-level status and activity messages")
    parser.add_argument('-V', '--version', action='version', version='%(prog)s ' + __version__,
                        help="Print version number and exit")
    args = parser.parse_args()

    logging.warning (f"========== {core.tool.toolname} ({__version__}), pid {os.getpid()} ==========")
    print (__doc__)

    return main()

    
if __name__ == '__main__':
    sys.exit(cli())
