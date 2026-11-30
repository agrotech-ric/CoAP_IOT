# MicroTrack JWT integration overlay

This directory contains changes applied to the separate Go service at `/home/iot/MicroTrack`. It is not a complete project: `go.mod` and other required source files are absent. Apply the files to the full MicroTrack source tree rather than trying to build this directory alone.

Flask and MicroTrack need the same private random `JWT_SECRET`. [`../systemd/microtrack-jwt.conf`](../systemd/microtrack-jwt.conf) loads it from `/etc/coap-iot-jwt.env` in the existing installation.

After applying the overlay, run these commands in the **complete MicroTrack project**:

```bash
go test ./...
go build
```

The overlay includes JWT configuration, authentication handling, middleware and route changes. MongoDB configuration, private environment files and executable binaries are not included.
