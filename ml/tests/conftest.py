"""Worker count for ``pytest ml/tests -n auto``: one per logical CPU, fewer when memory is short."""
import ctypes
import os
import sys

import pytest

GB_PER_WORKER = 0.4  # about 0.2 measured on Windows; the rest is headroom for the git processes tests start


def free_gb():
    if sys.platform == "win32":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (k, ctypes.c_ulonglong) for k in ("total", "free", "page_total", "page_free", "v_total", "v_free", "v_ext")]
        s = Status(length=ctypes.sizeof(Status))
        return s.free / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            return next(int(line.split()[1]) for line in f if line.startswith("MemAvailable")) / 2**20
    except (OSError, StopIteration):
        return None


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers(config):
    free = free_gb()
    return max(1, min(os.cpu_count() or 1, 4 if free is None else int(free / GB_PER_WORKER)))
