# JWT integration overlay for MicroTrack

These files are the changes applied to the separate Go service at /home/iot/MicroTrack. They must be overlaid on the existing MicroTrack source tree, not compiled as a standalone project. No .env, MongoDB credentials or executable binaries are included.

Both Flask and MicroTrack require the same random JWT_SECRET. The systemd drop-in ../microtrack-jwt.conf loads it from /etc/coap-iot-jwt.env. Run go test ./... and go build in the complete MicroTrack project after applying these files.
