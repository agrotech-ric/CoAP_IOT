"""Compatibility WSGI entry point; implementation: coap_iot.server."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("coap_iot.server", run_name="__main__")
else:
    from coap_iot.server import app
