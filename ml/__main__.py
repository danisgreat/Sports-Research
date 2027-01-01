import os
import sys

from ml.commands import LEARN_COMMANDS

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")   # as in ml.run: before numpy loads, so results do not depend on the entry point

if sys.argv[1:] and sys.argv[1] in LEARN_COMMANDS:
    import importlib

    importlib.import_module(LEARN_COMMANDS[sys.argv[1]]).main(sys.argv[2:])
else:
    from ml.run import main

    main(sys.argv[1:])
