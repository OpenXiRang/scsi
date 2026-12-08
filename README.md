# scsi

SPC/SBC SCSI host controller IP (`RegIf` APB4 slave).

## Supported Opcodes

- `0x00` TEST UNIT READY, `0x03` REQUEST SENSE, `0x12` INQUIRY, `0x25` READ CAPACITY(10), `0x28` READ(10), `0x2A` WRITE(10).
- Optional `multiLun` support (`4` LUNs when enabled; invalid LUN returns `CHECK CONDITION` + sense `0x05/0x25`).
