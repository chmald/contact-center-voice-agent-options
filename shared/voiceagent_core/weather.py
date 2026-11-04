"""Live ZIP-code weather tool shared by browser and phone sessions."""

from __future__ import annotations

import asyncio
import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp

from .profile import AgentProfile, ToolSpec

ZIP_ENDPOINT = "https://api.zippopotam.us/us"
NWS_ENDPOINT = "https://api.weather.gov"
DEFAULT_USER_AGENT = (
    "zip-weather-demo (https://github.com/chmald/contact-center-voice-agent-options)"
)


class WeatherUnavailable(ValueError):
    """A provider returned unusable data or an unsuccessful status."""


async def _get_json(
    session: aiohttp.ClientSession, url: str, params: dict[str, Any] | None = None
) -> Any:
    async with session.get(url, params=params, allow_redirects=False) as response:
        if response.status != 200:
            raise WeatherUnavailable(f"Weather lookup returned HTTP {response.status}.")
        return await response.json()


def _number(value: Any) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise WeatherUnavailable("Weather provider returned missing or invalid readings.")
    return value


def _nws_url(value: Any) -> str:
    if not isinstance(value, str) or not value.startswith(f"{NWS_ENDPOINT}/"):
        raise WeatherUnavailable("NWS returned an invalid resource link.")
    return value


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise WeatherUnavailable("NWS returned no reading or forecast time.")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise WeatherUnavailable("NWS returned a timestamp without a timezone.")
    return result


def _temperature(value: Any, source_unit: str, target_unit: str) -> float | None:
    if value is None:
        return None
    value = _number(value)
    if source_unit in ("wmoUnit:degF", "F"):
        celsius = (value - 32) / 1.8
    elif source_unit in ("wmoUnit:degC", "C"):
        celsius = value
    else:
        raise WeatherUnavailable("NWS returned an unsupported temperature unit.")
    return round(celsius * 1.8 + 32 if target_unit == "fahrenheit" else celsius, 1)


def _observation_temperature(observation: dict[str, Any], key: str, unit: str) -> float | None:
    reading = observation.get(key) or {}
    return _temperature(reading.get("value"), reading.get("unitCode"), unit)


def _wind(reading: dict[str, Any], unit: str) -> float | None:
    value = reading.get("value")
    if value is None:
        return None
    factors = {
        "wmoUnit:km_h-1": 1 / 3.6, "wmoUnit:m_s-1": 1,
        "wmoUnit:mi_h-1": 0.44704, "wmoUnit:kn": 0.514444,
    }
    if reading.get("unitCode") not in factors:
        raise WeatherUnavailable("NWS returned an unsupported wind unit.")
    metres_per_second = _number(value) * factors[reading["unitCode"]]
    return round(metres_per_second * {"mph": 1 / 0.44704, "kmh": 3.6, "ms": 1, "kn": 1 / 0.514444}[unit], 1)


def _forecast(periods: list[dict[str, Any]], zone: ZoneInfo, unit: str, now: datetime) -> list[dict[str, Any]]:
    tomorrow = now.astimezone(zone).date() + timedelta(days=1)
    results = []
    for period in periods:
        start, end = _timestamp(period["startTime"]), _timestamp(period["endTime"])
        if end <= now or start.astimezone(zone).date() > tomorrow:
            continue
        if not isinstance(period["isDaytime"], bool):
            raise WeatherUnavailable("NWS returned an invalid forecast period.")
        precipitation = (period.get("probabilityOfPrecipitation") or {}).get("value")
        results.append({
            "name": period["name"],
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "temperature_kind": "daytime high" if period["isDaytime"] else "overnight low",
            "temperature": _temperature(period["temperature"], period["temperatureUnit"], unit),
            "condition": period["shortForecast"] or None,
            "precipitation_probability_percent": None if precipitation is None else _number(precipitation),
        })
    if not results:
        raise WeatherUnavailable("NWS returned no upcoming forecast periods.")
    return results


async def weather_lookup(
    arguments: dict[str, Any], tool: ToolSpec, profile: AgentProfile
) -> dict[str, Any]:
    zip_code = arguments.get("zip_code")
    if not isinstance(zip_code, str) or re.fullmatch(r"[0-9]{5}", zip_code.strip()) is None:
        return {"error": "Please provide a five-digit U.S. ZIP code as text, including any leading zero."}
    zip_code = zip_code.strip()
    cfg = tool.handler_config
    temperature_unit = cfg.get("temperature_unit", "fahrenheit")
    wind_speed_unit = cfg.get("wind_speed_unit", "mph")
    if temperature_unit not in ("fahrenheit", "celsius") or wind_speed_unit not in ("mph", "kmh", "ms", "kn"):
        return {"error": "Invalid weather handler units in the agent profile."}
    timeout = cfg.get("timeout_seconds", 15)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 30:
        return {"error": "Weather handler timeout_seconds must be greater than zero and at most 30."}
    user_agent = cfg.get("user_agent", DEFAULT_USER_AGENT)
    if not isinstance(user_agent, str) or not user_agent.strip() or not user_agent.isascii() or any(
        ord(char) < 32 or ord(char) == 127 for char in user_agent
    ):
        return {"error": "Weather handler user_agent must be a non-empty printable ASCII identifier."}

    try:
        async with asyncio.timeout(timeout):
            async with aiohttp.ClientSession(headers={"User-Agent": user_agent, "Accept": "application/geo+json, application/json"}) as session:
                async with session.get(f"{ZIP_ENDPOINT}/{zip_code}", allow_redirects=False) as response:
                    if response.status == 404:
                        return {
                            "error": "ZIP code not found by the location provider. Ask for another U.S. ZIP code.",
                            "zip_code": zip_code,
                        }
                    if response.status != 200:
                        raise WeatherUnavailable(f"ZIP lookup returned HTTP {response.status}.")
                    location = (await response.json())["places"][0]
                latitude, longitude = float(location["latitude"]), float(location["longitude"])
                if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                    raise WeatherUnavailable("Location provider returned invalid coordinates.")
                point = (await _get_json(session, f"{NWS_ENDPOINT}/points/{latitude:.4f},{longitude:.4f}"))["properties"]
                forecast_url = _nws_url(point["forecast"])
                stations_url = _nws_url(point["observationStations"])
                zone = ZoneInfo(point["timeZone"])
                forecast_data = await _get_json(session, forecast_url)
                stations = await _get_json(session, stations_url)
                station = stations["features"][0]["properties"]["stationIdentifier"]
                if not isinstance(station, str) or re.fullmatch(r"[A-Za-z0-9_-]+", station) is None:
                    raise WeatherUnavailable("NWS returned an invalid observation station.")
                observation_url = f"{NWS_ENDPOINT}/stations/{station}/observations/latest"
                current = (await _get_json(session, observation_url))["properties"]
        now = datetime.now(timezone.utc)
        observed_at = _timestamp(current["timestamp"])
        temperature = _observation_temperature(current, "temperature", temperature_unit)
        feels_like = _observation_temperature(current, "windChill", temperature_unit)
        if feels_like is None:
            feels_like = _observation_temperature(current, "heatIndex", temperature_unit)
        humidity = (current.get("relativeHumidity") or {}).get("value")
        stale = observed_at < now - timedelta(hours=3)
        notices = []
        if temperature is None:
            notices.append("Latest station temperature was not reported. Use only the labelled forecast for predicted temperatures.")
        if stale:
            notices.append("Station observation is over three hours old; report its timestamp, not as current weather.")
        return {
            "zip_code": zip_code,
            "place": location["place name"],
            "state": location["state"],
            "timezone": zone.key,
            "units": {"temperature": temperature_unit, "wind_speed": wind_speed_unit},
            "current": {
                "time": observed_at.astimezone(zone).isoformat(),
                "station": station,
                "is_stale": stale,
                "condition": current.get("textDescription") or None,
                "temperature": temperature,
                "feels_like": feels_like,
                "humidity_percent": None if humidity is None else round(_number(humidity), 1),
                "wind_speed": _wind(current.get("windSpeed") or {}, wind_speed_unit),
            },
            "forecast": _forecast(forecast_data["properties"]["periods"], zone, temperature_unit, now),
            "notices": notices,
            "sources": {
                "weather": "https://www.weather.gov/",
                "location": "https://www.zippopotam.us/",
                "forecast": forecast_url,
                "observation": observation_url,
                "terms": "https://www.weather.gov/disclaimer",
            },
        }
    except WeatherUnavailable as exc:
        return {"error": f"{exc} Do not invent weather; ask the caller to try again later."}
    except (TimeoutError, aiohttp.ClientError):
        return {"error": "Live weather is unavailable right now. Please try again later; do not invent readings."}
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        return {"error": "A weather provider returned incomplete or invalid data. Do not invent readings; try again later."}
