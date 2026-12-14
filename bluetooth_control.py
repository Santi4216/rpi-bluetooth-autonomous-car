"""Bluetooth (RFCOMM serial) command server for the rover."""

import logging
import threading
import time

from bluetooth import BluetoothSocket, PORT_ANY, RFCOMM

logger = logging.getLogger(__name__)


def parse_commands(data):
    """Turn a received packet into a list of single-character commands.

    Bytes that are not valid UTF-8 are dropped and whitespace is ignored, so a terminal app that
    sends "F\\r\\n" or batches several key presses ("FF") still works.
    """
    text = data.decode("utf-8", errors="ignore").upper()
    return [character for character in text if not character.isspace()]


def serve(rover, stop_event=None, retry_delay_s=1.0):
    """Accept Bluetooth connections and forward every command to ``rover``.

    Runs until ``stop_event`` is set (forever by default). A client that disconnects or sends
    bad data never ends the server: it goes back to waiting for the next connection.
    """
    stop_event = stop_event or threading.Event()

    try:
        server_socket = BluetoothSocket(RFCOMM)
        server_socket.bind(("", PORT_ANY))
        server_socket.listen(1)
    except Exception as error:   # PyBluez raises several exception types
        logger.error("Could not start the Bluetooth server: %s", error)
        return

    logger.info("Waiting for a Bluetooth connection on RFCOMM channel %s", server_socket.getsockname()[1])
    try:
        while not stop_event.is_set():
            try:
                client_socket, client_info = server_socket.accept()
            except Exception as error:
                logger.error("Error accepting a Bluetooth connection: %s", error)
                time.sleep(retry_delay_s)
                continue

            logger.info("Bluetooth client connected: %s", client_info)
            try:
                _handle_client(rover, client_socket)
            finally:
                client_socket.close()
                logger.info("Bluetooth connection closed")
    finally:
        server_socket.close()


def _handle_client(rover, client_socket):
    while True:
        try:
            data = client_socket.recv(1024)
        except Exception as error:
            logger.error("Error receiving Bluetooth data: %s", error)
            return
        if not data:
            return
        for command in parse_commands(data):
            rover.manual_command(command)
