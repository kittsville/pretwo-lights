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

SCENE_NAMES = {
    1: "Gradient",
    2: "Jump",
    3: "Breathe",
    4: "Blink",
    5: "Shooting Stars",
    6: "Accumulation",
    7: "Falling",
    8: "Chasing Light",
    9: "Drifting",
    10: "Flowing Water",
    11: "Rainbow",
    12: "Flashing",
    13: "Rebounding",
    14: "Shuttling",
    15: "Chaotic Flashing",
    16: "Opening and Closing",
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


# One scene per mode. The eight from the local captures are the app's own bytes.
# Party, Spring Outing, Wind Chime, Rainbow, Colour Marbles, Summer Train, and
# Dream Sea are the same scenes from the published dreamlight list, expanded
# back to the 8-byte colour records this strip stores. Accumulation is not in
# that list: mode 6, the same forward whole-strip option as Spring Outing.
ANIMATIONS = (
    {"id": "valentines-day", "name": "Valentine's Day", "scene": "ASoBZGRgAABkARVkAAAAAGQBBWQAAAAAZAFFZAAAAABkAS9kAAAAAA=="},
    {"id": "fireworks-at-sea", "name": "Fireworks at Sea", "scene": "ARgCZGTgAABkALI5AAAAAGQBCmQAAAAAZAEtZAAAAABkAT9kAAAAAA=="},
    {"id": "sea-of-clouds", "name": "Sea of Clouds", "scene": "ARcDXl5gAABkADgvAAAAAGQAHlwAAAAAZADVRQAAAABkARpkAAAAAA=="},
    {"id": "party", "name": "Party", "scene": "ASIEZGRgAABkANdcAAAAAGQAvFMAAAAAZAA3HgAAAABkACw/AAAAAGQBYT8AAAAA"},
    {"id": "dream-meteor", "name": "Dream Meteor", "scene": "AUcFTU0AAABkAQNFAAAAAGQAwUMAAAAA"},
    {"id": "accumulation", "name": "Accumulation", "scene": "AdIGMjIAAABkAABkAAAAAGQAHmQAAAAAZAAyZAAAAABkAHhkAAAAAA=="},
    {"id": "spring-outing", "name": "Spring Outing", "scene": "AUkHDg4AAABkANo3AAAAAGQBUkEAAAAAZABcNwAAAAA="},
    {"id": "night-service", "name": "Night Service", "scene": "AUoIMjIAAABkAPdQAAAAAGQAKU8AAAAAZAENOAAAAABkAKMnAAAAAA=="},
    {"id": "wind-chime", "name": "Wind Chime", "scene": "AUsJMjIAAABkAQNFAAAAAGQAQToAAAAAZAAlSwAAAABkAF5CAAAAAA=="},
    {"id": "iceland-blue", "name": "Iceland Blue", "scene": "ARUKUlLgAABkAMFhAAAAAGQAtDAAAAAAZAC1UgAAAABkAMRjAAAAAA=="},
    {"id": "rainbow", "name": "Rainbow", "scene": "AckLMjIAAABkAABkAAAAAGQAKGQAAAAAZAA8ZAAAAABkAHhkAAAAAGQAtGQAAAAAZADwZAAAAABkAQ5kAAAAAGQBLGQAAAAA"},
    {"id": "city-lights", "name": "City Lights", "scene": "AUwMMjIAAABkANhNAAAAAGQAwUMAAAAAZAEDRQAAAABkAFw3AAAAAA=="},
    {"id": "colour-marbles", "name": "Colour Marbles", "scene": "AU0NMjIAAABkAChkAAAAAGQAXkIAAAAAZADBZAAAAABkAP9QAAAAAA=="},
    {"id": "summer-train", "name": "Summer Train", "scene": "AU4OMjIAAABkAD5fAAAAAGQAvlwAAAAA"},
    {"id": "cyberpunk", "name": "Cyberpunk", "scene": "AYIPMjIAAABkATxkAAAAAGQBEWQAAAAAZACzZAAAAAAAAAAAA+gB4Q=="},
    {"id": "dream-sea", "name": "Dream Sea", "scene": "AVAQMjIAAABkAOZHAAAAAGQAZDwAAAAAZAEZTQAAAABkALg5AAAAAA=="},
)

for _animation in ANIMATIONS:
    _animation["mode"] = decode_scene(base64.b64decode(_animation["scene"]))["mode"]
    _animation["label"] = SCENE_NAMES[_animation["mode"]]


def animation_by_id(animation_id):
    for animation in ANIMATIONS:
        if animation["id"] == animation_id:
            return animation
    return None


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
