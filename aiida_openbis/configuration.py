"""Read the deployment's openBIS model or the shared wheel defaults."""

import json
import os
from importlib.resources import files
from pathlib import Path


def read_openbis_config():
    override = os.environ.get("AIIDALAB_OPENBIS_CONFIG")
    if override:
        source = Path(override)
    else:
        app_root = Path(__file__).resolve().parents[1]
        if (app_root / "setup.cfg").is_file() and (
            app_root / "config/openbis_config.json"
        ).is_file():
            source = app_root / "config" / "openbis_config.json"
        else:
            source = files("aiida_openbis").joinpath("openbis_defaults.json")
    return json.loads(source.read_text(encoding="utf-8"))
