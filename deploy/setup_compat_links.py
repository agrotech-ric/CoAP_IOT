#!/usr/bin/env python3
"""Create host-local aliases needed by legacy nginx and service configurations."""

import argparse
from pathlib import Path


def setup_links(root):
    for name, target in {
        "static": "coap_iot/static",
        "flask_app": "prototypes/charts_socketio",
    }.items():
        link = root / name
        destination = root / target
        if not destination.is_dir():
            raise RuntimeError(f"Required directory is missing: {destination}")
        if link.is_symlink():
            if link.resolve() != destination.resolve():
                raise RuntimeError(f"Refusing to replace a different symlink: {link}")
        elif link.exists():
            raise RuntimeError(f"Refusing to replace an existing path: {link}")
        else:
            link.symlink_to(target, target_is_directory=True)
        print(f"{name} -> {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1],
        help="Checkout root; defaults to the parent of this deploy directory",
    )
    args = parser.parse_args()
    setup_links(args.root.resolve())


if __name__ == "__main__":
    main()
