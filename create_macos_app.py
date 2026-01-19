#!/usr/bin/env python3
"""
Create a minimal macOS .app bundle for SoniFringe.
This allows the app to show "SoniFringe" in the dock instead of "Python".

Run: python create_macos_app.py
Then: open SoniFringe.app
"""

import os
import stat
import subprocess
from pathlib import Path

APP_NAME = "SoniFringe"
BUNDLE_ID = "com.sonifringe.app"

# Get the directory containing this script
SCRIPT_DIR = Path(__file__).parent.resolve()
APP_PATH = SCRIPT_DIR / f"{APP_NAME}.app"


def create_app_bundle():
    """Create the .app bundle structure."""

    # Create directory structure
    contents = APP_PATH / "Contents"
    macos = contents / "MacOS"
    resources = contents / "Resources"

    macos.mkdir(parents=True, exist_ok=True)
    resources.mkdir(parents=True, exist_ok=True)

    # Find Python interpreter
    python_path = subprocess.check_output(["which", "python3"]).decode().strip()

    # Create the launcher script
    launcher = macos / APP_NAME
    launcher_content = f'''#!/bin/bash
# SoniFringe launcher

# Get the directory where the .app bundle is located
APP_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"

# Change to the project directory
cd "$APP_DIR"

# Run the Python module
exec "{python_path}" -m sonifringe "$@"
'''

    launcher.write_text(launcher_content)

    # Make launcher executable
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # Create Info.plist
    info_plist = contents / "Info.plist"
    info_plist_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>{APP_NAME}</string>
    <key>CFBundleDisplayName</key>
    <string>{APP_NAME}</string>
    <key>CFBundleIdentifier</key>
    <string>{BUNDLE_ID}</string>
    <key>CFBundleVersion</key>
    <string>1.0.0</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>CFBundleExecutable</key>
    <string>{APP_NAME}</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>LSMinimumSystemVersion</key>
    <string>10.13</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSCameraUsageDescription</key>
    <string>SoniFringe needs camera access to capture interference patterns.</string>
    <key>NSMicrophoneUsageDescription</key>
    <string>SoniFringe may need microphone access for audio input.</string>
</dict>
</plist>
'''

    info_plist.write_text(info_plist_content)

    # Convert PNG icon to ICNS
    png_icon = SCRIPT_DIR / "sonifringe" / "icon.png"
    icns_icon = resources / "AppIcon.icns"

    if png_icon.exists():
        try:
            # Create iconset directory
            iconset = resources / "AppIcon.iconset"
            iconset.mkdir(exist_ok=True)

            # Generate icon sizes using sips
            sizes = [16, 32, 64, 128, 256, 512]
            for size in sizes:
                # Standard resolution
                out_file = iconset / f"icon_{size}x{size}.png"
                subprocess.run([
                    "sips", "-z", str(size), str(size),
                    str(png_icon), "--out", str(out_file)
                ], capture_output=True)

                # Retina resolution (2x)
                if size <= 256:
                    out_file_2x = iconset / f"icon_{size}x{size}@2x.png"
                    subprocess.run([
                        "sips", "-z", str(size*2), str(size*2),
                        str(png_icon), "--out", str(out_file_2x)
                    ], capture_output=True)

            # Convert iconset to icns
            subprocess.run([
                "iconutil", "-c", "icns", str(iconset), "-o", str(icns_icon)
            ], capture_output=True)

            # Clean up iconset
            import shutil
            shutil.rmtree(iconset)

            print(f"Created icon: {icns_icon}")
        except Exception as e:
            print(f"Warning: Could not create .icns icon: {e}")
            print("The app will work but may show a generic icon.")

    print(f"\nCreated: {APP_PATH}")
    print(f"\nTo run SoniFringe:")
    print(f"  open {APP_PATH}")
    print(f"\nOr double-click SoniFringe.app in Finder.")
    print(f"\nTo add to Dock: drag SoniFringe.app to your Dock.")


if __name__ == "__main__":
    create_app_bundle()
