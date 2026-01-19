"""
SoniFringe Entry Point
Run with: python -m sonifringe
"""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon

from .app import SoniFringeWindow
from .styles import DARK_STYLESHEET, get_dark_palette


def _setup_macos_app_identity(icon_path):
    """Set the app name and dock icon on macOS using PyObjC."""
    try:
        from AppKit import NSApplication, NSImage, NSRunningApplication
        from Foundation import NSBundle, NSProcessInfo
        import ctypes

        # Method 1: Set process name via libc
        try:
            libc = ctypes.CDLL(None)
            # setprogname changes what shows in Activity Monitor
            libc.setprogname(b'SoniFringe')
        except Exception:
            pass

        # Method 2: Set via NSProcessInfo (affects some displays)
        try:
            proc_info = NSProcessInfo.processInfo()
            # This is read-only in newer macOS, but try anyway
        except Exception:
            pass

        # Method 3: Modify the bundle info dict
        try:
            bundle = NSBundle.mainBundle()
            info = bundle.infoDictionary()
            if info is not None:
                info['CFBundleName'] = 'SoniFringe'
                info['CFBundleDisplayName'] = 'SoniFringe'
        except Exception:
            pass

        # Set dock icon
        ns_app = NSApplication.sharedApplication()
        if icon_path:
            ns_image = NSImage.alloc().initWithContentsOfFile_(str(icon_path))
            if ns_image:
                ns_app.setApplicationIconImage_(ns_image)

        return True
    except ImportError:
        pass  # PyObjC not installed
    except Exception:
        pass
    return False


def main():
    """Main entry point."""
    app = QApplication(sys.argv)
    app.setApplicationName("SoniFringe")
    app.setStyleSheet(DARK_STYLESHEET)
    app.setPalette(get_dark_palette())

    # Set application icon and identity
    try:
        from .icon import ensure_icon
        icon_path = ensure_icon()
        if icon_path:
            app.setWindowIcon(QIcon(str(icon_path)))
        # On macOS, set dock icon and app name via PyObjC
        if sys.platform == 'darwin':
            _setup_macos_app_identity(icon_path)
    except Exception:
        pass  # Icon is optional

    window = SoniFringeWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
