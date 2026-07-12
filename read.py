#!/usr/bin/env python3
"""Read RFID tags with an MFRC522 reader on a Raspberry Pi 5.

Requires (inside your venv):
    pip install mfrc522
    pip uninstall -y RPi.GPIO
    pip install rpi-lgpio

Run with:  python3 read_rfid.py   (Ctrl+C to quit)
"""

from time import sleep
import RPi.GPIO as GPIO          # on the Pi 5 this is actually rpi-lgpio
from mfrc522 import SimpleMFRC522

reader = SimpleMFRC522()

try:
    while True:
        print("Hold a tag near the reader...")
        uid, text = reader.read()        # blocks until a tag is detected
        print(f"  UID:  {uid}")
        print(f"  Text: {text.strip()!r}")
        print("-" * 32)
        sleep(2)                         # debounce so one tap isn't read twice
except KeyboardInterrupt:
    print("\nStopping.")
finally:
    GPIO.cleanup()
