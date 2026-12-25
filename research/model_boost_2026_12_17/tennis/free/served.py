"""Which model files are served.

params/          made without a single private row; this folder may be shared.
params_private/  in the private data folder of this computer only: the same model with the results of umpiry.com, whose terms allow personal use only.
The private folder is used when it is there.  To drop those results, delete (or rename) that one folder: nothing else has to be changed."""
from pathlib import Path

SHARED = Path(__file__).resolve().parent / "params"
PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/free/params_private"


def folder():
    return PRIVATE if (PRIVATE / "free_params.json").exists() else SHARED
