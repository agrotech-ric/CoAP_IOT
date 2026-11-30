#!/usr/bin/env python3
"""Compatibility entry point. Set PHOTO_UPLOAD_TOKEN in the environment."""

import sys
from raspberry_upload import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("/home/pi/photo.jpg")
    main()
