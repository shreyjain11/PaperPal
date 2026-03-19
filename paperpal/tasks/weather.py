"""Weather via wttr.in (free, no API key)."""

import logging
import requests

from paperpal.config import DEFAULT_CITY

logger = logging.getLogger(__name__)

_HEADERS = {"User-Agent": "PaperPal/1.0", "Accept": "application/json"}


def handle(args: str) -> str:
    args = args.strip()

    if args.lower() == "forecast":
        return _forecast(DEFAULT_CITY)

    if " forecast" in args.lower():
        city = args.lower().replace("forecast", "").strip()
        return _forecast(city or DEFAULT_CITY)

    city = args if args else DEFAULT_CITY
    return _current(city)


def _get_json(city: str) -> dict:
    encoded = city.replace(" ", "+").replace(",", "")
    url = f"https://wttr.in/{encoded}?format=j1"
    resp = requests.get(url, timeout=10, headers=_HEADERS)
    resp.raise_for_status()
    top = resp.json()
    return top.get("data", top)


def _current(city: str) -> str:
    try:
        data = _get_json(city)
        cur = data["current_condition"][0]
        desc = cur["weatherDesc"][0]["value"]
        temp_f = cur["temp_F"]
        feels = cur["FeelsLikeF"]
        humidity = cur["humidity"]
        wind = cur["windspeedMiles"]
        return (
            f"Weather in {city}:\n"
            f"  {desc}, {temp_f}F (feels {feels}F)\n"
            f"  Humidity: {humidity}% | Wind: {wind} mph"
        )
    except Exception as exc:
        logger.warning("Weather JSON failed for %s: %s", city, exc)
        try:
            encoded = city.replace(" ", "+").replace(",", "")
            resp = requests.get(
                f"https://wttr.in/{encoded}?format=%C+%t+%h+%w",
                timeout=10,
                headers={"User-Agent": "PaperPal/1.0"},
            )
            return f"Weather in {city}: {resp.text.strip()}"
        except Exception:
            return "Couldn't fetch weather right now."


def _forecast(city: str) -> str:
    try:
        data = _get_json(city)
        lines = [f"3-day forecast for {city}:\n"]
        for day in data.get("weather", [])[:3]:
            d = day["date"]
            hi = day["maxtempF"]
            lo = day["mintempF"]
            desc = day["hourly"][4]["weatherDesc"][0]["value"]
            lines.append(f"  {d}: {desc}, {lo}-{hi}F")
        return "\n".join(lines)
    except Exception:
        return "Couldn't fetch forecast right now."
