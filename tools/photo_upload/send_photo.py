#!/usr/bin/env python3
"""Compatibility entry point. Set PHOTO_UPLOAD_TOKEN in the environment."""

import sys
from pathlib import Path
# Also support direct execution on a Raspberry Pi.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.photo_upload.upload import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("/home/pi/photo.jpg")
    main()
