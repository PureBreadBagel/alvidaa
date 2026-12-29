import unittest
from unittest.mock import patch

from server.weather import WeatherFeed


class WeatherTests(unittest.TestCase):
    def test_auto_location_forecast_cache_and_outage(self):
        feed = WeatherFeed()
        location = {"latitude": 42.7, "longitude": 23.3, "city": "Sofia"}
        upstream = {
            "current": {"temperature_2m": 7.3, "weather_code": 2, "is_day": 1},
            "daily": {"time": ["2026-12-19", "2026-12-20", "2026-12-21"],
                      "weather_code": [2, 61, 0], "temperature_2m_max": [9, 6, 8],
                      "temperature_2m_min": [1, 0, -2]},
        }
        with patch.dict("os.environ", {"ALVIDAA_WEATHER_LOCATION": ""}), \
             patch.object(feed, "get_json", side_effect=[location, upstream, OSError()]) as get_json, \
             patch("server.weather.time.time", return_value=1800000000) as clock:
            first = feed.get()
            self.assertEqual(first["city"], "Sofia")
            self.assertEqual(first["temperature"], 7)
            self.assertEqual(first["days"][0]["day"], "Sat")
            self.assertEqual(feed.get(), first)
            self.assertEqual(get_json.call_count, 2)
            clock.return_value += 901
            self.assertEqual(feed.get(), first)
            self.assertEqual(get_json.call_count, 3)
            clock.return_value += 86400
            with patch.object(feed, "get_json", side_effect=OSError()):
                self.assertIsNone(feed.get())

    def test_manual_location(self):
        feed = WeatherFeed()
        with patch.dict("os.environ", {"ALVIDAA_WEATHER_LOCATION": "42.7,23.3,Sofia"}):
            self.assertEqual(feed.locate(100), (42.7, 23.3, "Sofia"))
        with patch.dict("os.environ", {"ALVIDAA_WEATHER_LOCATION": "999,23.3,Sofia"}):
            with self.assertRaises(ValueError):
                WeatherFeed().locate(100)
