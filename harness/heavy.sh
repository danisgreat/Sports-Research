#!/bin/bash
# Run one heavy (over ~20 s) command under one of 3 machine-wide slots, single-threaded.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
L="$(cd "$(dirname "$0")/.." && pwd)/locks"; mkdir -p "$L"
while :; do for i in 1 2 3; do exec 9>"$L/slot$i"; if flock -n 9; then "$@"; exit $?; fi; done; sleep 2; done
