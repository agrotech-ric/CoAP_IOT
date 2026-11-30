# Firmware assets

`binaries/` contains the firmware images retained from the server. Arduino `.ino` sources and a reproducible build setup were not present in the original repository, so these files do not constitute a complete firmware development project.

| Route | File |
|---|---|
| `/firmware1` | `binaries/BlackBoxCloud.ino.bin` |
| `/firmware2` | `binaries/soil_humi_temp.ino.bin` |
| `/firmwareexperiment` | `binaries/soil_humi_temp.ino.bin` |

`status.txt` supplies `/update`: a value of `1` reports an available update. Other binary variants are retained as project assets; their target hardware and experiment association are not established by their names alone.

Do not replace an image with a similarly named file without checking the device contract. Binary contents and distribution rights need owner review before public release.
