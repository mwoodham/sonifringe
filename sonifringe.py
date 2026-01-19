#!/usr/bin/env python3
"""
SoniFringe - Interferometer Sonification System
Entry point launcher script.

Run with: python sonifringe.py
Or:       python -m sonifringe
"""

import sys
from PyQt6.QtWidgets import QApplication

from sonifringe.app import SoniFringeWindow
from sonifringe.styles import DARK_STYLESHEET, get_dark_palette


def main():
    """Main entry point."""
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)
    app.setPalette(get_dark_palette())

    window = SoniFringeWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
