import json
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildApp(build_py):
    def run(self):
        super().run()
        if getattr(self, "editable_mode", False):
            return  # The editable app reads its checkout configuration directly.
        # Ship the shared model from its canonical source. The AFS log target
        # and any additional site-specific settings belong to the deployment.
        config = json.loads(Path("config/openbis_config.json").read_text("utf-8"))
        sections = (
            "Projects",
            "Collections",
            "Simulations",
            "Simulation Export Types",
            "Workchain Viewers",
            "Workchain Result Viewers",
            "OpenBIS Types",
            "OpenBIS Materials Concepts Types",
        )
        target = Path(self.build_lib) / "aiida_openbis" / "openbis_defaults.json"
        target.write_text(json.dumps({key: config[key] for key in sections}), "utf-8")


setup(cmdclass={"build_py": BuildApp})
