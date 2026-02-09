# CactusCon 14 Badge Manager

A GUI tool for modding CactusCon 14 badges over serial. No reflashing required — everything runs through runtime monkey-patching over the MicroPython REPL.

## Features

**LED Control**
- 8 color presets with one-click application
- RGB sliders and system color picker for custom colors
- Individual LED control (6 addressable WS2812B LEDs)
- Rainbow and chase animations
- Persistent auto-rainbow toggle

**Creature Management**
- Read and write stats for all 15 creatures across 5 evolution lines
- Max individual creatures or all at once
- NVS persistence (survives reboot)

**Achievements**
- View and toggle all 14 achievements
- Bypass SHA-256 unlock code verification with one click
- Save directly to NVS

**Player Stats**
- Read and edit handle, XP, level, wins, losses, and streaks
- Max everything button
- NVS persistence

**Tools**
- **Nuke & Max** — one button to max all creatures, unlock all achievements, and set player stats to maximum, written to NVS
- **Export Badge Data** — dump all stats, achievements, and creature levels to the console
- **Auto Battle Mode** toggle with NVS persistence
- **Auto Rainbow** toggle with NVS persistence
- **Soft Reboot** and **Re-launch App** controls
- Badge info readout (device ID, BT name, firmware version, config flags)

**Console**
- Raw REPL access with command history
- All GUI actions are logged here for transparency

## Requirements

- Python 3.8+
- [pyserial](https://pypi.org/project/pyserial/)
- tkinter (included with most Python installations)

```
pip install pyserial
```

## Usage

```
python3 badge_manager.py
```

1. Connect the badge via USB (CH340 USB-serial adapter)
2. Select the serial port from the dropdown and click **Connect**
3. The tool sends `Ctrl+C` to interrupt the running app and drops into the MicroPython REPL
4. Use any tab to read/modify badge state
5. Click **Save to NVS** buttons to persist changes across reboots

## How It Works

The badge runs MicroPython on an ESP32-S3. This tool connects to the REPL over serial at 115200 baud and sends Python commands to:

- **Monkey-patch runtime objects** — modify creature stats, config flags, and unlock verification functions directly in memory
- **Write to NVS** — persist changes to both `cactuscon` and `write` namespaces using the badge's `prefs` API so modifications survive reboots
- **Control hardware** — drive the 6 WS2812B NeoPixel LEDs through the `NeoPixel` driver

No firmware is modified on flash. Everything is done through runtime manipulation.

## Badge Hardware

| Component | Detail |
|-----------|--------|
| MCU | ESP32-S3 |
| Framework | MicroPython + LVGL 9.4.0 |
| LEDs | 6x WS2812B NeoPixels |
| Serial | CH340 USB-serial at 115200 baud |
| Storage | NVS (dual namespace) |
| Wireless | BLE (battles, chat) |

## Creatures

| Element | Stage 1 | Stage 2 | Stage 3 |
|---------|---------|---------|---------|
| Cacti | Hacktarchu | Hackachu | Hackachimon |
| Electricity | Voltiny | Voltqueen | Voltreign |
| Poison | Cinderlet | Cinderserp | Cindervipe |
| Radiowaves | Blipbat | Glyphbat | Runewing |
| Shadow | Cipherkit | Enigmox | Cryptilox |

## Troubleshooting

**No serial ports found**
Make sure the badge is plugged in via USB and the CH340 driver is installed. On macOS, ports show up as `/dev/cu.usbserial-*`. On Linux, `/dev/ttyUSB*`.

**Connection fails or times out**
The tool sends Ctrl+C to break out of the running app. If the badge is in a tight loop, it may take a second attempt. Try disconnecting and reconnecting.

**Changes don't persist after reboot**
Use the "Save to NVS" buttons. In-memory changes (like creature stats set via "Set Stats on Badge") only last until the badge reboots.

**REPL becomes unresponsive after Re-launch App**
This is expected. Re-launching `main.py` hands control back to the badge app, which takes over the serial port. Use Soft Reboot or physically unplug/replug to get back to the REPL.

