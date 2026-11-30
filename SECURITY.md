# Security

Credentials are loaded from private configuration files and are excluded from Git. Variable names are listed in [`.env.example`](.env.example). Photo uploads and gallery viewing use separate credentials. Flask and MicroTrack share the JWT signing secret.

## Known boundaries

- ESP32 ingestion does not currently authenticate individual devices. Numeric validation is not device authentication.
- Earlier standalone prototypes do not provide all the protections of the main server and should not be exposed as public services.
- The experiment browser and archive retain their existing access behavior; see [the experiment documentation](docs/experiments/water-measurements.md).
- Photo validation checks file signatures, not complete image decoding.

## Reporting

A dedicated private reporting address and response schedule have not been established. Arrange a private contact method with the repository owner before sharing sensitive details. Do not post credentials, subscriber information or private photos in a public issue.

The [security maintenance record](docs/history/security-2026-11-30.md) describes earlier changes. It is a dated record, not a claim that no other vulnerabilities exist.
