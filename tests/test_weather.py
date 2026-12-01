from __future__ import annotations

import asyncio
import base64
import json
from contextlib import suppress
from dataclasses import replace
from datetime import datetime, timezone

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from fastapi.testclient import TestClient

from tests.conftest import wait_until
from tests.fake_upstream import FakeRealtimeServer
from voiceagent_core import weather
from voiceagent_core.profile import load_profile
from voiceagent_core.server import create_app
from voiceagent_core.settings import CommonSettings
from voiceagent_core.telephony import TelephonySettings
from voiceagent_core.telephony.security import mint_call_token
from voiceagent_core.tools import ToolRegistry


@pytest.fixture
async def weather_backend(monkeypatch):
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 4, 14, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(weather, "datetime", FrozenDateTime)
    state = {
        "zip_status": 200,
        "point_status": 200,
        "forecast_status": 200,
        "observation_status": 200,
        "forecast_delay": 0,
        "requests": [],
        "headers": [],
        "location": {
            "places": [{"place name": "Boston", "state": "Massachusetts",
                        "latitude": "42.36", "longitude": "-71.06"}]
        },
        "observation": {"properties": {
            "timestamp": "2026-11-04T14:00:00+00:00",
            "textDescription": "Overcast",
            "temperature": {"unitCode": "wmoUnit:degC", "value": 9},
            "windChill": {"unitCode": "wmoUnit:degC", "value": None},
            "heatIndex": {"unitCode": "wmoUnit:degC", "value": None},
            "relativeHumidity": {"unitCode": "wmoUnit:percent", "value": 60},
            "windSpeed": {"unitCode": "wmoUnit:km_h-1", "value": 18},
        }},
        "forecast": {"properties": {"periods": [
            {"name": name, "startTime": start, "endTime": end,
             "isDaytime": daytime, "temperature": temperature, "temperatureUnit": "F",
             "shortForecast": condition, "probabilityOfPrecipitation": {"value": rain}}
            for name, start, end, daytime, temperature, condition, rain in [
                ("Today", "2026-11-04T06:00:00-05:00", "2026-11-04T18:00:00-05:00", True, 54, "Cloudy", 10),
                ("Tonight", "2026-11-04T18:00:00-05:00", "2026-11-05T06:00:00-05:00", False, 41, "Cloudy", None),
                ("Thursday", "2026-11-05T06:00:00-05:00", "2026-11-05T18:00:00-05:00", True, 57, "Rain", 70),
                ("Thursday Night", "2026-11-05T18:00:00-05:00", "2026-11-06T06:00:00-05:00", False, 43, "Rain", 60),
            ]
        ]}},
        "stations": {"features": [{"properties": {"stationIdentifier": "KBOS"}}]},
    }

    async def location(request):
        state["requests"].append((request.path, dict(request.query)))
        state["headers"].append(dict(request.headers))
        return web.json_response(state["location"], status=state["zip_status"])

    async def point(request):
        state["requests"].append((request.path, dict(request.query)))
        state["headers"].append(dict(request.headers))
        return web.json_response(state["point"], status=state["point_status"])

    async def forecast(request):
        state["requests"].append((request.path, dict(request.query)))
        state["headers"].append(dict(request.headers))
        await asyncio.sleep(state["forecast_delay"])
        return web.json_response(state["forecast"], status=state["forecast_status"])

    async def stations(request):
        state["requests"].append((request.path, dict(request.query)))
        state["headers"].append(dict(request.headers))
        return web.json_response(state["stations"])

    async def observation(request):
        state["requests"].append((request.path, dict(request.query)))
        state["headers"].append(dict(request.headers))
        return web.json_response(state["observation"], status=state["observation_status"])

    app = web.Application()
    app.router.add_get("/us/{zip_code}", location)
    app.router.add_get("/points/{coordinates}", point)
    app.router.add_get("/forecast", forecast)
    app.router.add_get("/stations", stations)
    app.router.add_get("/stations/KBOS/observations/latest", observation)
    async with TestServer(app) as server:
        monkeypatch.setattr(weather, "ZIP_ENDPOINT", str(server.make_url("/us")))
        monkeypatch.setattr(weather, "NWS_ENDPOINT", str(server.make_url("")).rstrip("/"))
        state["point"] = {"properties": {
            "timeZone": "America/New_York",
            "forecast": str(server.make_url("/forecast")),
            "observationStations": str(server.make_url("/stations")),
        }}
        yield state


async def _lookup(profile_path, zip_code="02108", **config):
    profile = load_profile(profile_path)
    tool = replace(profile.tools[0], handler_config={**profile.tools[0].handler_config, **config})
    registry = ToolRegistry.from_profile(replace(profile, tools=[tool]))
    return await registry.call(tool.name, json.dumps({"zip_code": zip_code}))


async def test_weather_zip_lookup_preserves_zero_and_returns_local_forecast(profile_path, weather_backend):
    result = await _lookup(profile_path, " 02108 ")
    assert result["zip_code"] == "02108"
    assert result["place"] == "Boston"
    assert result["timezone"] == "America/New_York"
    assert result["current"]["temperature"] == 48.2
    assert result["current"]["condition"] == "Overcast"
    assert result["forecast"][2]["condition"] == "Rain"
    assert result["forecast"][2]["precipitation_probability_percent"] == 70
    assert result["sources"]["weather"] == "https://www.weather.gov/"
    assert result["current"]["wind_speed"] == 11.2
    assert result["current"]["feels_like"] is None
    assert weather_backend["requests"][0] == ("/us/02108", {})
    assert weather_backend["requests"][1] == ("/points/42.3600,-71.0600", {})
    assert len(weather_backend["requests"]) == 5
    assert all(params == {} for _, params in weather_backend["requests"])
    assert all("Authorization" not in headers for headers in weather_backend["headers"])
    assert all(headers["User-Agent"] == weather.DEFAULT_USER_AGENT for headers in weather_backend["headers"])


@pytest.mark.parametrize("zip_code", [None, 2108, "", "0210", "021080", "02108-1234", "../etc", "０２１０８"])
async def test_invalid_zip_never_calls_providers(profile_path, weather_backend, zip_code):
    result = await _lookup(profile_path, zip_code)
    assert "five-digit" in result["error"]
    assert weather_backend["requests"] == []


async def test_unknown_zip_does_not_fetch_forecast(profile_path, weather_backend):
    weather_backend["zip_status"] = 404
    result = await _lookup(profile_path, "00000")
    assert "not found" in result["error"]
    assert len(weather_backend["requests"]) == 1


@pytest.mark.parametrize("provider,status", [("zip", 429), ("point", 404), ("forecast", 429), ("forecast", 503), ("observation", 503)])
async def test_provider_failure_has_no_success_shaped_weather(profile_path, weather_backend, provider, status):
    weather_backend[f"{provider}_status"] = status
    result = await _lookup(profile_path)
    assert f"HTTP {status}" in result["error"]
    assert "current" not in result


@pytest.mark.parametrize("damage", ["empty_forecast", "empty_places", "empty_stations", "bad_coordinates", "missing_time", "bad_unit"])
async def test_incomplete_provider_payload_is_not_reported_as_weather(profile_path, weather_backend, damage):
    if damage == "empty_forecast":
        weather_backend["forecast"]["properties"]["periods"] = []
    elif damage == "empty_places":
        weather_backend["location"]["places"] = []
    elif damage == "bad_coordinates":
        weather_backend["location"]["places"][0]["latitude"] = "nan"
    elif damage == "empty_stations":
        weather_backend["stations"]["features"] = []
    elif damage == "bad_unit":
        weather_backend["observation"]["properties"]["temperature"]["unitCode"] = "unknown"
    else:
        weather_backend["observation"]["properties"]["timestamp"] = "not-a-date"
    result = await _lookup(profile_path)
    assert "error" in result and "current" not in result


@pytest.mark.parametrize("exception", [TimeoutError, aiohttp.ClientConnectionError])
async def test_network_failure_is_explicit(profile_path, weather_backend, monkeypatch, exception):
    async def fail(*args, **kwargs):
        raise exception("connection failed")

    monkeypatch.setattr(weather, "_get_json", fail)
    result = await _lookup(profile_path)
    assert "unavailable" in result["error"]
    assert "current" not in result


async def test_configured_units_and_identification_header(profile_path, weather_backend):
    result = await _lookup(profile_path, temperature_unit="celsius", wind_speed_unit="kmh", user_agent="example-weather-demo")
    assert result["units"] == {"temperature": "celsius", "wind_speed": "kmh"}
    assert result["current"]["temperature"] == 9
    assert result["current"]["wind_speed"] == 18
    assert result["forecast"][0]["temperature"] == 12.2
    assert all(headers["User-Agent"] == "example-weather-demo" for headers in weather_backend["headers"])


async def test_missing_readings_remain_unknown_not_zero(profile_path, weather_backend):
    current = weather_backend["observation"]["properties"]
    current["temperature"]["value"] = None
    current["windSpeed"]["value"] = None
    current["relativeHumidity"]["value"] = None
    current["textDescription"] = ""
    result = await _lookup(profile_path)
    assert result["current"]["temperature"] is None
    assert result["current"]["wind_speed"] is None
    assert result["current"]["humidity_percent"] is None
    assert result["current"]["condition"] is None
    assert "not reported" in result["notices"][0]
    assert result["forecast"][1]["precipitation_probability_percent"] is None


async def test_stale_station_reading_is_labelled(profile_path, weather_backend):
    weather_backend["observation"]["properties"]["timestamp"] = "2026-11-03T14:00:00+00:00"
    result = await _lookup(profile_path)
    assert result["current"]["is_stale"] is True
    assert "over three hours old" in result["notices"][0]


async def test_overnight_forecast_retains_its_name_and_time_interval(profile_path, weather_backend):
    result = await _lookup(profile_path)
    tonight = result["forecast"][1]
    assert tonight["name"] == "Tonight"
    assert tonight["start_time"].startswith("2026-11-04")
    assert tonight["end_time"].startswith("2026-11-05")
    assert tonight["temperature_kind"] == "overnight low"
    assert tonight["temperature"] == 41


async def test_evening_lookup_does_not_invent_a_past_daytime_high(profile_path, weather_backend, monkeypatch):
    class EveningDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 5, 2, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(weather, "datetime", EveningDateTime)
    result = await _lookup(profile_path)
    assert [period["name"] for period in result["forecast"]] == ["Tonight", "Thursday", "Thursday Night"]
    assert result["forecast"][0]["temperature_kind"] == "overnight low"


async def test_provider_links_cannot_redirect_tool_to_another_host(profile_path, weather_backend):
    weather_backend["point"]["properties"]["forecast"] = "https://example.test/forecast"
    result = await _lookup(profile_path)
    assert "invalid resource link" in result["error"]
    assert len(weather_backend["requests"]) == 2


async def test_lookup_deadline_bounds_the_forecast_request(profile_path, weather_backend):
    weather_backend["forecast_delay"] = 0.1
    result = await _lookup(profile_path, timeout_seconds=0.05)
    assert "unavailable" in result["error"]
    assert len(weather_backend["requests"]) >= 3


@pytest.mark.parametrize("config", [{"timeout_seconds": 0}, {"temperature_unit": "kelvin"}, {"wind_speed_unit": "fast"}, {"user_agent": "bad\r\nheader"}])
async def test_invalid_configuration_fails_before_network(profile_path, weather_backend, config):
    assert "error" in await _lookup(profile_path, **config)
    assert not weather_backend["requests"]


@pytest.mark.parametrize("api", ["realtime", "voice_live", "foundry"])
async def test_weather_function_round_trip_on_all_three_bridges(profile_path, weather_backend, api):
    from tests.test_foundry_voice_agent_example import VoiceAgentSettings, _bridge as foundry_bridge
    from tests.test_realtime_example import RealtimeApiSettings, _bridge as realtime_bridge
    from tests.test_voice_live_example import VoiceLiveSettings, _bridge as voice_live_bridge

    server = FakeRealtimeServer(
        dialect="beta" if api == "voice_live" else "ga",
        script_function_call=True,
        function_name="get_weather",
        function_arguments={"zip_code": "02108"},
    )
    await server.start()
    if api == "realtime":
        bridge, emitted = realtime_bridge(profile_path, RealtimeApiSettings(endpoint=server.url))
    elif api == "voice_live":
        bridge, emitted = voice_live_bridge(profile_path, VoiceLiveSettings(endpoint=server.url))
    else:
        bridge, emitted = foundry_bridge(profile_path, VoiceAgentSettings(endpoint=server.url, project_name="voice-agents"))
    task = None
    try:
        await bridge.connect()
        task = asyncio.create_task(bridge.run())
        await bridge.send_text("What's the weather in zero two one zero eight?")
        await wait_until(lambda: any(message["type"] == "metrics" for message in emitted))
        outputs = [
            json.loads(event["item"]["output"])
            for event in server.received_events
            if event.get("type") == "conversation.item.create"
            and event.get("item", {}).get("type") == "function_call_output"
        ]
        assert outputs[0]["zip_code"] == "02108"
        assert outputs[0]["current"]["temperature"] == 48.2
        assert not any(message["type"] == "error" for message in emitted)
        assert server.rejected_response_creates == 0
    finally:
        await bridge.close()
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        await server.stop()


async def test_phone_audio_session_executes_the_default_weather_tool(repo_root, profile_path, weather_backend):
    from tests.test_realtime_example import FakeTokenProvider, RealtimeApiBridge, RealtimeApiSettings

    secret = "weather-phone-test-secret-0123456789"
    server = FakeRealtimeServer(
        dialect="ga", script_function_call=True,
        function_name="get_weather", function_arguments={"zip_code": "02108"},
    )
    await server.start()
    settings = RealtimeApiSettings(endpoint=server.url)

    def factory(profile, tools, emit, metrics, session_id):
        return RealtimeApiBridge(
            profile, tools, emit, metrics, session_id,
            settings=settings, token_provider=FakeTokenProvider(),
        )

    app = create_app(
        factory,
        CommonSettings(agent_profile_path=profile_path, static_dir=repo_root / "shared" / "static"),
        TelephonySettings(
            providers=frozenset({"twilio"}), webhook_secret=secret,
            public_base_url="https://agent.example.test", twilio_auth_token="unused",
        ),
    )

    def call():
        with TestClient(app) as client:
            with client.websocket_connect("/telephony/twilio/media") as ws:
                token = mint_call_token(secret, "twilio", "CA-weather")
                ws.send_text(json.dumps({"event": "connected"}))
                ws.send_text(json.dumps({
                    "event": "start", "streamSid": "MZweather",
                    "start": {"customParameters": {"token": token}},
                }))
                ws.send_text(json.dumps({
                    "event": "media",
                    "media": {"track": "inbound", "payload": base64.b64encode(b"\xff" * 160).decode()},
                }))
                while json.loads(ws.receive_text())["event"] != "media":
                    pass
                ws.send_text(json.dumps({"event": "stop"}))

    try:
        await asyncio.wait_for(asyncio.to_thread(call), timeout=10)
        outputs = [
            json.loads(event["item"]["output"])
            for event in server.received_events
            if event.get("type") == "conversation.item.create"
            and event.get("item", {}).get("type") == "function_call_output"
        ]
        assert outputs[0]["place"] == "Boston"
        assert outputs[0]["zip_code"] == "02108"
        assert outputs[0]["current"]["temperature"] == 48.2
        assert len(weather_backend["requests"]) == 5
    finally:
        await server.stop()
