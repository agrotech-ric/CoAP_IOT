# Dashboard variants

`root_stream.html` preserves the former root-level `new_dashboard(stream).html`. It differs from the active template and is not currently rendered by the main routes.

The active version is `coap_iot/templates/new_dashboard(stream).html`. Other retained templates include `new_dashboard.html` and `new_dashboard(fake stream).html` in that same template directory. They represent different camera/display approaches and must not be treated as interchangeable duplicates.

This directory is source history for comparison; it has no standalone server entry point. Preserve the variant when changing the active dashboard unless its removal is explicitly agreed.
