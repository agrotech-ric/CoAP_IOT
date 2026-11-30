# Photo gallery and Raspberry Pi uploader

This side experiment stores individual photographs sent by a device and provides a date-based browser. It is separate from the live-video and person-detection pipelines.

## Files and flow

```text
Raspberry Pi → multipart POST /photos → runtime/uploads/photos/
                                             ↓
Browser → gallery login → list → detail / download
```

| File | Role |
|---|---|
| `tools/photo_upload/upload.py` | Send one image from a device |
| `tools/photo_upload/send_photo.py` | Compatibility entry point, defaulting to `/home/pi/photo.jpg` |
| `coap_iot/server.py` | Upload, login, listing and file routes |
| `coap_iot/templates/top_secret_gallery.html` | Gallery page |
| `coap_iot/templates/photo_detail.html` | Image detail and download page |

## Configure and send a photo

The server needs `PHOTO_UPLOAD_TOKEN`, `PHOTO_GALLERY_PASSWORD` and an independent `FLASK_SECRET_KEY`. Set the same upload token on the sender. The viewing password is separate: the upload key does not grant access to the gallery.

Install the sender's small dependency list in a Raspberry Pi environment:

```bash
python -m pip install -r tools/photo_upload/requirements.txt
```

Store sender settings in a private file selected by `COAP_PHOTO_ENV_FILE`, or in the root `.photo-upload.env`. It may contain `PHOTO_UPLOAD_TOKEN` and `PHOTO_UPLOAD_URL`. The script's default destination is the existing Agrotech deployment; set `--url` explicitly when testing another server.

```bash
export COAP_PHOTO_ENV_FILE=/absolute/path/to/private/photo-upload.env
python -m tools.photo_upload.upload /path/to/photo.jpg \
  --device-id raspberry-pi-1 \
  --url https://example.org/dashboard/photos
```

Equivalent HTTP request, with an upload token already loaded into your shell:

```bash
curl --fail-with-body \
  -H "X-API-Key: $PHOTO_UPLOAD_TOKEN" \
  -F 'device_id=raspberry-pi-1' \
  -F 'photo=@/path/to/photo.jpg' \
  https://example.org/dashboard/photos
```

The multipart field must be named `photo`. Accepted signatures are JPEG, PNG and WebP. The entire request is limited to 20 MiB, so leave room for multipart overhead. The check recognizes file signatures; it does not fully decode or validate the image.

A successful upload returns HTTP 201 with `ok: true` and photo metadata: ID, stored filename, device ID, size and UTC upload time. HTTP 400 indicates a missing file/name, 401 a wrong key, 413 an oversized request, 415 an unsupported signature and 503 missing server configuration.

## View and download

Open `/top-secret` under the application's URL prefix. For API use, log in and retain the session cookie:

```bash
BASE_URL=https://example.org/dashboard
curl --fail-with-body --cookie-jar /tmp/coap-gallery.cookies \
  --json '{"password":"<gallery-password>"}' \
  "$BASE_URL/top-secret/login"

curl --fail-with-body --cookie /tmp/coap-gallery.cookies \
  "$BASE_URL/photos/list?date=2026-11-30"
```

Use HTTPS: the session cookie is marked Secure. The listing returns `date`, `available_dates` and `photos`; each photo includes its filename, size, upload time, image URL and detail URL. Without a date, the server selects the newest available day. File URLs also require the gallery session. `POST /top-secret/logout` clears it.

## Storage and dates

Images are saved in `runtime/uploads/photos/`, unless `PHOTO_UPLOAD_DIR` overrides it. Stored names combine a sanitized device ID, UTC timestamp and random suffix. Writes use a temporary file followed by atomic replacement.

Gallery dates are derived from file modification times in `Asia/Almaty`. Preserve modification times when copying the archive. Uploaded images and private configuration are excluded from Git.

## Status and checks

The server-side upload and viewing paths have regression coverage. The uploader experiment was reported stopped on 2026-11-30; the current state of the remote Raspberry Pi has not been independently checked. Restarting the experiment requires the current private upload key on the device.

Use a synthetic image and isolated runtime for testing. The repository does not document an automatic capture schedule, plant-growth analysis or experimental findings; the uploader sends a file supplied by its caller.
