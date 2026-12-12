"""Run both installed TEST consoles without writing into verified packages.

Keep this bootstrap outside the three inventory-checked package directories.
Importing any one of them before isolated startup could create bytecode there.
"""
import os
import sys


def operator():
    os.execv(sys.executable, [sys.executable, "-IB", "-m", "cryptogenesis.useful_operator", *sys.argv[1:]])


def work():
    os.execv(sys.executable, [sys.executable, "-IB", "-m", "cryptogenesis.useful_work", *sys.argv[1:]])
