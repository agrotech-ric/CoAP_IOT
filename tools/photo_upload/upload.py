#!/usr/bin/env python3
"""Send one photo from a Raspberry Pi to the Agrotech server."""

import argparse
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(Path(os.getenv('COAP_PHOTO_ENV_FILE', str(PROJECT_DIR / '.photo-upload.env'))))


DEFAULT_URL = "https://agrotech.astanait.edu.kz/dashboard/photos"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("photo", type=Path, help="Path to a JPEG, PNG or WebP file")
    parser.add_argument("--device-id", default="raspberry-pi-1")
    parser.add_argument("--url", default=os.getenv("PHOTO_UPLOAD_URL", DEFAULT_URL))
    args = parser.parse_args()

    token = os.getenv("PHOTO_UPLOAD_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set PHOTO_UPLOAD_TOKEN before running this script")
    if not args.photo.is_file():
        raise SystemExit(f"Photo does not exist: {args.photo}")

    with args.photo.open("rb") as photo_file:
        response = requests.post(
            args.url,
            headers={"X-API-Key": token},
            data={"device_id": args.device_id},
            files={"photo": (args.photo.name, photo_file)},
            timeout=60,
        )

    if not response.ok:
        raise SystemExit(f"Upload failed ({response.status_code}): {response.text}")
    print(response.json())


if __name__ == "__main__":
    main()
