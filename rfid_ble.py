#!/usr/bin/env python3
"""
Read RFID tags with an MFRC522 reader on a Raspberry Pi 5 and broadcast each
tag's UID over Bluetooth Low Energy using the Nordic UART Service (NUS).

This is the Raspberry Pi (Linux / BlueZ) equivalent of the CircuitPython
`UARTService` used in the QT Py ESP32 reference sketch. A phone running
nRF Connect / nRF Toolbox (or any app that speaks the Nordic UART Service)
can connect to "RFIDReader" and will receive the UID as text every time a
tag is tapped.

--------------------------------------------------------------------------
SETUP (run once, on the Pi)
--------------------------------------------------------------------------
BlueZ and the GObject / D-Bus Python bindings are system packages, so the
cleanest path is a venv that can see them:

    sudo apt update
    sudo apt install -y bluez python3-gi python3-dbus

    # (re)create your venv so it can use the system gi / dbus packages
    python3 -m venv --system-site-packages env
    source env/bin/activate

    pip install bluezero mfrc522 rpi-lgpio
    pip uninstall -y RPi.GPIO        # on the Pi 5, rpi-lgpio replaces it

Run with:   python3 rfid_ble.py     (Ctrl+C to quit)
--------------------------------------------------------------------------
"""

import RPi.GPIO as GPIO              # on the Pi 5 this is actually rpi-lgpio
from mfrc522 import SimpleMFRC522

from gi.repository import GLib
from bluezero import adapter
from bluezero import peripheral
from bluezero import device

# ---- Nordic UART Service UUIDs (same as the ESP32 reference) -------------
UART_SERVICE      = '6E400001-B5A3-F393-E0A9-E50E24DCCA9E'
RX_CHARACTERISTIC = '6E400002-B5A3-F393-E0A9-E50E24DCCA9E'  # phone -> Pi
TX_CHARACTERISTIC = '6E400003-B5A3-F393-E0A9-E50E24DCCA9E'  # Pi -> phone

DEVICE_NAME = 'RFIDReader'
POLL_MS     = 250        # how often to check the reader (milliseconds)

reader = SimpleMFRC522()


class UART:
    """Holds the BLE TX characteristic once a phone subscribes to it."""
    tx_obj = None
    last_uid = None       # debounce: remember the last tag we sent

    @classmethod
    def on_connect(cls, ble_device: device.Device):
        print('Connected to ' + str(ble_device.address))

    @classmethod
    def on_disconnect(cls, adapter_address, device_address):
        print('Disconnected from ' + device_address)
        cls.tx_obj = None

    @classmethod
    def on_notify(cls, notifying, characteristic):
        # Called when the phone turns notifications on/off for the TX char.
        cls.tx_obj = characteristic if notifying else None

    @classmethod
    def send(cls, text):
        """Push a string to the connected phone (if one is subscribed)."""
        if cls.tx_obj:
            cls.tx_obj.set_value(text.encode('utf-8'))
            print('  -> sent over BLE')
        else:
            print('  (no phone subscribed yet, not sent)')


def poll_rfid():
    """Called by the BLE event loop every POLL_MS. Reads the tag WITHOUT
    blocking and transmits the UID once per tap."""
    uid = reader.read_id_no_block()      # returns an int, or None if no tag

    if uid is not None:
        if uid != UART.last_uid:         # only fire once per tap
            UART.last_uid = uid
            print(f'Tag detected -> UID: {uid}')
            UART.send(f'{uid}\n')
    else:
        UART.last_uid = None             # tag removed; allow a re-tap

    return True                          # returning True keeps the timer alive


def main():
    adapter_address = list(adapter.Adapter.available())[0].address

    rfid = peripheral.Peripheral(adapter_address, local_name=DEVICE_NAME)

    rfid.add_service(srv_id=1, uuid=UART_SERVICE, primary=True)

    # TX: Pi -> phone (notifications). This is the one that carries the UID.
    rfid.add_characteristic(
        srv_id=1, chr_id=1, uuid=TX_CHARACTERISTIC,
        value=[], notifying=False,
        flags=['notify'],
        notify_callback=UART.on_notify,
        read_callback=None, write_callback=None)

    

    rfid.on_connect = UART.on_connect
    rfid.on_disconnect = UART.on_disconnect

    # Poll the RFID reader from inside the BLE event loop (can't block it).
    GLib.timeout_add(POLL_MS, poll_rfid)

    print('=' * 43)
    print('RFID -> BLE bridge')
    print('=' * 43)
    print(f'BLE name : {DEVICE_NAME}')
    print('Service  : Nordic UART')
    print('Hold a tag near the reader...')
    print('=' * 43)

    rfid.publish()      # advertises + runs the event loop (blocks here)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopping.')
    finally:
        GPIO.cleanup()
