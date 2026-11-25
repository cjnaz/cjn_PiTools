#!/usr/bin/env python3
"""rgpio_shared_gpios

This module (based on its config file):
    1) Claims and initializes Out, In, and Alert GPIOs
    2) Accepts connections from client tool scripts via rgpio_connect(), informing them of the shared rgpio chip handle and share_ID
    3) Receives and forwards Alert events to all connected clients

GPIO outputs, inputs, and alert pins are declared and configured in the config file, along with GPIO share 
setups (socket_path, share_ID, and gpiochip number).

rgpio_shared_gpios_demo provides a working example for button inputs and shared GPIO outputs driven by PiBlinky.
"""

import json
import logging
import time
import os
import queue
import signal
import socket
import select
import threading
import sys
from pathlib                import Path
import psutil
import rgpio
import subprocess
import collections

from cjnfuncs.core          import set_toolname, set_logging_level, periodic_log
from cjnfuncs.configman     import config_item
from cjnfuncs.mungePath     import mungePath
from cjnfuncs.deployfiles   import deploy_files
import cjnfuncs.core as core

TOOLNAME =                  'rgpio_shared_gpios'
CONFIG_FILE_DEF =           'rgpio_shared_gpios.cfg'            # Abs, or relative to the core.tool.config_dir
PRINT_LOG_LENGTH_DEF =      40


rgpio_shared_gpios= logging.getLogger('cjn_PiTools.rgpio_shared_gpios')


#=====================================================================================
#=====================================================================================
#   r g p i o _ c o n n e c t
#=====================================================================================
#=====================================================================================

def rgpio_connect(toolname, pid, socket_path, stop_event, rgpio_chip_callback, alerts_callback=None):
    """
## rgpio_connect (toolname, pid, socket_path, stop_event, rgpio_chip_callback, alerts_callback=None) - Register for access to shared GPIOs, and register for alert callback events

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
"""

    rgpio_connect_logger = logging.getLogger('cjn_PiTools.rgpio_connect')

    while not stop_event.is_set():
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        buffer = b''

        try:
            periodic_log(f"Connecting to rgpio_shared_gpios socket <{socket_path}>", log_level=logging.INFO,
                logger_name='cjn_PiTools.rgpio_connect', category='rgpio_connect', log_interval='1h')

            sock.connect(socket_path)

            connect_request = {
                'type': 'new',
                'name': toolname,
                'pid':  pid,
            }

            sock.sendall(
                (json.dumps(connect_request, separators=(',', ':')) + '\n').encode()
            )

            while not stop_event.is_set():

                # Wait briefly for data so the loop can respond to the stop_event
                readable, _, _ = select.select([sock], [], [], 0.5)
                if not readable:
                    continue

                try:
                    data = sock.recv(4096)
                except socket.timeout:
                    continue

                if not data:
                    rgpio_connect_logger.info("rgpio_shared_gpios closed the connection")
                    break

                buffer += data


                # Process each newline-delimited JSON message.
                while b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)

                    if not line.strip():
                        continue

                    event = json.loads(line.decode('utf-8'))    # event is a dict that includes a 'type' key.  Expecting 'type' = 'connect_ack' or 'alert'.


                    # Handle connect_ack message and call rgpio_chip_callback
                    if event.get('type') == 'connect_ack':
                        chip_h =    event['chip_h']
                        share_id =  event['share_id']

                        rgpio_connect_logger.debug(
                            "rgpio_shared_gpios acknowledged connection via "
                            f"<{socket_path}>, chip_h <{chip_h}>, share_id <{share_id}>"
                        )

                        rgpio_chip_callback(chip_h, share_id)


                    # Handle alert events by calling alerts_callback if defined, else do nothing with it
                    elif event.get('type') == 'alert' and alerts_callback:
                        event.pop('type', None)
                        rgpio_connect_logger.debug(f"Alert event: <{event}>")
                        alerts_callback(**event)


                    # Any other event is ignored and may result in an Exception periodic log


        except FileNotFoundError:
            periodic_log(f"Socket <{socket_path}> does not exist", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='FileNotFound', log_interval='1h')

        except ConnectionRefusedError:
            periodic_log("rgpio_shared_gpios is not accepting connections", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='ConnectionRefused', log_interval='1h')

        except (BrokenPipeError, ConnectionResetError):
            periodic_log("rgpio_shared_gpios connection lost", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='ConnectionReset', log_interval='1h')

        except json.JSONDecodeError:
            periodic_log("received invalid JSON from rgpio_shared_gpios", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='JSONDecodeError', log_interval='1h')

        except socket.timeout:
            pass                        # A timed-out connect or send is handled by closing and retrying.

        except Exception as e:
            periodic_log(f"Exception: {e}", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='Exception', log_interval='1h')

        finally:
            try:
                sock.close()
            except OSError:
                pass


        if not stop_event.is_set():     # Wait before reconnecting, but wake immediately when stop is requested.
            stop_event.wait(1)

    rgpio_connect_logger.debug("rgpio_connect thread exiting")



#=====================================================================================
#=====================================================================================
#   r g p i o   s h a r e d   g p i o s   s e r v e r
#=====================================================================================
#=====================================================================================

clients =           {}                  # Map socket listener connection (the key) to client info dict
                                        # <socket.socket fd=4, family=1, type=1, proto=0, laddr=/mnt/RAMDRIVE/rgpio.sock>:  <{'name': 'pictrl', 'pid': '1825'}>
clients_lock =      threading.Lock()
shutdown_event =    threading.Event()


def shared_gpios_server():
    global chip_h
    global alert_gpio_name

    signal.signal(signal.SIGINT,  handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)


    # Set up socket file
    try:
        socket_path_str =   config.getcfg('socket_path')
        socket_path_Path =  Path(socket_path_str)
        socket_path_Path.parent.mkdir(parents=True, exist_ok=True)

        try:
            socket_path_Path.unlink()                       # Delete any left over socket file
        except FileNotFoundError:
            pass

        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(socket_path_str)
        listener.listen(20)

        os.chmod(socket_path_Path, 0o660)                   # Allow processes in the same group to connect
        rgpio_shared_gpios.info(f"Listening on <{socket_path_Path}>")
    except Exception as e:
        rgpio_shared_gpios.error (f"Error trying to create/setup socket_path <{socket_path_str}> - Aborting\n  {type(e).__name__}: {e}")
        return 1


    # Set up threads for accepting clients and sending alerts to clients
    accept_thread = threading.Thread(
        target=accept_clients,
        args=(listener,),
        name='client-acceptor',
        daemon=True,
    )
    accept_thread.start()

    publisher_thread = threading.Thread(
        target=publish_events,
        name='event-publisher',
        daemon=True,
    )
    publisher_thread.start()


    # Set up Output, Input and Alert GPIOs
    sbc_h =         None
    chip_h =        None

    try:
        # Get the sbc_h, chip_h handle and set the share_ID
        sbc_h = rgpio.sbc()
        chip_h = sbc_h.gpiochip_open(config.getcfg('gpiochip'))
        sbc_h.set_share_id (chip_h, config.getcfg('share_ID'))


        # Set up gpio_Outs
        for item in config.getcfg('gpio_Outs', []):
            item_def =      config.getcfg(item)
            gpio =          item_def['gpio']
            name =          item_def['name']
            sbc_h.gpio_claim_output(chip_h, gpio, item_def['level'], item_def.get('lFlags', 0))
            rgpio_shared_gpios.info (f"Initialized Output gpio <{name}> (gpio <{gpio}>)")


        # Set up gpio_Ins
        for item in config.getcfg('gpio_Ins', []):
            item_def =      config.getcfg(item)
            gpio =          item_def['gpio']
            name =          item_def['name']
            sbc_h.gpio_claim_input(chip_h, gpio, config.getcfg('lFlags', 0))
            rgpio_shared_gpios.info (f"Initialized Input gpio <{name}> (gpio <{gpio}>)")


        # Set up gpio_Alerts
        alert_gpio_name =   {}                          # dict of {gpio#: 'user name', ...}
        callbacks =         []                          # List of callback functions to receive alert events
        for item in config.getcfg('gpio_Alerts', []):
            item_def =      config.getcfg(item)
            gpio =          item_def['gpio']
            name =          item_def['name']
            alert_gpio_name[gpio] = name

            rslt = sbc_h.gpio_claim_alert(chip_h, gpio, rgpio.BOTH_EDGES, getattr(rgpio, item_def['lFlags']))
            if rslt != 0:
                raise RuntimeError(f"gpio_claim_alert({gpio}) failed with result <{rslt}>")

            rslt = sbc_h.gpio_set_debounce_micros(chip_h, gpio, item_def['debounce_us'])
            if rslt != 0:
                raise RuntimeError(f"gpio_set_debounce_micros({gpio}) failed with result <{rslt}>")

            time.sleep(0.1)     # Wait for any pullup/pulldown effect to avoid events at startup
            callback = sbc_h.callback(chip_h, gpio, rgpio.BOTH_EDGES, alert_event)
            callbacks.append(callback)
            rgpio_shared_gpios.info (f"Initialized Alert gpio <{name}> (gpio <{gpio}>)")


        # Send notif to systemd on successful GPIOs init
        send_systemd_ready()


        # Loop here awaiting shutdown_event signal
        while not shutdown_event.wait(0.5):
            pass

    except Exception as e:
        rgpio_shared_gpios.error (f"<{item_def['name']}> Exception - Shutting down\n  {type(e).__name__}: {e}")
        shutdown_event.set()

    finally:
        rgpio_shared_gpios.info("Shutting down")


        rgpio_shared_gpios.debug("Closing callbacks")
        for callback in callbacks:
            try:
                callback.cancel()
            except Exception as e:
                rgpio_shared_gpios.error(f"Error cancelling callback - Proceeding with shutdown\n  {type(e).__name__}: {e}")
                pass


        close_all_clients(reason='rgpio_shared_gpios shutting down')


        if sbc_h is not None and chip_h is not None:
            rgpio_shared_gpios.debug("Closing chip_h")
            try:
                sbc_h.gpiochip_close(chip_h)
            except Exception as e:
                rgpio_shared_gpios.error(f"Error closing GPIO chip_h - Proceeding with shutdown\n  {type(e).__name__}: {e}")


        if sbc_h is not None:
            rgpio_shared_gpios.debug("Closing sbc_h")
            try:
                sbc_h.stop()
            except Exception as e:
                rgpio_shared_gpios.error(f"Error stopping rgpio sbc_h - Proceeding with shutdown\n  {type(e).__name__}: {e}")


        rgpio_shared_gpios.debug("Closing listener")
        try:
            listener.close()
        except Exception as e:          # Expect OSError
            rgpio_shared_gpios.error(f"Error closing listener connection - Proceeding with shutdown\n  {type(e).__name__}: {e}")


        rgpio_shared_gpios.debug("Deleting socket file")
        try:
            socket_path_Path.unlink()
        except Exception as e:
            rgpio_shared_gpios.error(f"Error deleting socket file <{socket_path_Path}> - Proceeding with shutdown\n  {type(e).__name__}: {e}")


        rgpio_shared_gpios.info("Shutdown complete")


#=====================================================================================
#   a c c e p t _ c l i e n t s
#=====================================================================================

def accept_clients(listener):
    """
    Accept and save a new client connection in clients dict and pass chip and share_ID to the new client
    """
    while not shutdown_event.is_set():
        try:
            conn, _ = listener.accept()     # Wait here for incoming connection
        except Exception as e:
            if shutdown_event.is_set():     # Closing the listener during shutdown makes accept_clients() raise
                return
            rgpio_shared_gpios.warning("Error accepting client - Continuing\n  {type(e).__name__}: {e}")
            continue


        # Handshake with new client connection
        try:
            conn.settimeout(5.0)            # Limit how long the handshake may take

            # The first received line must be the client new request
            connect_msg =   json.loads(get_sock_bytes(conn))
            rgpio_shared_gpios.debug (f"Client connect_msg:  <{connect_msg}>")
            if connect_msg.get('type') != 'new':
                raise ValueError(f"New client connection first message must be type <new>, received <{connect_msg}>")


            # Add the new client to the clients dict
            # clients dict is keyed by conn, value is dict with keys 'name' and 'pid'
            name =          str(connect_msg['name']).strip()
            pid =           str(connect_msg['pid'])
            client_info = {
                'name':     name,
                'pid':      pid,
                }
            with clients_lock:
                clients[conn] = client_info
            rgpio_shared_gpios.info (f"New rgpio_shared_gpios client connection - <{client_info['name']}> / pid {client_info['pid']}")


            # Send connect_ack message to client, along with chip_h and share_ID
            xx = {}
            xx['type'] =    'connect_ack'
            xx['chip_h'] =  chip_h
            xx['share_id']= config.getcfg('share_ID')
            message =       (json.dumps(xx, separators=(',', ':')) + '\n').encode()
            try:
                conn.sendall(message)
            except Exception as e:          # Expect (BrokenPipeError, ConnectionResetError, OSError)
                close_client(conn, reason= f'{type(e).__name__}: {e}')

        except (socket.timeout, TimeoutError) as e:
            rgpio_shared_gpios.warning(f"Client handshake timed out - Rejecting client connection\n  {type(e).__name__}: {e}")
            try:
                conn.close()
            except OSError:
                pass

        except Exception as e:
            rgpio_shared_gpios.warning(f"Rejecting client connection\n  {type(e).__name__}: {e}")
            try:
                conn.close()
            except OSError:
                pass


#=====================================================================================
#   c l o s e _ c l i e n t
#=====================================================================================

def close_client(conn, reason='disconnected'):
    """
    Close the listener connection and remove client from clients dict
    """

    try:
        conn.close()
    except OSError:
        pass

    with clients_lock:
        client_info = clients.pop(conn, None)

    if client_info is not None:
        rgpio_shared_gpios.info(f"Client disconnected - <{client_info['name']}> / pid <{client_info['pid']}>, reason: <{reason}>")


#=====================================================================================
#   c l o s e _ a l l _ c l i e n t s
#=====================================================================================

def close_all_clients(reason):
    """
    Iterate thru and close all currently known clients
    """
    with clients_lock:
        current_clients = clients.copy()

    for conn in current_clients:
        rgpio_shared_gpios.debug(f"{conn} <{current_clients[conn]}>")
        close_client(conn, reason)


#=====================================================================================
#   a l e r t _ e v e n t
#=====================================================================================

alert_queue = queue.Queue()

def alert_event(chip, gpio, level, tick):
    """Receive callbacks from rgpiod for the configured alert events, and send message to the alert_queue
    from which publish_events() distributes to all subscribed processes.
    
    Message (alert_queue) content:
        {
        'type':        'alert',
        'chip':         chip
        'gpio':         gpio,
        'level':        level,
        'tick':         tick
        }
    """

    xx  =   f'Alert gpio name:  {alert_gpio_name[gpio]}\n'
    xx  +=  f'gpio number:      {gpio}\n'
    xx  +=  f'chip:             {chip}\n'
    xx  +=  f'Level:            {level}\n'
    xx  +=  f'Tick:             {tick}'
    rgpio_shared_gpios.debug ('\n' + xx)

    alert_queue.put({
        'type':         'alert',
        'chip':         chip,
        'gpio':         gpio,
        'level':        level,
        'tick':         tick
    })


#=====================================================================================
#   p u b l i s h _ e v e n t s
#=====================================================================================

def publish_events():
    """
    Broadcast queued GPIO alert event to every currently connected client

    Clients that don't define an alert_callback in rgpio_connect simply drop the alert event message

    A client that has dropped will only be noticed when trying to send an alert event, and will then be removed from clients
    """
    while not shutdown_event.is_set():
        try:
            event = alert_queue.get(timeout=0.5)    # Wait here for incoming alert event
        except queue.Empty:
            continue

        message = (json.dumps(event, separators=(',', ':')) + '\n').encode()

        with clients_lock:
            current_clients = clients.copy()

        for conn in current_clients:
            try:
                conn.sendall(message)
            except Exception as e:          # Expect (BrokenPipeError, ConnectionResetError, OSError)
                close_client(conn, reason= f"{type(e).__name__}: {e}")


#=====================================================================================
#   s u p p o r t   f u n c s
#=====================================================================================

def get_sock_bytes(conn, max_bytes=4096):
    r"""
    Return socket-passed bytes list from rgpio_connect client
    Terminated by b'\n'
    """

    data = bytearray()

    while True:
        byte = conn.recv(1)

        if not byte:
            raise ConnectionError(f"Connection <{conn}> disconnected during handshake")

        if byte == b'\n':
            return bytes(data)

        data.extend(byte)

        if len(data) > max_bytes:
            raise ValueError("Connection <{conn}> message is too large")


def send_systemd_ready():
    """
    Send the 'READY=1' message to systemd, indicating that all initializations are complete (no errors)
    and dependent processes may be started (this process's unit file includes [Service] Type=notify)

    """
    address = os.getenv('NOTIFY_SOCKET')
    if not address:
        rgpio_shared_gpios.debug("Ready notification to systemd NOT SENT - Not running under systemd")
        return                                      # Not running under systemd with Type=notify

    if address.startswith('@'):                     # systemd's abstract-socket notation
        address = '\0' + address[1:]

    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.sendto(b'READY=1', address)
        rgpio_shared_gpios.debug("Ready notification to systemd SENT")


def handle_signal(signum, frame):
    rgpio_shared_gpios.info(f"Received signal {signum} - shutting down")
    shutdown_event.set()


#=====================================================================================
#  c l i
#=====================================================================================

def cli():

    global args
    global config

    import argparse
    import importlib.metadata
    __version__ = importlib.metadata.version(__package__ or __name__)

    set_toolname (TOOLNAME)
    core.tool.config_dir =      '~/.config/cjn_PiTools'

    parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('Command', nargs='?', choices=['status', 'taillog', ''], default='',
                        help="Commands (see --help)")

    parser.add_argument('-c', '--config-file', type=str, default=CONFIG_FILE_DEF,
                        help=f"Path to the config file (Default <{CONFIG_FILE_DEF}> in user config directory <{core.tool.config_dir}>)")
    parser.add_argument('--service', action='store_true',
                        help="Start the initW1buses initialization")
    parser.add_argument('-z', '--log-console', action='store_true',
                        help="Force logging to the console, overriding any config LogFile param")
    parser.add_argument('-v', '--verbose', action='count', default=0,
                        help="Log debug-level status and activity messages")

    parser.add_argument('--setup-user', action='store_true',
                        help="Install starter files in user space")
    parser.add_argument('-V', '--version', action='version', version='%(prog)s ' + __version__,
                        help="Print version number and exit")
    args = parser.parse_args()


    # ----------- s e t u p - u s e r -----------
    if args.setup_user:
        logging.getLogger('cjnfuncs.deployfiles').setLevel(logging.INFO)
        deploy_files([
            { 'source': CONFIG_FILE_DEF,              'target_dir': 'CONFIG_DIR', 'file_stat': 0o644, 'dir_stat': 0o755},
            { 'source': 'rgpio_shared_gpios.service', 'target_dir': 'CONFIG_DIR', 'file_stat': 0o644},
            ]) #, overwrite=True)
        sys.exit()


    # Load config file and setup logging
    call_logfile_override = True  if args.log_console or not args.service   else False
    try:
        config = config_item(args.config_file)
        config.loadconfig(call_logfile_wins=call_logfile_override)
    except Exception:
        rgpio_shared_gpios.exception (f"Failed loading config file <{args.config_file}> - Aborting")
        sys.exit(1)

    ll = [config.getcfg('LogLevel', logging.WARNING), logging.INFO, logging.DEBUG][args.verbose]
    set_logging_level(ll, 'cjn_PiTools.rgpio_shared_gpios')
    

    rgpio_shared_gpios.warning (f"========== {core.tool.toolname} ({__version__}), pid {os.getpid()} ==========")
    rgpio_shared_gpios.warning (f"Config file <{config.config_full_path}>")


    # Make sure there is one and only one rgpiod process running
    rgpiod_pids = [
        proc.pid
        for proc in psutil.process_iter(['pid', 'name'])
            if proc.info['name'] == 'rgpiod'
        ]
    if len(rgpiod_pids) != 1:
        rgpio_shared_gpios.error (f"Expecting 1 running copy of rgpiod, found <{len(rgpiod_pids)}> - Aborting")
        sys.exit(1)
    rgpiod_pid = rgpiod_pids[0]
    rgpio_shared_gpios.debug (f"Identified rgpiod pid <{rgpiod_pid}>")


    # ----------- S E R V I C E -----------
    if args.service:
        return shared_gpios_server()


    command = args.Command.lower()

    # ----------- S T A T U S -----------
    if command == 'status':
        print ("--------- Service status --------------------")
        print (f"\n{subprocess.run(['systemctl', 'status', 'rgpio_shared_gpios.service'],   capture_output=True, text=True).stdout}")
        print (f"\n{subprocess.run(['systemctl', 'status', 'rgpiod.service'],               capture_output=True, text=True).stdout}")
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


    parser.print_help()


if __name__ == '__main__':
    sys.exit(cli())
