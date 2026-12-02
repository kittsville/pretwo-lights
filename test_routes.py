import json
from unittest.mock import patch

import pytest

from helpers.strip import StripError, parse_status
import server


@pytest.fixture
def client():
    server.app.config["TESTING"] = True
    return server.app.test_client()


def test_homepage(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Pretwo Lights" in response.data
    assert b"/static/scripts.js" in response.data


def test_lights(client):
    with patch.object(server, "set_rgb") as set_rgb:
        response = client.post("/lights", json={"color": "#ff69b4"})
    assert response.status_code == 204
    set_rgb.assert_called_once_with(255, 105, 180)


def test_lights_rejects_bad_color(client):
    response = client.post("/lights", json={"color": "red"})
    assert response.status_code == 400


def test_lights_rejects_missing_color(client):
    response = client.post("/lights", json={})
    assert response.status_code == 400


def test_lights_device_error(client):
    with patch.object(server, "set_rgb", side_effect=StripError("no response from strip")):
        response = client.post("/lights", json={"color": "#ff0000"})
    assert response.status_code == 502
    assert json.loads(response.data)["error"] == "no response from strip"


def test_random(client):
    with patch.object(server, "set_rgb") as set_rgb:
        response = client.post("/random")
    assert response.status_code == 204
    red, green, blue = set_rgb.call_args.args
    assert 0 <= red <= 255
    assert 0 <= green <= 255
    assert 0 <= blue <= 255


def test_on_and_off(client):
    with patch.object(server, "turn_on") as turn_on, patch.object(server, "turn_off") as turn_off:
        assert client.post("/on").status_code == 204
        assert client.post("/off").status_code == 204
    turn_on.assert_called_once_with()
    turn_off.assert_called_once_with()


def test_state(client):
    payload = {"on": True, "mode": "colour", "color": {"h": 300, "s": 1000, "v": 1000}, "lastModified": 10}
    with patch.object(server, "read_state", return_value=payload):
        response = client.get("/state")
    assert response.status_code == 200
    assert json.loads(response.data) == payload


def test_state_device_error(client):
    with patch.object(server, "read_state", side_effect=StripError("no response from strip")):
        response = client.get("/state")
    assert response.status_code == 502


def test_parse_status_colour():
    result = {"dps": {"20": True, "21": "colour", "24": "012c03e803e8"}}
    assert parse_status(result, 5) == {
        "on": True,
        "mode": "colour",
        "color": {"h": 300, "s": 1000, "v": 1000},
        "lastModified": 5,
    }


def test_parse_status_ignores_bad_colour():
    result = {"dps": {"20": False, "21": "white", "24": "nope"}}
    parsed = parse_status(result, 0)
    assert parsed["on"] is False
    assert parsed["mode"] == "white"
    assert parsed["color"] is None
