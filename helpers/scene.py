"""Encode and decode the scene record this Calex strip stores on DPS 56.

The header is the public dreamlight scene header. Each colour after it is
eight bytes, which is the record the app scenes actually use.
"""

import base64
import json
from pathlib import Path

MODES = {
    1: "gradient",
    2: "jump",
    3: "breath",
    4: "blink",
    5: "shooting stars",
    6: "accumulation",
    7: "falling",
    8: "chasing light",
    9: "drifting",
    10: "flowing water",
    11: "rainbow",
    12: "flashing",
    13: "rebounding",
    14: "shuttling",
    15: "chaotic flashing",
    16: "opening and closing",
}

# Bit 7 is the segmented flag and bit 4 is direction in Tuya's setting byte.
# The app also sets bits 5 and 6 on the phase-1 modes in the captures.
SEGMENTED = 0x80
PHASE1 = 0x60


def encode_scene(scene_id, mode, interval, change, option, colors):
    payload = bytearray([1, scene_id, mode, interval, change, option, 0, 0])
    for color in colors:
        brightness, hue, saturation, white, temp = color
        payload += bytes([
            brightness,
            (hue >> 8) & 0xff,
            hue & 0xff,
            saturation,
            (white >> 8) & 0xff,
            white & 0xff,
            (temp >> 8) & 0xff,
            temp & 0xff,
        ])
    return bytes(payload)


def decode_scene(payload):
    if len(payload) < 8 or (len(payload) - 8) % 8 != 0:
        raise ValueError("scene length is not a header plus 8-byte colours")
    colors = []
    for offset in range(8, len(payload), 8):
        unit = payload[offset:offset + 8]
        colors.append({
            "brightness": unit[0],
            "hue": (unit[1] << 8) | unit[2],
            "saturation": unit[3],
            "white": (unit[4] << 8) | unit[5],
            "temp": (unit[6] << 8) | unit[7],
        })
    option = payload[5]
    return {
        "version": payload[0],
        "id": payload[1],
        "mode": payload[2],
        "mode_name": MODES.get(payload[2], "unknown"),
        "interval": payload[3],
        "change": payload[4],
        "option": option,
        "segmented": bool(option & SEGMENTED),
        "direction": (option >> 4) & 1,
        "colors": colors,
    }


def to_base64(payload):
    return base64.b64encode(payload).decode()


def parade():
    """Flowing red, yellow, green, and blue. Scene id 200, unused by the app set."""
    colors = [
        (100, 0, 100, 0, 0),
        (100, 48, 100, 0, 0),
        (100, 120, 100, 0, 0),
        (100, 240, 100, 0, 0),
    ]
    return encode_scene(200, 10, 50, 50, SEGMENTED | PHASE1, colors)


def send(payload):
    import tinytuya
    root = Path(__file__).resolve().parent.parent
    with (root / "devices.json").open() as handle:
        record = json.load(handle)[0]
    device = tinytuya.Device(
        record["id"],
        record["ip"],
        record["key"],
        version=float(record["version"]),
        persist=True,
    )
    scene = to_base64(payload)
    written = device.set_multiple_values({56: scene, 21: "scene", 20: True})
    readback = None
    for _ in range(8):
        result = device.updatedps([56])
        dps = {}
        if isinstance(result, dict):
            dps = result.get("dps") or {}
        value = dps.get("56", dps.get(56))
        if value:
            readback = value
            break
    return written, readback


if __name__ == "__main__":
    payload = parade()
    print(json.dumps(decode_scene(payload), indent=2))
    print(payload.hex())
    written, readback = send(payload)
    print("write", written if not isinstance(written, dict) else {k: written[k] for k in written if k != "Payload"})
    print("readback matches" if readback == to_base64(payload) else "readback " + str(readback))
