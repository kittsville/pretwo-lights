# Calex Smart LED Strip 20M

Notes from local control with TinyTuya and from the Tuya IoT cloud, December 2026. Device identity, the local key, and the cloud API secret live in `devices.json` and `tinytuya.json`. They are not copied here.

Commands below assume `source .venv/bin/activate` in this directory, so `python -m tinytuya` finds `devices.json`.

## Device

| | |
|---|---|
| Name | Calex Smart LED Strip 20M |
| Model | 6101001300/6102001300 |
| Product id | `akxvdr0zq3kpqerc` |
| Category | `dd` (strip light) |
| Protocol | 3.5 |
| Local address at the time of testing | 192.168.68.111 |

The cloud product definition and a normal local status read describe one colour for the whole strip. The firmware also speaks the dreamcolor strip protocol (length, pixel count, a raw scene, paint, and music), and those datapoints are missing from the product definition the cloud returns.

## Solid colour

This works. The whole strip changes together.

DPS 24 is hue, saturation, and value packed as 12 hex digits: hue 0–360, saturation 0–1000, value 0–1000. Red is `000003e803e8`, green `007803e803e8`, blue `00f003e803e8`, magenta `012c03e803e8`.

The strip has to be in colour mode or it keeps showing white or a scene. The switch is DPS 20, so `python -m tinytuya on` with the default switch index 1 does nothing useful.

```bash
python -m tinytuya get --name "Calex Smart LED Strip 20M"
python -m tinytuya set --name "Calex Smart LED Strip 20M" --dps 21 --value colour
python -m tinytuya set --name "Calex Smart LED Strip 20M" --dps 24 --value 000003e803e8
```

`BulbDevice.set_colour()` does the same thing. It detects this as a type B bulb (switch on DPS 20, colour on DPS 24, HSV format).

## Datapoints

Published by the cloud for this product, and present in a normal `status()`:

| DPS | Code | What it does |
|---|---|---|
| 20 | `switch_led` | On or off |
| 21 | `work_mode` | `white`, `colour`, `scene`, `music` |
| 22 | `bright_value` | 10–1000. 1000 is full |
| 23 | `temp_value` | 0–1000, white colour temperature |
| 24 | `colour_data` | One HSV colour for the whole strip, as `hhhhssssvvvv` |
| 26 | `countdown` | Seconds, 0–86400. 0 means off |
| 27 | `music_data` | In the cloud schema only. One colour plus `direct` or `gradient`. Not seen in local status while the strip was in colour or scene mode |

Also reported by a normal local status, and absent from the cloud function list. The numbers match Tuya's dreamcolor strip template: length in centimetres, total points, and the cut-length setting.

| DPS | Likely code | Value seen | Notes |
|---|---|---|---|
| 46 | `light_length` | 2000 | 20 m in centimetres. Report only on that template |
| 47 | `light_pixel` | 60 | Point or chip count. Report only |
| 53 | `lightpixel_number_set` | 60 | Length setting, read-write. Starts equal to the point count |

A normal status does not return the raw datapoints. `Device.updatedps()` makes the strip hand them over one per call, and the index you ask for is not the index you get back. Repeating the call cycled through these four:

| DPS | Likely code | What came back |
|---|---|---|
| 56 | Scene program. The public template uses 51, `dreamlight_scene_mode`. This firmware uses 56 | A versioned raw scene, base64. Writes here are stored and read back |
| 52 | `dreamlightmic_music_data` | A music-effect blob in the same shape as Tuya's published examples |
| 61 | `paint_colour_data` | A short header plus one HSV colour. Last value ended in the same magenta as DPS 24 (`012c03e803e8`) |
| 33 | Power memory | `000100000000000003e80000` |

DPS 25 is the scene string `BulbDevice.set_scene()` sends on other Tuya bulbs. Writing a valid scene string there got no acknowledgement, and a later status still had no DPS 25. This strip does not implement that datapoint.

`updatedps()` example of what was stored on DPS 56 before any of the test scenes below were sent. The two reads differed, so this is live scene state, not a fixed label. Both are 40 bytes and contain `03e8` (1000), which is the 0–1000 scale, not the 0–100 saturation byte used by the published 30-byte scenes.

```
AWcBUFAAAAAAAAAAAx0AAAAAAAADHQEMAAAAAAMdAdAAAAAAAx0CZA==
016701505000000000000000031d000000000000031d010c00000000031d01d000000000031d0264

AXEDPDwAAAAAAAAAAx4D6AAAAAADGQBbAAAAAAMZA00AAAAAAxkBwg==
0171033c3c00000000000000031e03e8000000000319005b000000000319034d00000000031901c2
```

DPS 52 at the same time:

```
AQAAA2QyAAAAZAAAZAB4ZADwZAA8ZAC0ZAEsZAAAAAAAAA==
0100000364320000006400006400786400f064003c6400b464012c64000000000000
```

DPS 61 at the same time. The last six bytes are hue 300, saturation 1000, value 1000:

```
AAEAFAABLAPoA+g=
0001001400012c03e803e8
```

Tuya's paint protocol (`paint_colour_data`) is how a dreamcolor panel addresses sections: a version, a mode (`0` white, `1` colour), an effect, a segment count, then an action and HSV. The value above is one colour, not 60 separate colours. Per-section writes have not been tried.

## Animations

Setting DPS 21 to `scene` runs whatever scene the firmware already has. There is no scene number in the status. The scene contents are the raw value on DPS 56. TinyTuya will carry that string with `set_value(56, base64)` or `set_multiple_values`. `BulbDevice` has no builder for it.

The documented dreamcolor scene, and the strings captured from another strip in [LocalTuya issue 1354](https://github.com/rospogrigio/localtuya/issues/1354), use this layout:

| Byte | Field |
|---|---|
| 0 | Version, normally 1 |
| 1 | Scene id |
| 2 | Transition mode |
| 3 | Switch interval, 0–100 |
| 4 | Change time, 0–100 |
| 5 | Option bits. Bit 7 set means a moving segment. Bit 4 is direction |
| 6 | Reserved |
| 7 | Reserved |
| 8 | Brightness, 0–100 |
| then | Repeating hue as 16-bit big-endian (0–360) and saturation as one byte (0–100) |

Three of those payloads were written here, with DPS 21 set to `scene`. The strip stored each one and a follow-up read returned the same base64.

| Payload | Intended | What the strip did |
|---|---|---|
| `AQgLMjKAAABkAABkAB5kADxkAHhkALRkAPBkASxk` | Marquee rainbow. Scene 8, mode `0x0b`, interval 50, duration 50, segmented, brightness 100, hues 0, 30, 60, 120, 180, 240, 300 | A block of dimming moved along the strip. The strip stayed white |
| `AQEBKB4AAABkAABkAHhkAPBk` | Whole-strip jump between red, green, and blue. Mode 1, brightness 100, hues 0, 120, 240 | Static. White LEDs on, RGB LEDs held on red, the first colour |
| `AQgLMjKAAAAAAABkAB5kADxkAHhkALRkAPBkASxk` | The same marquee with the brightness byte set to 0 | Animated again, still all white |

So mode `0x0b` with the segment flag moves, and the hue list in this 3-byte colour record is not applied. The firmware is reading a longer colour unit, and those bytes land on the white channel.

## Scene record

Ten app scenes captured on 2 December 2026 (`captures/*.jsonl`) are one record, and every one of them round-trips through it. DPS 52, 61, and 33 stayed the same across all ten. The scene is DPS 56.

Eight header bytes, then one or more colours of eight bytes. Two colours is 24 bytes, three is 32, four is 40.

| Byte | Field |
|---|---|
| 0 | Version, `1` in every capture |
| 1 | Scene id. An id only. The effect is byte 2 |
| 2 | Animation mode. One of the 16 modes below |
| 3 | Switch interval, 0–100 |
| 4 | Change time, 0–100. Equal to the interval in every capture |
| 5 | Option bits. Bit 7 set means segmented. Bit 4 is direction, and it was clear throughout. The app also sets bits 5 and 6 (`0x60`) on modes 1, 2, 3, and 10, and leaves them clear on modes 5, 8, 12, and 15 |
| 6 | `0` |
| 7 | `0` |

The mode byte is Tuya's lamp-bead strip animation number. The component lists 16 and then stops: six from the first phase, ten from the second. There is no mode 0. Eight of them were in the captured library. The same numbering shows up in the published dreamlight scene list, which also has Party, Spring Outing, Wind Chime, a spectrum rainbow, Colour Marbles, Summer Train, and Dream Sea. Accumulation is the one mode that list does not include.

| Mode | Effect | Seen in | Extra control |
|---|---|---|---|
| 1 | Gradient | Valentine's Day | Segmented |
| 2 | Jump | Fireworks at sea | Segmented |
| 3 | Breath | Sea of clouds, Northland | Segmented |
| 4 | Blink | Party | Segmented |
| 5 | Shooting stars | Dream meteor | Direction, and a style: meteor, meteor shower, or colourful meteor |
| 6 | Accumulation | | Direction, segmented |
| 7 | Falling | Spring outing | Direction, segmented |
| 8 | Chasing light | Night service | Direction |
| 9 | Drifting | Wind chime | Direction |
| 10 | Flowing water | Iceland blue, Glacier express | Direction |
| 11 | Rainbow | Spectrum rainbow | Direction |
| 12 | Flashing | City lights | Segmented |
| 13 | Rebounding | Colour marbles | Style: plain or colourful |
| 14 | Shuttling | Summer train | |
| 15 | Chaotic flashing | Cyberpunk | |
| 16 | Opening and closing | Dream sea | Style: together or staggered |

Modes 1, 2, 3, 4, 10, and 11 are the first phase. In this capture the app set option bits 5 and 6 (`0x60`) on every first-phase scene and left them clear on the second-phase scenes. Modes 4 and 11 were not in the library, so that bit pattern is not yet seen for them. Dream meteor's option byte was `0`, which is the plain meteor, clockwise.

Each colour is eight bytes:

| Byte | Field |
|---|---|
| 0 | Colour brightness, 0–100 |
| 1–2 | Hue, big-endian, 0–360 |
| 3 | Saturation, 0–100 |
| 4–5 | White brightness, big-endian, 0–1000 |
| 6–7 | White colour temperature, big-endian, 0–1000 |

A colour entry leaves the white pair at zero. Cyberpunk's fourth entry is the opposite, a white at full brightness and temperature 481: brightness 0, hue 0, saturation 0, white `03e8`, temperature `01e1`.

| App scene | Id | Mode | What the colours are |
|---|---|---|---|
| Valentine's Day | 42 | 1 gradient | Magentas, hues 261–325, full saturation. Option `0x60` |
| Fireworks at sea | 24 | 2 jump | Cyan 178 plus magentas 266, 301, 319. Segmented, option `0xe0` |
| Sea of clouds | 23 | 3 breath | Orange 30 and 56, blue 213, violet 282 |
| Northland | 27 | 3 breath | Teal 174, blue 196, violet 249 |
| Dream meteor | 71 | 5 shooting stars | Violet 259 and cyan 193 |
| Night service | 74 | 8 chasing light | Violet, orange, violet, green |
| Iceland blue | 21 | 10 flowing water | Cyans 180–196, segmented |
| Glacier express | 22 | 10 flowing water | Blue-greens 146 and 198, whole strip |
| City lights | 76 | 12 flashing | Blue, cyan, violet, yellow-green |
| Cyberpunk | 130 | 15 chaotic flashing | Pink 316, violet 273, cyan 179, and one white |

`helpers/scene.py` encodes this. The homepage buttons are one scene per mode: the local captures, the published scenes named above expanded back to eight-byte colours, and an original accumulation (id 210, mode 6, forward, red, orange, gold, and green). `python -m helpers.scene` sends a scene of its own: id 200, flowing water, segmented, interval 50, red, yellow, green, and blue.

## Cloud

The IoT project key in `tinytuya.json` (region `eu`) can read this device. It cannot download the animation list.

Queried and returned only the seven published functions: `getfunctions`, `getproperties`, `getdps`, and `GET /v1.1/devices/{id}/specifications`. `colour_data` is typed as JSON in the cloud and as a hex string on the wire.

Scene Management is enabled. For this home the strip is listed as scene-capable, the home has no saved scenes, and no scene is bound to the strip. The actions that API will send are switch, mode, brightness, colour temperature, and countdown. `GET /v2.0/iot-03/scenes` returns "This API is not subscribed." That product is tap-to-run and schedules, not the effect library.

Smart Home Basic Service is enabled. `GET /v1.0/functions/dd` returns the generic strip category, which names `scene_data` and `control_data` as well as the usual functions. Both extra entries have an empty `values` schema, so there is no byte layout in them. Paths tried for the lighting library (`devices/{id}/light-libraries`, `light/libraries`, `cloud/light/libraries`, and the `iot-03` variant) return `1108 uri path invalid`.

`getLightLibrariesData` is documented as a Mini Program cloud capability, [Mini Program Lighting Scene Library Capability](https://developer.tuya.com/en/miniapp/develop/miniapp/api/light/light-library). Authorization is on the Mini Program Developer Platform, under Development Settings, then Cloud Capabilities. The call runs inside a packaged miniapp on a phone. It is not an IoT Cloud Services route, and the docs say it also requires the Lighting Scene Library advanced capability on the product. This product belongs to Calex, so that switch is not on this project. No Cloud Services subscription listed for the IoT key exposes the download.
