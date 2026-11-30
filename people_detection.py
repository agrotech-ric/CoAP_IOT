"""Compatibility entry point for the installed camera_ai.service."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("prototypes.people_detection.detect", run_name="__main__")
