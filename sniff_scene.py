"""Record what the Calex strip reports while a scene is selected.

Polls once a second with updatedps([56]). The strip answers with one raw
datapoint per call, cycling through 56 (the scene), 52, 61, and 33. Every
answer is appended to a JSONL file immediately.

The scene already playing when the script starts does not end the capture.
After DPS 56 changes, five reads of that same value in a row end it. Pass
--now when the scene is already the one you want.

    python sniff_scene.py ocean
    python sniff_scene.py ocean --now
"""

import argparse
import base64
import json
import time
from datetime import datetime
from pathlib import Path

import tinytuya

ROOT = Path(__file__).resolve().parent
DEVICE_FILE = ROOT / "devices.json"
CAPTURE_DIR = ROOT / "captures"
SCENE_DPS = "56"
INTERVAL = 1
STABLE_READS = 5


def main():
    parser = argparse.ArgumentParser(description="Record a Calex strip scene until DPS 56 stops changing.")
    parser.add_argument("name", help="label for this capture, used in the filename")
    parser.add_argument("--now", action="store_true", help="scene is already selected; stop on the current value")
    args = parser.parse_args()

    device = connect()
    path = output_path(args.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    print(f"Recording to {path}")
    print("Polling once a second. Stop the lights server first so this is the only session.")
    if args.now:
        print(f"Stopping after DPS {SCENE_DPS} reads the same value {STABLE_READS} times in a row.")
    else:
        print(f"Change the scene in the Tuya app. Stopping after the new DPS {SCENE_DPS} value holds for {STABLE_READS} reads.")
    print("Ctrl+C saves what has been recorded. A scene value that keeps changing keeps the capture open.")

    watcher = SceneWatch(arm_immediately=args.now)
    with path.open("a", buffering=1) as handle:
        write(handle, {
            "kind": "start",
            "name": args.name,
            "interval_s": INTERVAL,
            "stable_reads": STABLE_READS,
            "now": args.now,
            "t": stamp(),
        })
        record(handle, "status", device.status(), started, watcher)
        try:
            while True:
                tick = time.monotonic()
                result = device.updatedps([int(SCENE_DPS)])
                done = record(handle, "sniff", result, started, watcher)
                if done:
                    record(handle, "status", device.status(), started, watcher)
                    write(handle, {
                        "kind": "end",
                        "reason": f"DPS {SCENE_DPS} unchanged for {STABLE_READS} reads",
                        "scene": watcher.scene,
                        "scene_hex": hex_of(watcher.scene),
                        "reads": watcher.reads,
                        "t": stamp(),
                    })
                    print(f"Scene held still. {watcher.reads} reads in {path}")
                    return
                wait = INTERVAL - (time.monotonic() - tick)
                if wait > 0:
                    time.sleep(wait)
        except KeyboardInterrupt:
            write(handle, {
                "kind": "end",
                "reason": "stopped",
                "scene": watcher.scene,
                "scene_hex": hex_of(watcher.scene),
                "reads": watcher.reads,
                "t": stamp(),
            })
            print(f"Stopped. {watcher.reads} reads in {path}")


class SceneWatch:
    def __init__(self, arm_immediately):
        self.armed = arm_immediately
        self.scene = None
        self.stable = 0
        self.reads = 0

    def observe(self, dps):
        """Count consecutive identical DPS 56 values. Other datapoints are ignored."""
        self.reads += 1
        value = dps.get(SCENE_DPS)
        if value is None:
            return False
        if self.scene is None:
            self.scene = value
            self.stable = 1 if self.armed else 0
            return self.stable >= STABLE_READS
        if value != self.scene:
            self.scene = value
            self.armed = True
            self.stable = 1
            return False
        if not self.armed:
            return False
        self.stable += 1
        return self.stable >= STABLE_READS


def connect():
    with DEVICE_FILE.open() as handle:
        record = json.load(handle)[0]
    # One attempt per poll. The default retry schedule sleeps for seconds and
    # would smear the one-second timeline.
    return tinytuya.Device(
        record["id"],
        record["ip"],
        record["key"],
        version=float(record["version"]),
        persist=True,
        connection_timeout=3,
        connection_retry_limit=1,
        send_retry_limit=0,
    )


def record(handle, kind, result, started, watcher):
    dps = dps_of(result)
    done = False
    if kind == "sniff":
        done = watcher.observe(dps)
    hexes = {}
    for key, value in dps.items():
        decoded = hex_of(value)
        if decoded:
            hexes[key] = decoded
    entry = {
        "kind": kind,
        "n": watcher.reads,
        "elapsed": round(time.monotonic() - started, 3),
        "t": stamp(),
        "dps": dps,
        "hex": hexes,
    }
    if isinstance(result, dict) and "Err" in result:
        entry["error"] = result.get("Error")
        entry["err"] = result.get("Err")
    write(handle, entry)
    print(line_for(entry, watcher))
    return done


def line_for(entry, watcher):
    elapsed = f"{entry['elapsed']:6.1f}s"
    if "error" in entry:
        return f"{elapsed}  {entry['error']}"
    keys = ", ".join(entry["dps"]) or "no dps"
    scene = entry["hex"].get(SCENE_DPS)
    if scene:
        preview = scene[:24]
        if not watcher.armed:
            state = "waiting for a change"
        else:
            state = f"held {watcher.stable}/{STABLE_READS}"
        return f"{elapsed}  dps {keys}  {len(scene) // 2} bytes  {preview}  {state}"
    return f"{elapsed}  dps {keys}"


def dps_of(result):
    if not isinstance(result, dict):
        return {}
    dps = result.get("dps")
    if not isinstance(dps, dict):
        return {}
    return {str(key): value for key, value in dps.items()}


def hex_of(value):
    """Bytes of a base64 datapoint, or the digits themselves when the value is already hex."""
    if not isinstance(value, str) or len(value) < 8:
        return None
    stripped = value.rstrip("=")
    if stripped and all(char in "0123456789abcdefABCDEF" for char in stripped) and len(stripped) % 2 == 0:
        return stripped.lower()
    padded = value + "=" * ((-len(value)) % 4)
    try:
        raw = base64.b64decode(padded, validate=True)
    except Exception:
        return None
    if base64.b64encode(raw).decode().rstrip("=") != stripped:
        return None
    return raw.hex()


def output_path(name):
    when = datetime.now().strftime("%Y%m%d-%H%M%S")
    return CAPTURE_DIR / f"{slug(name)}-{when}.jsonl"


def slug(name):
    cleaned = []
    for char in name.strip().lower():
        if char.isalnum():
            cleaned.append(char)
        elif char in "-_ ":
            cleaned.append("-")
    text = "".join(cleaned).strip("-")
    return text or "scene"


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def write(handle, entry):
    handle.write(json.dumps(entry, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
