import json
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

MODEL = Path("config/openbis_config.json")
SHARED_SECTIONS = (
    "Projects",
    "Collections",
    "Simulations",
    "Simulation Export Types",
    "Workchain Viewers",
    "Workchain Result Viewers",
    "OpenBIS Types",
    "OpenBIS Materials Concepts Types",
)


def shared_model():
    config = json.loads(MODEL.read_text(encoding="utf-8"))
    return json.dumps({key: config[key] for key in SHARED_SECTIONS})


class BuildApp(build_py):
    def run(self):
        super().run()
        if getattr(self, "editable_mode", False):
            return  # Read the checkout's deployment configuration directly.
        target = Path(self.build_lib) / "aiida_openbis" / "openbis_defaults.json"
        target.write_text(shared_model(), encoding="utf-8")


class BuildSource(sdist):
    def make_release_tree(self, base_dir, files):
        super().make_release_tree(base_dir, files)
        target = Path(base_dir) / MODEL
        # setuptools can hardlink staged files to the checkout.
        target.unlink()
        target.write_text(shared_model(), encoding="utf-8")


setup(cmdclass={"build_py": BuildApp, "sdist": BuildSource})
