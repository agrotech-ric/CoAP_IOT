# Original CoAP transport

This is the actual CoAP implementation, separate from the main HTTP/Flask application.

- `CoAP_server.py` exposes `/sensor/data` through aiocoap on port 5683.
- `CoAP_client.py` sends a sample JSON payload to a source-configured LAN URI.
- `bot.py` is an earlier Telegram server-status bot; it uses private `BOT_TOKEN` configuration.

From the repository root, with aiocoap installed:

```bash
export COAP_DATA_DIR=/absolute/path/to/coap-test-runtime
python -m prototypes.coap_transport.CoAP_server
```

The server writes `measurements/csv_data/DD-MM-YYYY.csv` under that runtime directory. The header is `timestamp,sensor1,sensor2,sensor3,sensor4,sensor5`.

Review the destination URI before running `python -m prototypes.coap_transport.CoAP_client`: it sends a request to the configured device/server. The prototype is retained as an earlier transport experiment and does not have the full validation or authentication of the main application. Do not start its bot alongside the production bot with the same token.
