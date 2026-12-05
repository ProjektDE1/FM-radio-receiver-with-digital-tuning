"""Sphinx configuration for the FM radio receiver project."""

import os
import sys

# The MicroPython sources are imported by autodoc from ../src
sys.path.insert(0, os.path.abspath("../src"))

project = "FM radio receiver with digital tuning"
author = "Samuel Pažítka, Milan Pupík, Petr Řihák"
copyright = "2026, " + author
release = "1.0"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
]

# Modules that exist only on the Pico are replaced by mocks on the PC
autodoc_mock_imports = ["machine", "micropython", "framebuf", "utime", "rp2"]
autodoc_member_order = "bysource"

html_theme = "sphinx_rtd_theme"
html_static_path = []
exclude_patterns = ["_build"]
