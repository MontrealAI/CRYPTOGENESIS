"""Linux net namespace and process-tree sampler for a single private stack."""
import json
import os
from pathlib import Path
import threading
import time
import psutil


def storage(path):
    size = 0
    for p in path.rglob("*"):
        try:
            if p.is_file() and not p.is_symlink():
                size += p.stat().st_size
        except FileNotFoundError:
            pass
    return size


def loop_tx():
    return psutil.net_io_counters(pernic=True, nowrap=False)["lo"].bytes_sent


class Meter:
    def __init__(self, path, others=()):
        self.path = path
        self.ps = [psutil.Process(pid) for pid in [os.getpid(), *others]]
        self.peak = 0
        self.stop = threading.Event()

    def sample(self):
        rss, cpu = 0, 0
        for p in self.ps:
            usage = p.cpu_times()
            cpu += usage.user + usage.system
            rss += p.memory_info().rss
        self.peak = max(self.peak, rss)
        return cpu

    def poll(self):
        while not self.stop.wait(.1):
            self.sample()

    def start(self):
        self.disk0, self.net0 = storage(self.path), loop_tx()
        self.t0, self.cpu0 = time.monotonic_ns(), self.sample()
        self.thread = threading.Thread(target=self.poll, daemon=True)
        self.thread.start()

    def end(self):
        self.stop.set()
        self.thread.join()
        cpu = self.sample() - self.cpu0
        net = loop_tx() - self.net0
        return dict(wall_ns=time.monotonic_ns()-self.t0, cpu_s=round(cpu, 6),
                    peak_rss_bytes=self.peak, loopback_tx_bytes=net if net else None,
                    disk_delta_bytes=storage(self.path)-self.disk0,
                    processes=len(self.ps), affinity=sorted(os.sched_getaffinity(0)))
