import json
import threading
import time
from pathlib import Path

import tinytuya

ROOT = Path(__file__).resolve().parent.parent
DEVICE_FILE = ROOT / "devices.json"

_lock = threading.Lock()
_device = None
_last_modified = 0


class StripError(Exception):
    pass


def get_device():
    global _device
    if _device is None:
        with DEVICE_FILE.open() as handle:
            record = json.load(handle)[0]
        _device = tinytuya.BulbDevice(
            record["id"],
            record["ip"],
            record["key"],
            version=float(record["version"]),
            persist=True,
        )
    return _device


def set_rgb(red, green, blue):
    with _lock:
        _check(get_device().set_colour(red, green, blue))
        _touch()


def turn_on():
    with _lock:
        _check(get_device().set_white(1000, 0))
        _touch()


def turn_off():
    with _lock:
        _check(get_device().turn_off())
        _touch()


def read_state():
    with _lock:
        result = _check(get_device().status())
        return parse_status(result, _last_modified)


def parse_status(result, last_modified):
    dps = result.get("dps") or {}
    colour = _colour_from_hex(_dps_get(dps, 24))
    return {
        "on": bool(_dps_get(dps, 20)),
        "mode": _dps_get(dps, 21),
        "color": colour,
        "lastModified": last_modified,
    }


def _colour_from_hex(hexvalue):
    if not isinstance(hexvalue, str) or len(hexvalue) != 12:
        return None
    try:
        return {
            "h": int(hexvalue[0:4], 16),
            "s": int(hexvalue[4:8], 16),
            "v": int(hexvalue[8:12], 16),
        }
    except ValueError:
        return None


def _dps_get(dps, index):
    if index in dps:
        return dps[index]
    return dps.get(str(index))


def _check(result):
    if not isinstance(result, dict) or "Err" in result:
        message = "no response from strip"
        if isinstance(result, dict) and result.get("Error"):
            message = result["Error"]
        raise StripError(message)
    return result


def _touch():
    global _last_modified
    _last_modified = int(time.time())
