# Photo uploader

A small Raspberry Pi client that sends one image file to the gallery server. [Protocol, setup and status](../../docs/components/photo-gallery.md).

```bash
python -m pip install -r tools/photo_upload/requirements.txt
export COAP_PHOTO_ENV_FILE=/absolute/path/to/private/photo-upload.env
python -m tools.photo_upload.upload /path/to/photo.jpg \
  --device-id raspberry-pi-1 \
  --url https://example.org/dashboard/photos
```

Set `PHOTO_UPLOAD_TOKEN` in private configuration. The script defaults to the existing Agrotech server unless `PHOTO_UPLOAD_URL` or `--url` selects another destination. Running it uploads a real file; it is not a dry run.

`send_photo.py` retains the earlier default path `/home/pi/photo.jpg`. No automatic capture or scheduling service is included in this tool.
