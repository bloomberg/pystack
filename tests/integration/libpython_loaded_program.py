import ctypes
import os
import sys
import time

ctypes.CDLL(os.environ["LIBPYTHON_PATH"])


def first_func():
    second_func()


def second_func():
    fifo = sys.argv[1]
    with open(fifo, "w") as fifo:
        fifo.write("ready")
    time.sleep(1000)


first_func()
