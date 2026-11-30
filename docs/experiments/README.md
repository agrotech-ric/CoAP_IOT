# Experiments and supporting work

The main application focuses on growbox monitoring. The repository also retains separate data-collection experiments and earlier implementations. Their presence does not imply that every device or prototype is currently running.

| Direction | Documentation | State recorded on 2026-11-30 |
|---|---|---|
| Raspberry Pi photographs | [Photo gallery](../components/photo-gallery.md) | Server routes implemented and tested; remote sender reported stopped |
| Separate water readings | [Water measurements](water-measurements.md) | Dedicated ingestion, CSV storage, browser and ZIP export |
| Camera transport and person detection | [Cameras](cameras.md) | Person detector deployed; standalone HLS/WebRTC/MJPEG tools also retained |
| Original CoAP transport | [CoAP prototype](../../prototypes/coap_transport/README.md) | Original client/server implementation retained |
| Earlier dashboard approaches | [Prototype index](../../prototypes/README.md) | Polling, Socket.IO and earlier ingestion/dashboard implementations retained |

Each guide describes the files, data flow, setup, checks and known limits. Physical experiment objectives, sensor calibration and findings are included only where supported by the available records. The `consumption` field in the water experiment still needs an owner-provided definition.

Runtime measurement directories are not source-code directories. Water-experiment CSV files belong in `runtime/measurements/experiment/`; code and documentation belong in the repository directories above.
