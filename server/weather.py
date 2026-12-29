"""LAN forecast feed. All upstream requests originate on the launcher server."""
import datetime
import json
import math
import os
import threading
import time
import urllib.parse
import urllib.request


class WeatherFeed:
    def __init__(self):
        self.lock = threading.Lock()
        self.location = None
        self.location_at = 0
        self.forecast = None
        self.attempt_at = 0

    @staticmethod
    def get_json(url):
        with urllib.request.urlopen(url, timeout=5) as response:
            return json.loads(response.read(65536))

    def locate(self, now):
        if self.location and now - self.location_at < 86400:
            return self.location
        manual = os.environ.get("ALVIDAA_WEATHER_LOCATION", "")
        if manual:
            lat, lon, city = manual.split(",", 2)
        else:
            data = self.get_json("https://ipapi.co/json/")
            if data.get("error"):
                raise ValueError("IP location unavailable")
            lat, lon, city = data["latitude"], data["longitude"], data["city"]
        lat, lon = float(lat), float(lon)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Invalid weather coordinates")
        city = " ".join(city.split())[:64] if isinstance(city, str) else ""
        if not city:
            raise ValueError("Missing city")
        self.location = (lat, lon, city)
        self.location_at = now
        return self.location

    @staticmethod
    def temperature(value):
        value = float(value)
        if not math.isfinite(value) or not -100 <= value <= 70:
            raise ValueError("Invalid temperature")
        return round(value)

    def refresh(self, now):
        lat, lon, city = self.locate(now)
        query = urllib.parse.urlencode({
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 3,
            "current": "temperature_2m,weather_code,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
        })
        data = self.get_json("https://api.open-meteo.com/v1/forecast?" + query)
        current, daily = data["current"], data["daily"]
        days = []
        for i in range(3):
            date = datetime.date.fromisoformat(daily["time"][i])
            day = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[date.weekday()]
            days.append({"day": day, "code": int(daily["weather_code"][i]),
                         "high": self.temperature(daily["temperature_2m_max"][i]),
                         "low": self.temperature(daily["temperature_2m_min"][i])})
        return {"city": city, "temperature": self.temperature(current["temperature_2m"]),
                "code": int(current["weather_code"]), "daylight": bool(current["is_day"]),
                "days": days, "updated": int(now)}

    def get(self):
        with self.lock:
            now = time.time()
            if self.forecast and now - self.forecast["updated"] < 900:
                return self.forecast
            if now - self.attempt_at >= 60:
                self.attempt_at = now
                try:
                    self.forecast = self.refresh(now)
                except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError):
                    pass
            if self.forecast and now - self.forecast["updated"] < 86400:
                return self.forecast
            return None


feed = WeatherFeed()


if __name__ == "__main__":
    import argparse
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/api/weather":
                self.send_error(404)
                return
            forecast = feed.get()
            body = json.dumps(forecast or {}).encode()
            self.send_response(200 if forecast else 503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    parser = argparse.ArgumentParser(description="LAN launcher weather feed")
    parser.add_argument("--host", required=True, help="LAN interface address")
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    ThreadingHTTPServer((options.host, options.port), Handler).serve_forever()
