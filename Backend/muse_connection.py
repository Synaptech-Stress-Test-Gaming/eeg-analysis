"""Find and connect to a Muse 2 headset through a BLED112 Bluetooth dongle.

The dongle is found by its USB hardware ID (vendor/product), not by port name,
so it works through USB hubs and adapters and when the dongle moves ports.

Usage:
    from muse_connection import connect_muse

    board = connect_muse()            # first Muse found
    board = connect_muse("Muse-1A2B") # a specific headset

Run this file directly to print the dongle port and test a connection:
    python Backend/muse_connection.py
    python Backend/muse_connection.py --port /dev/cu.usbmodem11 --name Muse-1A2B
"""

import argparse
import os

from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams
from serial.tools import list_ports

# Silicon Labs / Bluegiga BLED112 USB dongle
BLED112_VID = 0x2458
BLED112_PID = 0x0001

MUSE_BOARD_ID = BoardIds.MUSE_2_BLED_BOARD.value


class MuseConnectionError(RuntimeError):
    """Raised when the dongle or headset cannot be found."""


def find_bled112_ports():
    """Return the serial port paths of every BLED112 dongle plugged in."""
    return [
        p.device
        for p in list_ports.comports()
        if p.vid == BLED112_VID and p.pid == BLED112_PID
    ]


def find_bled112_port():
    """Return one BLED112 port, or raise if there are none. If there are multiple, return the first."""
    ports = find_bled112_ports()
    if not ports:
        raise MuseConnectionError(
            "BLED112 dongle not found. Check that it is plugged in and that "
            "the hub or adapter is powered."
        )
    return ports[0]


def connect_muse(muse_name=None, timeout=15, attempts=3, port=None):
    """Prepare a BrainFlow session with a Muse 2 and return the board.

    muse_name: the headset's name, e.g. "Muse-1A2B". If omitted, the
    MUSE_NAME environment variable is used; if that is unset, BrainFlow
    connects to the first Muse it finds.
    timeout: seconds the dongle searches for the headset on each attempt.
    BrainFlow's default is short, and the search often misses the headset.
    attempts: how many times to search before giving up.
    port: the dongle's serial port. If omitted, it is found automatically.

    The caller should call board.release_session() when finished.
    """
    if muse_name is None:
        muse_name = os.environ.get("MUSE_NAME", "")
    target = muse_name or "any Muse"

    params = BrainFlowInputParams()
    params.serial_port = port or find_bled112_port()
    params.serial_number = muse_name
    params.timeout = timeout

    last_error = None
    for attempt in range(1, attempts + 1):
        print(f"Connecting to {target} via {params.serial_port} "
              f"(attempt {attempt}/{attempts}, up to {timeout}s)...", flush=True)
        board = BoardShim(MUSE_BOARD_ID, params)
        try:
            board.prepare_session()
            print("Connected.", flush=True)
            return board
        except Exception as e:
            last_error = e
            print(f"  Failed: {e}", flush=True)

    raise MuseConnectionError(
        f"Using dongle at {params.serial_port}, but could not connect to "
        f"{target} after {attempts} attempts. Check that the headset is on, "
        f"charged (it may be out of power), and not connected to the Muse app."
    ) from last_error


def main():
    parser = argparse.ArgumentParser(
        description="Find the BLED112 dongle and test a connection to a Muse 2."
    )
    parser.add_argument("--port", help="dongle serial port (default: auto-detect)")
    parser.add_argument("--name", help='headset name, e.g. "Muse-1A2B" (default: first Muse found)')
    args = parser.parse_args()

    port = args.port
    if port:
        print("Using given port:", port)
    else:
        ports = find_bled112_ports()
        print("BLED112 dongle ports:", ports or "none found")
        if not ports:
            raise SystemExit(1)
        port = ports[0]

    try:
        board = connect_muse(args.name, port=port)
    except MuseConnectionError as e:
        print(e)
        raise SystemExit(1)

    print("Connection works. Releasing the headset.")
    board.release_session()


if __name__ == "__main__":
    main()
