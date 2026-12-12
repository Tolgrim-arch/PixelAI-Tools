"""Include the single-source procedural library in built distributions."""

from pathlib import Path
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithLibrary(build_py):
    def run(self):
        super().run()
        project_root = Path(__file__).parent
        package_root = Path(self.build_lib) / "pixelai"
        shutil.copytree(project_root / "library", package_root / "library", dirs_exist_ok=True)

        asset_root = package_root / "agent_assets"
        for name in ("SKILL.md", ".agents", "docs", "skills"):
            source = project_root / name
            target = asset_root / name
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True)
            elif source.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)


setup(cmdclass={"build_py": BuildWithLibrary})
