# Protocol

Unofficial description, not provided or endorsed by the manufacturer.

Worked out from about 2.5 hours of traffic of one unit. TCP, unencrypted, no
authentication. The panel is the client and speaks first.

| Offset | Size | Content |
|---|---|---|
| 0 | 2 | `AA 55` from the panel, `55 AA` to the panel |
| 2 | 8 | `01`, MAC address of the panel, `01` (zeros as MAC: any panel) |
| 10 | 2 | length of command + payload, little endian |
| 12 | 1 | command |
| 13 | n | payload |
| end | 3 | CRC-16/MODBUS over offset 2 up to the CRC, little endian, then `3A` |

| Command | Direction | Meaning |
|---|---|---|
| 1 | from panel | live data, every 10 s |
| 2 | from panel | settings, every minute and after a change |
| 3, 4 | to panel | acknowledgement of 1, 2 |
| 5 | to panel | write: `uint16` index, `float32` value |
| 6, 7 | to panel | request live data, settings |

Payload of 1 and 2: two zero bytes, then `float32` values, little endian. The
reply to a request is shorter than the periodic message, with the same indexes.

## Live data

2 state (0 idle, 1 hot water, 2 heating, 3 probably cooling), 5 outlet, 6 inlet,
7 plate exchanger, 8 hot water, 9 heating water, 12 room, 21 compressor Hz,
22 expansion valve, 23/24 high/low pressure, 25 outdoor, 26 discharge,
27 suction, 28 evaporator, 29 fan, 31 current, 32 voltage, 34 pump,
35/36 circuit 1/2 active, 37 target water, 46 power in kW (equals 31 × 32),
51/52 target of circuit 1/2, 55/56 valve to hot water/heating,
57/59 consumption of heating/hot water in 0.1 kWh (matches integrated power).

## Settings

| Index | Meaning | Evidence |
|---|---|---|
| 3 | mode: 1 heating, 3 hot water, 4 both | write confirmed; 2 not seen confirmed |
| 23 | circuit 1 weather compensation | write confirmed |
| 24–28 | outdoor temperatures of the curve | values only |
| 29–33 | circuit 1 water temperatures of the curve | write of 32 confirmed |
| 37 | circuit 1 fixed temperature | write confirmed |
| 54 | hot water setpoint | write confirmed |
| 66 | circuit 2 enabled | write confirmed |
| 68 | circuit 2 weather compensation | layout only; 0 while live 52 equals 74 |
| 69–73 | circuit 2 water temperatures of the curve | layout only |
| 74 | circuit 2 fixed temperature | equals live 52; write seen, change not |

Unknown: 0 (possibly on/off), 44, 62, 63, 77, 79.
