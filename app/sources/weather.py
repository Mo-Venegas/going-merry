"""Weather: Open-Meteo forecast and National Weather Service alerts (US only)."""
import json
import urllib.request
from app.core import UA, cfg, fetch

WMO = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog", 51: "Drizzle", 53: "Drizzle",
       55: "Drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain", 71: "Snow",
       73: "Snow", 75: "Heavy snow", 80: "Showers", 81: "Showers", 82: "Heavy showers", 95: "Thunderstorms",
       96: "Thunderstorms", 99: "Thunderstorms"}

def weather():
    loc = cfg()["location"]
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={loc['lat']}&longitude={loc['lon']}"
           "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
           "&hourly=temperature_2m,precipitation_probability,weather_code"
           "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,precipitation_sum,wind_speed_10m_max,uv_index_max"
           "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&timezone=America%2FNew_York&forecast_days=6")
    return json.loads(fetch(url))

# --- panels ---

def nws_alerts():
    """Active National Weather Service alerts for Merry's location (free, no key; they ask for a descriptive UA)."""
    loc = cfg()["location"]
    req = urllib.request.Request(f"https://api.weather.gov/alerts/active?point={loc['lat']},{loc['lon']}",
                                 headers={"User-Agent": UA, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=12) as r:
        d = json.loads(r.read())
    return [{"event": f["properties"].get("event", ""), "headline": f["properties"].get("headline", ""),
             "severity": f["properties"].get("severity", ""), "ends": f["properties"].get("ends") or f["properties"].get("expires", ""),
             "desc": (f["properties"].get("description") or "")[:900]} for f in d.get("features", [])]
