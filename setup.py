"""Select the installed initializer while preserving the frozen guide input."""
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPy(build_py):
    """Bind only the installed initializer to its distinct tracked source."""

    def find_package_modules(self, package, package_dir):
        return [
            (p, module, "distribution/cryptogenesis/__init__.py"
             if (p, module) == ("cryptogenesis", "__init__") else path)
            for p, module, path in super().find_package_modules(package, package_dir)
        ]

    def get_source_files(self):
        return [*super().get_source_files(), "cryptogenesis/__init__.py"]


setup(cmdclass={"build_py": BuildPy})
