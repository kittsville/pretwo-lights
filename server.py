import os
import random
import time

from flask import Flask, abort, jsonify, render_template, request

from helpers.scene import ANIMATIONS, animation_by_id
from helpers.strip import StripError, read_state, set_rgb, set_scene, turn_off, turn_on

cache_bust = int(time.time())
app = Flask(__name__)


@app.route("/")
def homepage():
    return render_template("homepage.html", cacheBust=cache_bust, animations=ANIMATIONS)


@app.route("/lights", methods=["POST"])
def lights():
    body = request.get_json(force=True, silent=True) or {}
    red, green, blue = _parse_hex(body.get("color"))
    set_rgb(red, green, blue)
    return "", 204


@app.route("/random", methods=["POST"])
def random_color():
    red, green, blue = _hsv_to_rgb(random.random(), 1, 1)
    set_rgb(red, green, blue)
    return "", 204


@app.route("/scene/<animation_id>", methods=["POST"])
def scene(animation_id):
    animation = animation_by_id(animation_id)
    if animation is None:
        abort(404)
    set_scene(animation["scene"])
    return "", 204


@app.route("/on", methods=["POST"])
def on():
    turn_on()
    return "", 204


@app.route("/off", methods=["POST"])
def off():
    turn_off()
    return "", 204


@app.route("/state")
def state():
    return jsonify(read_state())


@app.errorhandler(StripError)
def strip_failed(err):
    return jsonify({"error": str(err)}), 502


def _parse_hex(color):
    if not isinstance(color, str):
        abort(400, description="color must be a #rrggbb hex string")
    hexcolor = color.strip().lstrip("#")
    if len(hexcolor) != 6:
        abort(400, description="color must be a #rrggbb hex string")
    try:
        red = int(hexcolor[0:2], 16)
        green = int(hexcolor[2:4], 16)
        blue = int(hexcolor[4:6], 16)
    except ValueError:
        abort(400, description="color must be a #rrggbb hex string")
    return red, green, blue


def _hsv_to_rgb(hue, sat, val):
    import colorsys
    red, green, blue = colorsys.hsv_to_rgb(hue, sat, val)
    return round(red * 255), round(green * 255), round(blue * 255)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8091))
    app.run(host="0.0.0.0", port=port)
