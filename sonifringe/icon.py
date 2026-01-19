"""
SoniFringe Application Icon
Generates a circular interference fringe pattern.
"""

import numpy as np
from pathlib import Path

# Icon will be generated to this path
ICON_PATH = Path(__file__).parent / "icon.png"


def generate_icon(size=512):
    """
    Generate a circular interference fringe pattern icon.

    Creates concentric rings simulating Newton's rings / circular
    interference fringes with a subtle color gradient.
    """
    # Create coordinate grid centered at origin
    x = np.linspace(-1, 1, size)
    y = np.linspace(-1, 1, size)
    X, Y = np.meshgrid(x, y)

    # Radial distance from center
    R = np.sqrt(X**2 + Y**2)

    # Circular interference pattern
    # Use sqrt(R) for Newton's rings spacing (fringes get closer at edges)
    fringe_freq = 12  # Number of fringes
    pattern = 0.5 + 0.5 * np.cos(2 * np.pi * fringe_freq * np.sqrt(R))

    # Add slight asymmetry for visual interest (like real interference)
    asymmetry = 0.5 + 0.5 * np.cos(2 * np.pi * fringe_freq * np.sqrt(R) + X * 0.5)
    pattern = pattern * 0.7 + asymmetry * 0.3

    # Circular mask with soft edge
    mask = 1.0 - np.clip((R - 0.85) * 10, 0, 1)

    # Apply mask
    pattern = pattern * mask

    # Create RGB image with subtle blue/cyan tint (like laser light)
    # Dark fringes are dark blue, bright fringes are cyan/white
    img = np.zeros((size, size, 4), dtype=np.uint8)

    # Color gradient: dark blue -> cyan -> white
    # Red channel
    img[:, :, 0] = (pattern ** 1.5 * 200 + pattern * 55).astype(np.uint8)
    # Green channel
    img[:, :, 1] = (pattern ** 1.2 * 220 + pattern * 35).astype(np.uint8)
    # Blue channel (strongest)
    img[:, :, 2] = (pattern * 255).astype(np.uint8)
    # Alpha channel (circular mask)
    img[:, :, 3] = (mask * 255).astype(np.uint8)

    return img


def ensure_icon():
    """Generate the icon file if it doesn't exist."""
    if not ICON_PATH.exists():
        try:
            from PIL import Image
            icon_array = generate_icon(512)
            img = Image.fromarray(icon_array, mode='RGBA')
            img.save(ICON_PATH)
            print(f"Generated app icon: {ICON_PATH}")
        except ImportError:
            print("PIL not available, skipping icon generation")
        except Exception as e:
            print(f"Could not generate icon: {e}")

    return ICON_PATH if ICON_PATH.exists() else None


if __name__ == "__main__":
    # Generate icon when run directly
    from PIL import Image
    icon_array = generate_icon(512)
    img = Image.fromarray(icon_array, mode='RGBA')
    img.save(ICON_PATH)
    print(f"Icon saved to: {ICON_PATH}")
