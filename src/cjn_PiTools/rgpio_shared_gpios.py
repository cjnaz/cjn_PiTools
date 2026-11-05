#!/usr/bin/env python3
"""rgpio_shared_gpios

This module (using the config file)
    1) Claims and initializes Out, In, and Alert GPIOs
    2) Accepts connections from client tool scripts via rgpio_connect(), informing them of the shared rgpio chip handle and share_ID
    3) Receives and forwards Alert events to all connected clients

GPIO outputs, inputs, and alert pins are declared and configured in the config file, along with GPIO share 
setups (socket_path, share_ID, and gpiochip number).

rgpio_shared_gpios_demo provides a working example for button inputs and shared GPIO outputs driven by PiBlinky.

"""

import json
import logging
import os
import queue
import signal
import socket
import struct
import threading
import sys
from pathlib import Path
import psutil
import time

import rgpio

from cjnfuncs.core import       set_toolname, setuplogging, set_logging_level, periodic_log
from cjnfuncs.configman import  config_item
import cjnfuncs.core as core

TOOLNAME =          'rgpio_shared_gpios'
CONFIG_FILE_DEF =   'rgpio_shared_gpios.cfg'

set_toolname (TOOLNAME)

rgpio_shared_gpios= logging.getLogger('cjn_PiTools.rgpio_shared_gpios')


#=====================================================================================
#=====================================================================================
#   r g p i o _ c o n n e c t
#=====================================================================================
#=====================================================================================

def rgpio_connect(toolname, pid, socket_path, alerts_callback=None, rgpio_chip_callback=None):

    rgpio_connect_logger =            logging.getLogger('cjn_PiTools.rgpio_connect')

    while True:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)

        try:
            periodic_log(f"Connecting to rgpio_shared_gpios socket <{socket_path}>", log_level=logging.INFO,
                         logger_name='cjn_PiTools.rgpio_connect', category='rgpio_connect', log_interval='1h')
            sock.connect(socket_path)

            connect_request = {
                'type':     'new',
                'name':     toolname,
                'pid':      pid,
            }

            sock.sendall( (json.dumps(connect_request, separators=(',', ':')) + '\n').encode() )

            with sock.makefile('r', encoding='utf-8') as stream:
                for line in stream:
                    if not line.strip():
                        continue

                    event = json.loads(line)

                    if event['type'] == 'connect_ack':
                        chip_h =    event['chip_h']
                        share_id =  event['share_id']
                        rgpio_connect_logger.debug(f"rgpio_shared_gpios acknowledged connection via <{socket_path}>, chip <{chip_h}>, share_id <{share_id}>")
                        rgpio_chip_callback(chip_h, share_id)     # Pass chip, share_id to main tool script


                    if event['type'] == 'alert'  and  alerts_callback:
                        event.pop('type')
                        rgpio_connect_logger.debug(f"Alert event:  <{event}>")
                        alerts_callback(**event)               # Pass alert event to main tool script


            rgpio_connect_logger.info("rgpio_shared_gpios closed the connection")

        except FileNotFoundError:
            periodic_log(f"Socket <{socket_path}> does not exist", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='FileNotFound', log_interval='1h')

        except ConnectionRefusedError:
            periodic_log(f"rgpio_shared_gpios is not accepting connections", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='ConnectionRefused', log_interval='1h')

        except (BrokenPipeError, ConnectionResetError):
            periodic_log(f"rgpio_shared_gpios connection lost", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='ConnectionReset', log_interval='1h')

        except json.JSONDecodeError:
            periodic_log(f"received invalid JSON from rgpio_shared_gpios", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='JSONDecodeError', log_interval='1h')

        except Exception as e:
            periodic_log(f"Exception:  {e}", log_level=logging.WARNING,
                         logger_name='cjn_PiTools.rgpio_connect', category='Exception', log_interval='1h')

        finally:
            try:
                sock.close()
            except OSError:
                pass

        time.sleep(1)


#=====================================================================================
#=====================================================================================
#  r g p i o _ s h a r e d _ g p i o s
#=====================================================================================
#=====================================================================================

#=====================================================================================
#   a l e r t _ e v e n t
#=====================================================================================


def alert_event(chip, gpio, level, tick):
    """Receive callbacks from rgpiod for the configured alert events, and queue messages to the alert_queue
    for publish_events() to distribute to subscribed processes.
    
    Message (alert_queue) content:
        {
        'type':        'button',
        'button_num':   button_num,     # One of the 3 button numbers (1, 2, or 3)
        'duration':     duration,       # 'short' or 'long'
        }

    """

    alert_pin = alert_gpios[gpio]

    xx  =   f'\nAlert name:     {alert_pin['name']}\n'
    xx  +=  f'Alert chip:     {chip}\n'
    xx  +=  f'Alert gpio:     {gpio}\n'
    xx  +=  f'Level:          {level}\n'
    xx  +=  f'Tick:           {tick}'
    rgpio_shared_gpios.debug (xx)

    alert_queue.put({
        'type':         'alert',
        'chip':         chip,
        'gpio':         gpio,
        'level':        level,
        'tick':         tick
    })


alert_queue = queue.Queue()

# Maps socket -> client information
clients =           {}
clients_lock =      threading.Lock()
shutdown_event =    threading.Event()


#=====================================================================================
#  S o c k e t   h e l p e r s
#=====================================================================================

def get_sock_bytes(conn, max_bytes=4096):
    r"""
    Get socket-passed bytes list passed from rgpio_connect client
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



#=====================================================================================
#  H a n d l e   c l i e n t   c o n n e c t i o n s
#=====================================================================================

def accept_clients(listener):
    """
    Accept and save a new client connection in 'clients' and pass chip and share_ID to the new client
    """
    while not shutdown_event.is_set():
        try:
            conn, _ = listener.accept()     # wait here for incoming connection
        except OSError:
            if shutdown_event.is_set():     # Closing the listener during shutdown makes accept() raise
                return
            rgpio_shared_gpios.exception("Error accepting client")
            continue

        try:
            # Limit how long the handshake may take
            conn.settimeout(5.0)            


            # The first received line must be the client handshake
            connect_msg =   json.loads(get_sock_bytes(conn))
            rgpio_shared_gpios.debug (f"Client connect_msg:  <{connect_msg}>")

            if connect_msg.get('type') != 'new':
                raise ValueError("New client connection first message must be type <new>")

            name =          str(connect_msg['name']).strip()
            pid =           str(connect_msg['pid'])

            client = {
                'conn':     conn,
                'name':     name,
                'pid':      pid,
                }

            with clients_lock:
                clients[conn] = client

            rgpio_shared_gpios.info (f"New rgpio_shared_gpios client connection - <{client['name']}> / pid {client['pid']}")


            # Send connect_ack message to client, along with chip_h and share_ID
            xx = {}
            xx['type'] =    'connect_ack'
            xx['chip_h'] =  chip_h
            xx['share_id']= config.getcfg('share_ID')

            message =       (json.dumps(xx, separators=(',', ':')) + '\n').encode()
            
            try:
                conn.sendall(message)
            except Exception as e:          # Expect (BrokenPipeError, ConnectionResetError, OSError)
                remove_client(conn, reason= f'{type(e).__name__}: {e}')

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


def publish_events():
    """
    Broadcast every GPIO alert event to every currently connected client
    """
    while not shutdown_event.is_set():
        try:
            event = alert_queue.get(timeout=0.5)
        except queue.Empty:
            continue

        message = (json.dumps(event, separators=(',', ':')) + '\n').encode()

        with clients_lock:
            current_clients = list(clients.values())

        for client in current_clients:
            conn = client['conn']

            try:
                conn.sendall(message)
            except Exception as e:          # Expect (BrokenPipeError, ConnectionResetError, OSError)
                remove_client(conn, reason= f"{type(e).__name__}: {e}")
            # try:
            #     conn.sendall(message)
            # except (BrokenPipeError, ConnectionResetError, OSError) as e:
            #     remove_client(conn, reason=str(e))


def remove_client(conn, reason='disconnected'):
    """
    Remove client from list of connected clients
    """
    with clients_lock:
        client = clients.pop(conn, None)

    if client is not None:
        rgpio_shared_gpios.info(f"Client disconnected - <{client['name']}> / pid <{client['pid']}>, reason: <{reason}>")

    try:
        conn.close()
    except OSError:
        pass


def close_all_clients():
    with clients_lock:
        current_clients = list(clients.keys())

    for conn in current_clients:
        remove_client(conn, reason="rgpio_shared_gpios shutting down")



#=====================================================================================
#  m a i n
#=====================================================================================

def handle_signal(signum, frame):
    rgpio_shared_gpios.info(f"Received signal {signum} - shutting down")
    shutdown_event.set()


def main():
    global chip_h
    global out_qpios, in_qpios, alert_gpios

    signal.signal(signal.SIGINT,  handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)


    # Set up socket file
    socket_path_str =   config.getcfg('socket_path')    # TODO try
    socket_path_Path =  Path(socket_path_str)
    socket_path_Path.parent.mkdir(parents=True, exist_ok=True)

    try:
        socket_path_Path.unlink()        # Delete any left over socket
    except FileNotFoundError:
        pass

    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(socket_path_str)
    listener.listen(20)

    os.chmod(socket_path_Path, 0o660)    # Allow processes in the same group to connect
    rgpio_shared_gpios.info(f"Listening on <{socket_path_Path}>")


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
    callbacks =     []
    out_qpios =     {}
    in_qpios =      {}
    alert_gpios =   {}

    try:
        sbc_h = rgpio.sbc()
        chip_h = sbc_h.gpiochip_open(config.getcfg('gpiochip'))


        # Set the share ID
        sbc_h.set_share_id (chip_h, config.getcfg('share_ID'))


        # Set up gpio_Outs
        for item in config.getcfg('gpio_Outs'):
            item_def = config.getcfg(item)
            gpio = item_def['gpio']
            out_qpios[gpio] = item_def

            sbc_h.gpio_claim_output(chip_h, gpio, item_def['level'], item_def.get('lFlags', 0))
            rgpio_shared_gpios.debug (f"Initialized Output gpio <{item_def['name']}> (gpio <{gpio}>)")


        # Set up gpio_Ins
        for item in config.getcfg('gpio_Ins'):
            item_def = config.getcfg(item)
            gpio = item_def['gpio']
            in_qpios[gpio] = item_def

            sbc_h.gpio_claim_input(chip_h, gpio, config.getcfg('lFlags', 0))
            rgpio_shared_gpios.debug (f"Initialized Input gpio <{item_def['name']}> (gpio <{gpio}>)")


        # Set up gpio_Alerts
        for item in config.getcfg('gpio_Alerts'):
            item_def = config.getcfg(item)
            gpio = item_def['gpio']
            alert_gpios[gpio] = item_def

            rslt = sbc_h.gpio_claim_alert(chip_h, gpio, rgpio.BOTH_EDGES, getattr(rgpio, item_def['lFlags']))
            if rslt != 0:
                raise RuntimeError(f"gpio_claim_alert({gpio}) failed with result <{rslt}>")

            rslt = sbc_h.gpio_set_debounce_micros(chip_h, gpio, item_def['debounce_us'])
            if rslt != 0:
                raise RuntimeError(f"gpio_set_debounce_micros({gpio}) failed with result <{rslt}>")

            callback = sbc_h.callback(chip_h, gpio, rgpio.BOTH_EDGES, alert_event)
            callbacks.append(callback)

            rgpio_shared_gpios.debug (f"Initialized Alert gpio <{item_def['name']}> (gpio <{gpio}>)")


        # Loop here until termination signal
        while not shutdown_event.wait(0.5):
            pass

    except KeyboardInterrupt:
        shutdown_event.set()

    finally:
        rgpio_shared_gpios.info("Shutting down")

        for callback in callbacks:
            try:
                callback.cancel()
            except Exception as e:
                rgpio_shared_gpios.warning(f"Error cancelling callback - Proceeding with shutdown\n  {type(e).__name__}: {e}")
                pass

        if sbc_h is not None and chip_h is not None:
            try:
                sbc_h.gpiochip_close(chip_h)
            except Exception as e:
                rgpio_shared_gpios.warning(f"Error closing GPIO chip_h - Proceeding with shutdown\n  {type(e).__name__}: {e}")
                pass

        if sbc_h is not None:
            try:
                sbc_h.stop()
            except Exception as e:
                rgpio_shared_gpios.warning(f"Error stopping rgpio sbc_h - Proceeding with shutdown\n  {type(e).__name__}: {e}")
                pass

        close_all_clients()

        try:
            listener.close()
        except OSError:
            pass

        try:
            socket_path_Path.unlink()
        except Exception as e:
            rgpio_shared_gpios.warning(f"Error deleting socket file <{socket_path_Path}> - Proceeding with shutdown\n  {type(e).__name__}: {e}")
            pass

        rgpio_shared_gpios.info("shutdown complete")



#=====================================================================================
#  c l i
#=====================================================================================

def cli():

    global args
    global config

    import argparse
    import importlib.metadata
    __version__ = importlib.metadata.version(__package__ or __name__)

    set_toolname(TOOLNAME)

    parser = argparse.ArgumentParser(description=__doc__ + __version__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('-c', '--config-file', type=str, default=CONFIG_FILE_DEF,
                        help=f"Path to the config file (Default <{CONFIG_FILE_DEF})> in user/site config directory")
    parser.add_argument('-z', '--log-console', action='store_true',
                        help="Force logging to the console, overriding any config LogFile param")
    parser.add_argument('-v', '--verbose', action='count', default=0,
                        help="Log debug-level status and activity messages")
    parser.add_argument('-V', '--version', action='version', version='%(prog)s ' + __version__,
                        help="Print version number and exit")
    args = parser.parse_args()


    # Load config file and setup logging
    call_logfile_override = True  if args.log_console  else False
    try:
        config = config_item(args.config_file)
        config.loadconfig(call_logfile_wins=call_logfile_override)
    except Exception:
        rgpio_shared_gpios.exception (f"Failed loading config file <{args.config_file}> - Aborting")
        sys.exit(1)

    ll = [config.getcfg('LogLevel', logging.WARNING), logging.INFO, logging.DEBUG][args.verbose]
    set_logging_level(ll, 'cjn_PiTools.rgpio_shared_gpios')
    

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

    rgpio_shared_gpios.warning (f"========== {core.tool.toolname} ({__version__}), pid {os.getpid()} ==========")
    rgpio_shared_gpios.warning (f"Config file <{config.config_full_path}>")

    main()


if __name__ == '__main__':
    sys.exit(cli())
