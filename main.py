#! /usr/bin/env python3
"""
Weather Recording System v1.1 - Fire HD 8 preparation
Kivy interface; preserves the existing v1.0.3 JSON data format.

Requirements:
    python -m pip install kivy

Run:
    python weather_recording_system_kivy.py

The app uses the same ./data/observations.json, locations.json and
settings.json files as weather_recording_system_v1_0_3.py.
"""

import json
import os
import csv
import html
import zipfile
import urllib.parse
import urllib.request
import ssl
import threading
import tempfile
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean

from kivy.app import App
from kivy.utils import platform
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle, Line, Ellipse
from kivy.uix.widget import Widget


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OBSERVATIONS_FILE = DATA_DIR / "observations.json"
LOCATIONS_FILE = DATA_DIR / "locations.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog", 51: "Light drizzle", 53: "Drizzle",
    55: "Dense drizzle", 56: "Freezing drizzle", 57: "Heavy freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain",
    67: "Heavy freezing rain", 71: "Light snow", 73: "Snow",
    75: "Heavy snow", 77: "Snow grains", 80: "Rain showers",
    81: "Moderate rain showers", 82: "Heavy rain showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail",
    99: "Heavy thunderstorm with hail",
}


def load_json(path, default):
    """Load a JSON data file without silently discarding damaged user data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        return default.copy()
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        # Leave the original exactly where it is. Never turn a parse failure
        # into an empty dataset that could later overwrite the user's records.
        raise RuntimeError(
            f"Cannot safely read {path.name}. The original file has been "
            f"left untouched. Make a copy and repair/restore it before continuing. ({exc})"
        ) from exc
    if not isinstance(value, type(default)):
        raise RuntimeError(
            f"{path.name} has an unexpected JSON structure; it was not changed."
        )
    return value


def save_json(path, value):
    """Atomically replace one JSON file after a complete, flushed write."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=str(path.parent),
            prefix=path.name + ".", suffix=".tmp", delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle, indent=4, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                logging.exception("Could not remove temporary JSON file %s", temporary)


def api_json(url, timeout=20):
    request = urllib.request.Request(
        url, headers={"User-Agent": "WeatherRecordingSystem/1.1"}
    )
    if platform == "android":
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    else:
        context = ssl.create_default_context()

    with urllib.request.urlopen(
        request, timeout=timeout, context=context
    ) as response:
        return json.loads(response.read().decode("utf-8"))


def make_label(text="", height=dp(54), font_size="22sp", bold=False):
    label = Label(
        text=str(text), size_hint_y=None, height=height,
        font_size=font_size, bold=bold, halign="left", valign="middle"
    )
    label.bind(size=lambda obj, size: setattr(obj, "text_size", (size[0], None)))
    return label


class WeatherChart(Widget):
    """Responsive Kivy chart with numeric Y labels and date labels."""
    def __init__(self, values=None, labels=None, chart_type="line", **kwargs):
        super().__init__(**kwargs)
        self.values = values or []
        self.labels = labels or []
        self.chart_type = chart_type
        self.value_suffix = ""
        self.value_decimals = 1
        self._axis_labels = []
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def set_data(self, values, labels, chart_type="line",
                 value_suffix="", value_decimals=1):
        self.values = list(values)
        self.labels = list(labels)
        self.chart_type = chart_type
        self.value_suffix = value_suffix
        self.value_decimals = value_decimals
        self.redraw()

    def _clear_axis_labels(self):
        for label in self._axis_labels:
            self.remove_widget(label)
        self._axis_labels.clear()

    def _add_axis_label(self, text, x, y, width, height, align="center"):
        label = Label(
            text=str(text), size_hint=(None, None),
            size=(width, height), pos=(x, y),
            font_size="13sp", color=(0.88, 0.91, 0.95, 1),
            halign=align, valign="middle"
        )
        label.text_size = label.size
        self.add_widget(label)
        self._axis_labels.append(label)

    def redraw(self, *_):
        self._clear_axis_labels()
        self.canvas.clear()
        with self.canvas:
            Color(0.10, 0.13, 0.18, 1)
            Rectangle(pos=self.pos, size=self.size)

            left = self.x + dp(66)
            right = self.right - dp(14)
            bottom = self.y + dp(58)
            top = self.top - dp(16)
            width = max(1, right - left)
            height = max(1, top - bottom)

            Color(0.35, 0.40, 0.47, 0.65)
            for step in range(5):
                y = bottom + height * step / 4
                Line(points=[left, y, right, y], width=1)
            Line(points=[left, bottom, left, top], width=1.2)
            Line(points=[left, bottom, right, bottom], width=1.2)

            vals = [float(v) for v in self.values if v is not None]
            if not vals:
                self._add_axis_label("No data", left, bottom + height / 2,
                                     width, dp(28))
                return

            low, high = min(vals), max(vals)
            if high == low:
                padding = max(abs(high) * 0.1, 1)
                low, high = low - padding, high + padding
            else:
                padding = (high - low) * 0.12
                low, high = low - padding, high + padding

            # Numeric Y-axis labels.
            for step in range(5):
                fraction = step / 4
                y = bottom + height * fraction
                tick_value = low + (high - low) * fraction
                self._add_axis_label(
                    f"{tick_value:.1f}", self.x, y - dp(11),
                    dp(58), dp(22), "right"
                )

            count = len(self.values)
            valid = [(i, float(value)) for i, value in enumerate(self.values)
                     if value is not None]
            points = []
            for i, value in valid:
                x = left + width * i / max(1, count - 1)
                y = bottom + (value - low) / (high - low) * height
                points.extend([x, y])

            Color(0.12, 0.78, 0.78, 1)
            if self.chart_type == "bar":
                bar_width = max(dp(3), width / max(1, count) * 0.55)
                for i, value in valid:
                    x = left + width * i / max(1, count) + bar_width * 0.4
                    y = bottom + (value - low) / (high - low) * height
                    Rectangle(pos=(x, bottom),
                              size=(bar_width, max(1, y - bottom)))
            else:
                if len(points) >= 4:
                    Line(points=points, width=2.2, cap="round", joint="round")
                # A single reading is represented by a visible point.
                for i, value in valid:
                    x = left + width * i / max(1, count - 1)
                    y = bottom + (value - low) / (high - low) * height
                    Ellipse(pos=(x - dp(5), y - dp(5)),
                            size=(dp(10), dp(10)))

            # Show the forecast value beside every plotted point or bar.
            for i, value in valid:
                x = left + width * i / max(1, count - 1)
                y = bottom + (value - low) / (high - low) * height
                label_width = max(dp(42), min(dp(76), width / max(1, count) * 1.15))
                label_text = f"{value:.{self.value_decimals}f}{self.value_suffix}"
                label_y = min(self.top - dp(27), y + dp(5))
                self._add_axis_label(
                    label_text, x - label_width / 2, label_y,
                    label_width, dp(22)
                )

            # Date labels at the first, middle and last observations.
            if self.labels:
                indices = sorted(set((0, len(self.labels) // 2,
                                      len(self.labels) - 1)))
                for index in indices:
                    if 0 <= index < len(self.labels):
                        x = left + width * index / max(1, len(self.labels) - 1)
                        label_width = dp(76)
                        # Keep the first and last date labels inside the chart.
                        label_x = min(
                            max(self.x + dp(62), x - label_width / 2),
                            self.right - label_width - dp(6)
                        )
                        self._add_axis_label(
                            self.labels[index], label_x,
                            self.y + dp(12), label_width, dp(24)
                        )


class WeatherGUI(App):
    def build(self):
        global DATA_DIR, OBSERVATIONS_FILE, LOCATIONS_FILE, SETTINGS_FILE
        self.title = "Weather Recording System"
        # Keep the soft keyboard from obscuring active fields on Fire tablets.
        Window.softinput_mode = "below_target"
        # Android's packaged application directory is read-only. Store user
        # data in Kivy's private, writable application directory instead.
        if platform == "android":
            DATA_DIR = Path(self.user_data_dir) / "data"
            OBSERVATIONS_FILE = DATA_DIR / "observations.json"
            LOCATIONS_FILE = DATA_DIR / "locations.json"
            SETTINGS_FILE = DATA_DIR / "settings.json"
        self.observations = load_json(OBSERVATIONS_FILE, [])
        self.locations = load_json(LOCATIONS_FILE, [])
        self.settings = load_json(SETTINGS_FILE, {"unit": "C"})
        if self.settings.get("unit") not in ("C", "F"):
            self.settings["unit"] = "C"

        self.root_tabs = TabbedPanel(
            do_default_tab=False, tab_width=dp(132),
            size_hint=(1, 1)
        )
        self.pages = {}
        for name in (
            "Dashboard", "Weather", "Forecast", "Graphs", "Statistics",
            "History", "Reports", "Data", "Astronomy", "Warnings", "Settings"
        ):
            tab = TabbedPanelItem(text=name)
            tab.font_size = "19sp"
            scroll = ScrollView()
            body = GridLayout(
                cols=1, spacing=dp(12), padding=dp(16),
                size_hint_y=None
            )
            body.bind(minimum_height=body.setter("height"))
            scroll.add_widget(body)
            tab.add_widget(scroll)
            self.root_tabs.add_widget(tab)
            self.pages[name] = body

        self.refresh_all()
        return self.root_tabs

    def show_busy(self, message):
        content = Label(text=message, font_size="20sp")
        self._busy_popup = Popup(
            title="Please wait", content=content,
            size_hint=(0.82, 0.30), auto_dismiss=False
        )
        self._busy_popup.open()

    def close_busy(self):
        popup = getattr(self, "_busy_popup", None)
        if popup and popup.parent:
            popup.dismiss()
        self._busy_popup = None

    def run_in_background(self, target, *args):
        """Run a blocking network task without freezing the Kivy interface."""
        thread = threading.Thread(target=target, args=args, daemon=True)
        thread.start()
        return thread

    def add_text(self, page, text, height=dp(54), bold=False):
        self.pages[page].add_widget(make_label(text, height, bold=bold))

    def add_button(self, page, text, callback):
        button = Button(
            text=text, size_hint_y=None, height=dp(62),
            font_size="21sp"
        )
        button.bind(on_release=lambda *_: callback())
        self.pages[page].add_widget(button)
        return button

    def add_spinner(self, page, values=None):
        names = [x["name"] for x in self.locations]
        spinner = Spinner(
            text=(names[0] if names else "Add a location first"),
            values=names, size_hint_y=None, height=dp(62), font_size="21sp"
        )
        self.pages[page].add_widget(spinner)
        return spinner

    def selected_location(self, spinner):
        return next(
            (x for x in self.locations if x["name"] == spinner.text), None
        )

    def popup(self, title, message):
        content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        message_label = Label(
            text=str(message),
            halign="center",
            valign="middle",
            font_size="18sp"
        )
        message_label.bind(
            size=lambda widget, size: setattr(widget, "text_size", size)
        )
        content.add_widget(message_label)
        close = Button(text="Close", size_hint_y=None, height=dp(54), font_size="21sp")
        content.add_widget(close)
        popup = Popup(title=title, content=content, size_hint=(.88, .65))
        close.bind(on_release=popup.dismiss)
        popup.open()

    def refresh_all(self):
        for page in self.pages.values():
            page.clear_widgets()
        self.build_dashboard()
        self.build_weather()
        self.build_forecast()
        self.build_graphs()
        self.build_statistics()
        self.build_history()
        self.build_reports()
        self.build_data_management()
        self.build_astronomy()
        self.build_warnings()
        self.build_settings()

    def latest_records(self):
        return sorted(
            self.observations,
            key=lambda r: (r.get("date", ""), r.get("time", "")),
            reverse=True
        )

    def location_records(self, location):
        if not location:
            return []
        return [
            r for r in self.observations
            if r.get("location_id") == location.get("id")
        ]

    def build_dashboard(self):
        """Build the v1.0 overview dashboard without changing stored data."""
        p = "Dashboard"
        body = self.pages[p]

        self.add_text(p, "WEATHER DASHBOARD", dp(52), True)
        self.add_text(
            p, "A quick overview of your saved weather observations",
            dp(38)
        )

        # At-a-glance application totals.
        overview = GridLayout(
            cols=2, spacing=dp(10), padding=dp(4),
            size_hint_y=None
        )
        overview.bind(minimum_height=overview.setter("height"))

        overview_items = [
            ("Saved locations", str(len(self.locations))),
            ("Observations", str(len(self.observations))),
        ]
        for heading, value in overview_items:
            card = BoxLayout(
                orientation="vertical", padding=dp(10), spacing=dp(3),
                size_hint_y=None, height=dp(100)
            )
            with card.canvas.before:
                Color(0.12, 0.17, 0.23, 1)
                card._bg = Rectangle(pos=card.pos, size=card.size)
            card.bind(
                pos=lambda obj, pos: setattr(obj._bg, "pos", pos),
                size=lambda obj, size: setattr(obj._bg, "size", size)
            )
            card.add_widget(make_label(heading, dp(34), "18sp", True))
            card.add_widget(make_label(value, dp(44), "25sp", True))
            overview.add_widget(card)
        body.add_widget(overview)

        latest = self.latest_records()
        self.add_text(p, "LATEST OBSERVATION", dp(44), True)

        if latest:
            record = latest[0]
            loc_name = next(
                (x.get("name", "Unknown location") for x in self.locations
                 if x.get("id") == record.get("location_id")),
                "Unknown location"
            )
            stamp = " ".join(
                part for part in
                (str(record.get("date", "")), str(record.get("time", "")))
                if part
            )
            self.add_text(p, f"{loc_name}    |    {stamp}", dp(38), True)

            readings = GridLayout(
                cols=2, spacing=dp(10), padding=dp(4),
                size_hint_y=None
            )
            readings.bind(minimum_height=readings.setter("height"))
            items = [
                ("Temperature", self.format_temp(record.get("temperature"))),
                ("Feels like", self.format_temp(record.get("feels_like"))),
                ("Humidity", f"{record.get('humidity', 'N/A')}%"),
                ("Pressure", f"{record.get('pressure', 'N/A')} hPa"),
                ("Wind", f"{record.get('wind_speed', 'N/A')} km/h"),
                ("Rainfall", f"{record.get('rainfall', 'N/A')} mm"),
            ]
            for heading, value in items:
                card = BoxLayout(
                    orientation="vertical", padding=dp(10),
                    spacing=dp(3), size_hint_y=None, height=dp(96)
                )
                with card.canvas.before:
                    Color(0.12, 0.17, 0.23, 1)
                    card._bg = Rectangle(pos=card.pos, size=card.size)
                card.bind(
                    pos=lambda obj, pos: setattr(obj._bg, "pos", pos),
                    size=lambda obj, size: setattr(obj._bg, "size", size)
                )
                card.add_widget(make_label(heading, dp(32), "17sp", True))
                card.add_widget(make_label(value, dp(44), "22sp", True))
                readings.add_widget(card)
            body.add_widget(readings)
        else:
            self.add_text(
                p,
                "No observations have been recorded yet. Open the Weather tab "
                "to retrieve current conditions or record an observation.",
                dp(76)
            )

        self.add_button(p, "Refresh dashboard", self.refresh_all)

        self.add_text(p, "SAVED LOCATIONS", dp(44), True)
        if not self.locations:
            self.add_text(
                p, "No locations saved yet. Use automatic location search "
                "in the Weather tab to add one."
            )
        else:
            for loc in self.locations:
                name = loc.get("name", "Unnamed location")
                latitude = loc.get("latitude", "N/A")
                longitude = loc.get("longitude", "N/A")
                self.add_text(
                    p, f"{name}   |   {latitude}, {longitude}", dp(42)
                )

        if latest:
            self.add_text(p, "RECENT OBSERVATIONS", dp(44), True)
            for record in latest[:5]:
                loc_name = next(
                    (x.get("name", "Unknown") for x in self.locations
                     if x.get("id") == record.get("location_id")),
                    "Unknown"
                )
                self.add_text(
                    p,
                    f"{record.get('date', '')} {record.get('time', '')}  |  "
                    f"{loc_name}  |  "
                    f"{self.format_temp(record.get('temperature'))}  |  "
                    f"{record.get('condition', 'N/A')}",
                    dp(42)
                )

    def format_temp(self, celsius):
        if celsius is None:
            return "N/A"
        value = celsius if self.settings["unit"] == "C" else celsius * 9 / 5 + 32
        return f"{value:.1f} °{self.settings['unit']}"

    def build_weather(self):
        p = "Weather"
        self.add_text(p, "CURRENT WEATHER", dp(44), True)
        self.weather_location = self.add_spinner(p)
        self.add_button(p, "Retrieve current weather", self.fetch_current)
        self.add_button(p, "Search for a location automatically", self.search_location_dialog)
        self.add_button(p, "Add location manually", self.add_location_dialog)
        self.add_button(p, "Record a manual observation", self.manual_record_dialog)
        self.add_text(p, "Current weather results will appear in this tab.")

    def fetch_current(self):
        loc = self.selected_location(self.weather_location)
        if not loc:
            self.popup("Location required", "Please add and select a location first.")
            return
        self.show_busy("Retrieving current weather from Open-Meteo...")
        self.run_in_background(self._fetch_current_worker, loc)

    def _fetch_current_worker(self, loc):
        try:
            params = {
                "latitude": loc["latitude"], "longitude": loc["longitude"],
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,cloud_cover,pressure_msl,"
                    "wind_speed_10m,wind_direction_10m,uv_index"
                ),
                "timezone": "auto"
            }
            data = api_json("https://api.open-meteo.com/v1/forecast?" +
                            urllib.parse.urlencode(params))
            cur = data["current"]
            weather = {
                "temperature": cur.get("temperature_2m"),
                "feels_like": cur.get("apparent_temperature"),
                "humidity": cur.get("relative_humidity_2m"),
                "pressure": cur.get("pressure_msl"),
                "wind_speed": cur.get("wind_speed_10m"),
                "wind_direction": cur.get("wind_direction_10m"),
                "rainfall": cur.get("precipitation"),
                "cloud_cover": cur.get("cloud_cover"),
                "uv_index": cur.get("uv_index"),
                "condition": WEATHER_CODES.get(cur.get("weather_code"), "Unknown"),
                "source": "Open-Meteo"
            }
            now = datetime.now()
            record = {
                "id": max((r.get("id", 0) for r in self.observations), default=0) + 1,
                "location_id": loc["id"], "date": now.date().isoformat(),
                "time": now.strftime("%H:%M:%S"),
                "recorded_at": now.astimezone().isoformat(timespec="seconds"),
                **weather
            }
            Clock.schedule_once(
                lambda dt, rec=record, wx=weather, location=loc:
                    self._complete_current_fetch(rec, wx, location), 0
            )
        except Exception as exc:
            message = str(exc)
            Clock.schedule_once(
                lambda dt, msg=message: (self.close_busy(),
                    self.popup("Weather retrieval failed", msg)), 0
            )

    def _complete_current_fetch(self, record, weather, loc):
        self.close_busy()
        self.observations.append(record)
        save_json(OBSERVATIONS_FILE, self.observations)
        self._show_current(weather, loc)

    def _show_current(self, weather, loc):
        self.popup(
            f"Current weather - {loc['name']}",
            "\n".join([
                f"Temperature: {self.format_temp(weather['temperature'])}",
                f"Conditions: {weather['condition']}",
                f"Feels like: {self.format_temp(weather['feels_like'])}",
                f"Humidity: {weather['humidity']}%",
                f"Pressure: {weather['pressure']} hPa",
                f"Wind: {weather['wind_speed']} km/h",
                f"Rainfall: {weather['rainfall']} mm",
                f"UV index: {weather['uv_index']}",
                "Observation saved to history."
            ])
        )
        self.refresh_all()

    def build_forecast(self):
        p = "Forecast"
        self.add_text(p, "WEATHER FORECAST", dp(44), True)
        self.forecast_location = self.add_spinner(p)
        self.add_button(p, "Search for a location automatically", self.search_location_dialog)
        self.forecast_days = Spinner(
            text="7 days", values=("Today", "3 days", "7 days", "14 days"),
            size_hint_y=None, height=dp(44)
        )
        self.pages[p].add_widget(self.forecast_days)
        self.add_button(p, "Get forecast", self.fetch_forecast)
        self.add_text(
            p,
            "Forecasts are predictions, not recorded observations. "
            "They are kept separate from your historical statistics.",
            dp(60)
        )
        # Forecast charts are kept separate from recorded-observation graphs.
        self.add_text(p, "GRAPHICAL FORECAST", dp(40), True)
        self.add_text(p, "Daily maximum temperature", dp(32), True)
        self.forecast_temperature_chart = WeatherChart(
            values=[], labels=[], chart_type="line",
            size_hint_y=None, height=dp(270)
        )
        self.pages[p].add_widget(self.forecast_temperature_chart)

        self.add_text(p, "Expected rainfall (mm)", dp(32), True)
        self.forecast_rain_chart = WeatherChart(
            values=[], labels=[], chart_type="bar",
            size_hint_y=None, height=dp(270)
        )
        self.pages[p].add_widget(self.forecast_rain_chart)

        self.add_text(p, "Chance of rain (%)", dp(32), True)
        self.forecast_probability_chart = WeatherChart(
            values=[], labels=[], chart_type="bar",
            size_hint_y=None, height=dp(270)
        )
        self.pages[p].add_widget(self.forecast_probability_chart)

        self.forecast_output = make_label(
            "Choose a location and press Get forecast.", dp(48), "18sp"
        )
        self.pages[p].add_widget(self.forecast_output)
        self.add_text(p, "DAILY CONDITIONS", dp(38), True)
        self.forecast_details = GridLayout(
            cols=2, spacing=dp(8), padding=dp(4), size_hint_y=None
        )
        self.forecast_details.bind(
            minimum_height=self.forecast_details.setter("height")
        )
        self.pages[p].add_widget(self.forecast_details)

    def fetch_forecast(self):
        loc = self.selected_location(self.forecast_location)
        if not loc:
            self.popup("Location required", "Please add and select a location first.")
            return
        days = {"Today": 1, "3 days": 3, "7 days": 7, "14 days": 14}[self.forecast_days.text]
        self.show_busy("Retrieving forecast...")
        self.run_in_background(self._forecast_worker, loc, days)

    def _forecast_worker(self, loc, days):
        try:
            params = {
                "latitude": loc["latitude"], "longitude": loc["longitude"],
                "daily": (
                    "weather_code,temperature_2m_max,temperature_2m_min,"
                    "precipitation_sum,precipitation_probability_max,"
                    "wind_speed_10m_max,wind_direction_10m_dominant,"
                    "sunrise,sunset,uv_index_max"
                ),
                "timezone": "auto", "forecast_days": days
            }
            data = api_json("https://api.open-meteo.com/v1/forecast?" +
                            urllib.parse.urlencode(params))
            Clock.schedule_once(lambda dt: self._display_forecast(data, loc), 0)
        except Exception as exc:
            message = str(exc)
            Clock.schedule_once(
                lambda dt, msg=message: (self.close_busy(),
                    self.popup("Forecast unavailable", msg)), 0
            )

    def _display_forecast(self, data, loc):
        self.close_busy()
        daily = data.get("daily", {})
        dates = daily.get("time", [])
        if not dates:
            self.forecast_output.text = "No forecast data was returned."
            return
        # Populate the graphical forecast. Open-Meteo supplies Celsius;
        # convert maximum temperatures to the unit selected in Settings.
        max_temperatures = daily.get("temperature_2m_max", [])
        rainfall = daily.get("precipitation_sum", [])
        probability = daily.get("precipitation_probability_max", [])
        chart_labels = [
            datetime.fromisoformat(day).strftime("%d %b")
            for day in dates
        ]

        def values_for_chart(values):
            return [
                values[i] if i < len(values) else None
                for i in range(len(dates))
            ]

        temperature_values = values_for_chart(max_temperatures)
        if self.settings.get("unit") == "F":
            temperature_values = [
                (value * 9 / 5 + 32) if value is not None else None
                for value in temperature_values
            ]

        temperature_suffix = "°F" if self.settings.get("unit") == "F" else "°C"
        self.forecast_temperature_chart.set_data(
            temperature_values, chart_labels, "line",
            value_suffix=temperature_suffix, value_decimals=1
        )
        self.forecast_rain_chart.set_data(
            values_for_chart(rainfall), chart_labels, "bar",
            value_suffix=" mm", value_decimals=1
        )
        self.forecast_probability_chart.set_data(
            values_for_chart(probability), chart_labels, "bar",
            value_suffix="%", value_decimals=0
        )

        for i, day in enumerate(dates):
            code = (daily.get("weather_code") or [None] * len(dates))[i]
            condition = WEATHER_CODES.get(code, "Unknown conditions")
            minimum = (daily.get("temperature_2m_min") or ["N/A"] * len(dates))[i]
            maximum = (daily.get("temperature_2m_max") or ["N/A"] * len(dates))[i]
            rain = (daily.get("precipitation_sum") or ["N/A"] * len(dates))[i]
            chance = (daily.get("precipitation_probability_max") or ["N/A"] * len(dates))[i]
            wind = (daily.get("wind_speed_10m_max") or ["N/A"] * len(dates))[i]
            direction = (daily.get("wind_direction_10m_dominant") or ["N/A"] * len(dates))[i]
            uv = (daily.get("uv_index_max") or ["N/A"] * len(dates))[i]
            sunrise = (daily.get("sunrise") or ["N/A"] * len(dates))[i]
            sunset = (daily.get("sunset") or ["N/A"] * len(dates))[i]
            day_name = datetime.fromisoformat(day).strftime("%a, %d %b")
            sunrise_text = str(sunrise).split("T")[-1] if "T" in str(sunrise) else str(sunrise)
            sunset_text = str(sunset).split("T")[-1] if "T" in str(sunset) else str(sunset)
            card_text = (
                f"[b]{day_name}[/b]  •  {condition}\n"
                f"{self.format_temp(minimum)} – {self.format_temp(maximum)}\n"
                f"Rain {rain} mm  |  Chance {chance}%\n"
                f"Wind {wind} km/h ({direction}°)  |  UV {uv}\n"
                f"Sunrise {sunrise_text}  |  Sunset {sunset_text}"
            )
            card = Label(
                text=card_text, markup=True, size_hint_y=None,
                height=dp(142), font_size="16sp",
                halign="left", valign="middle",
                padding=(dp(10), dp(6)), color=(0.93, 0.95, 0.98, 1)
            )
            with card.canvas.before:
                Color(0.16, 0.20, 0.27, 1)
                card._background = Rectangle(pos=card.pos, size=card.size)
            card.bind(
                pos=lambda widget, value: setattr(widget._background, "pos", value),
                size=lambda widget, value: (
                    setattr(widget._background, "size", value),
                    setattr(widget, "text_size", (max(1, value[0] - dp(20)), None))
                )
            )
            self.forecast_details.add_widget(card)

        self.forecast_output.text = (
            "Forecast for " + loc["name"] +
            "  •  Source: Open-Meteo  •  Predictions may change"
        )

    def build_graphs(self):
        p = "Graphs"
        self.add_text(p, "WEATHER GRAPHS", dp(48), True)
        self.graph_metric = Spinner(
            text="Temperature",
            values=("Temperature", "Rainfall", "Humidity", "Pressure", "Wind"),
            size_hint_y=None, height=dp(62), font_size="21sp"
        )
        self.pages[p].add_widget(self.graph_metric)
        self.graph_period = Spinner(
            text="30 days",
            values=("24 hours", "7 days", "30 days", "12 months", "All records"),
            size_hint_y=None, height=dp(62), font_size="21sp"
        )
        self.pages[p].add_widget(self.graph_period)
        self.graph_location = Spinner(
            text="All locations",
            values=("All locations",) + tuple(x["name"] for x in self.locations),
            size_hint_y=None, height=dp(62), font_size="21sp"
        )
        self.pages[p].add_widget(self.graph_location)
        self.add_button(p, "Update graph", self.show_graph_values)
        self.graph_chart = WeatherChart(size_hint_y=None, height=dp(320))
        self.pages[p].add_widget(self.graph_chart)

        # A dedicated summary panel prevents multiline text from spilling
        # beyond its widget and colliding with chart axis labels.
        self.graph_summary = Label(
            text="Choose a measurement and period, then press Update graph.",
            size_hint_y=None, height=dp(148), font_size="18sp",
            color=(0.94, 0.96, 0.98, 1),
            halign="left", valign="top",
            padding=(dp(14), dp(12))
        )
        self.graph_summary.bind(
            size=lambda obj, size: setattr(
                obj, "text_size",
                (max(1, size[0] - dp(28)), max(1, size[1] - dp(24)))
            )
        )
        with self.graph_summary.canvas.before:
            Color(0.12, 0.16, 0.22, 1)
            self.graph_summary._background = Rectangle(
                pos=self.graph_summary.pos, size=self.graph_summary.size
            )
        self.graph_summary.bind(
            pos=lambda obj, value: setattr(obj._background, "pos", value),
            size=lambda obj, value: setattr(obj._background, "size", value)
        )
        self.pages[p].add_widget(self.graph_summary)
        self.show_graph_values()

    def show_graph_values(self):
        key_map = {
            "Temperature": ("temperature", "°C", False),
            "Rainfall": ("rainfall", "mm", True),
            "Humidity": ("humidity", "%", False),
            "Pressure": ("pressure", "hPa", False),
            "Wind": ("wind_speed", "km/h", False)
        }
        key, unit, is_bar = key_map[self.graph_metric.text]
        records = self.observations[:]
        selected = self.graph_location.text
        if selected != "All locations":
            loc = next((x for x in self.locations if x["name"] == selected), None)
            if loc:
                records = [r for r in records if r.get("location_id") == loc["id"]]
        records = sorted(records, key=lambda r: (r.get("date", ""), r.get("time", "")))
        period = self.graph_period.text
        now = datetime.now()
        if period == "24 hours":
            cutoff = now - timedelta(hours=24)
        elif period == "7 days":
            cutoff = now - timedelta(days=7)
        elif period == "30 days":
            cutoff = now - timedelta(days=30)
        elif period == "12 months":
            cutoff = now - timedelta(days=365)
        else:
            cutoff = None
        if cutoff:
            filtered = []
            for record in records:
                try:
                    stamp = datetime.fromisoformat(
                        record.get("recorded_at") or
                        f"{record.get('date')}T{record.get('time', '00:00:00')}"
                    )
                    if stamp.tzinfo:
                        stamp = stamp.replace(tzinfo=None)
                    if stamp >= cutoff:
                        filtered.append(record)
                except (TypeError, ValueError):
                    continue
            records = filtered

        pairs = [(r, r.get(key)) for r in records if r.get(key) is not None]
        pairs = pairs[-60:]
        values = []
        labels = []
        for record, raw_value in pairs:
            value = float(raw_value)
            if key == "temperature" and self.settings["unit"] == "F":
                value = value * 9 / 5 + 32
                unit = "°F"
            elif key == "temperature":
                unit = "°C"
            values.append(value)
            labels.append(record.get("date", "")[-5:])
        self.graph_chart.set_data(values, labels, "bar" if is_bar else "line")
        if values:
            self.graph_summary.text = (
                f"{len(values)} observations  |  {period}\n"
                f"Minimum: {min(values):.1f} {unit}   "
                f"Maximum: {max(values):.1f} {unit}\n"
                f"Average: {mean(values):.1f} {unit}   "
                f"Latest: {values[-1]:.1f} {unit}\n"
                f"From {labels[0]} to {labels[-1]} | "
                "up to 60 observations shown."
            )
        else:
            self.graph_summary.text = (
                f"No {self.graph_metric.text.lower()} observations found "
                f"for {period} and {selected.lower()}."
            )

    def build_statistics(self):
        p = "Statistics"
        self.add_text(p, "WEATHER STATISTICS", dp(44), True)
        self.stats_period = Spinner(
            text="All records",
            values=("7 days", "30 days", "90 days", "12 months", "All records"),
            size_hint_y=None, height=dp(58), font_size="20sp"
        )
        self.pages[p].add_widget(self.stats_period)
        self.stats_location = Spinner(
            text="All locations",
            values=("All locations",) + tuple(x["name"] for x in self.locations),
            size_hint_y=None, height=dp(58), font_size="20sp"
        )
        self.pages[p].add_widget(self.stats_location)
        self.add_button(p, "Calculate statistics", self.update_statistics)
        self.statistics_output = make_label("Select a period and calculate statistics.", dp(380), "20sp")
        self.pages[p].add_widget(self.statistics_output)
        self.update_statistics()

    def update_statistics(self):
        if not hasattr(self, "stats_period"):
            return
        records = self._report_records(self.stats_period.text, self.stats_location.text)
        summary = self._summarise_records(records)
        unit = self.settings.get("unit", "C")
        lines = [
            f"Observations: {summary['count']}",
            f"Period: {self.stats_period.text}",
            f"Location: {self.stats_location.text}",
            ""
        ]
        for key, label, suffix in (
            ("temperature", "Temperature", f"°{unit}"),
            ("humidity", "Humidity", "%"),
            ("pressure", "Pressure", " hPa"),
            ("wind_speed", "Wind speed", " km/h"),
            ("rainfall", "Rainfall", " mm")
        ):
            stats = summary[key]
            if stats["count"]:
                low, high, avg = stats["minimum"], stats["maximum"], stats["average"]
                if key == "temperature" and unit == "F":
                    low, high, avg = (v * 9 / 5 + 32 for v in (low, high, avg))
                total = f" | Total {stats['total']:.1f}{suffix}" if key == "rainfall" else ""
                lines.append(f"{label}: min {low:.1f}{suffix} | max {high:.1f}{suffix} | avg {avg:.1f}{suffix}{total}")
            else:
                lines.append(f"{label}: no data")
        self.statistics_output.text = "\n".join(lines)

    def build_history(self):
        p = "History"
        self.add_text(p, "OBSERVATION HISTORY", dp(44), True)
        if not self.observations:
            self.add_text(p, "No observations recorded yet.")
        for record in self.latest_records():
            name = next((x["name"] for x in self.locations
                         if x["id"] == record.get("location_id")), "Unknown")
            self.add_text(
                p,
                f"{record.get('date')} {record.get('time', '')} | {name}\n"
                f"{self.format_temp(record.get('temperature'))} | "
                f"{record.get('condition', 'N/A')} | "
                f"Humidity {record.get('humidity', 'N/A')}%",
                dp(68)
            )

    def _report_records(self, period, location_name="All locations"):
        records = list(self.observations)
        if location_name != "All locations":
            loc = next((x for x in self.locations if x.get("name") == location_name), None)
            if loc:
                records = [r for r in records if r.get("location_id") == loc.get("id")]
            else:
                records = []
        now = datetime.now()
        days = {"7 days": 7, "30 days": 30, "90 days": 90, "12 months": 365}.get(period)
        if days:
            cutoff = now - timedelta(days=days)
            filtered = []
            for record in records:
                try:
                    stamp = datetime.fromisoformat(
                        record.get("recorded_at") or
                        f"{record.get('date')}T{record.get('time', '00:00:00')}"
                    )
                    if stamp.tzinfo:
                        stamp = stamp.replace(tzinfo=None)
                    if stamp >= cutoff:
                        filtered.append(record)
                except (TypeError, ValueError):
                    continue
            records = filtered
        return sorted(records, key=lambda r: (r.get("date", ""), r.get("time", "")))

    def _summarise_records(self, records):
        result = {"count": len(records)}
        for key in ("temperature", "feels_like", "humidity", "pressure",
                    "wind_speed", "rainfall"):
            values = []
            for record in records:
                try:
                    value = record.get(key)
                    if value is not None:
                        values.append(float(value))
                except (TypeError, ValueError):
                    pass
            result[key] = {
                "count": len(values),
                "minimum": min(values) if values else None,
                "maximum": max(values) if values else None,
                "average": mean(values) if values else None,
                "total": sum(values) if values else None,
            }
        return result

    def build_reports(self):
        p = "Reports"
        self.add_text(p, "HISTORICAL REPORTS", dp(46), True)
        self.report_period = Spinner(
            text="30 days",
            values=("7 days", "30 days", "90 days", "12 months", "All records"),
            size_hint_y=None, height=dp(58), font_size="20sp"
        )
        self.pages[p].add_widget(self.report_period)
        self.report_location = Spinner(
            text="All locations",
            values=("All locations",) + tuple(x["name"] for x in self.locations),
            size_hint_y=None, height=dp(58), font_size="20sp"
        )
        self.pages[p].add_widget(self.report_location)
        self.add_button(p, "Generate report", self.generate_report)
        self.add_button(p, "Export report as HTML", self.export_html_report)
        self.report_output = make_label(
            "Choose a period and location, then generate a report.",
            dp(520), "19sp"
        )
        self.pages[p].add_widget(self.report_output)
        self.generate_report()

    def generate_report(self):
        if not hasattr(self, "report_period"):
            return
        records = self._report_records(self.report_period.text, self.report_location.text)
        summary = self._summarise_records(records)
        unit = self.settings.get("unit", "C")
        lines = [
            f"Period: {self.report_period.text}",
            f"Location: {self.report_location.text}",
            f"Observations: {summary['count']}",
            ""
        ]
        labels = [
            ("temperature", f"Temperature (°{unit})"),
            ("feels_like", f"Feels like (°{unit})"),
            ("humidity", "Humidity (%)"),
            ("pressure", "Pressure (hPa)"),
            ("wind_speed", "Wind speed (km/h)"),
            ("rainfall", "Rainfall (mm)")
        ]
        for key, label in labels:
            stats = summary[key]
            if stats["count"]:
                low, high, avg = stats["minimum"], stats["maximum"], stats["average"]
                if key in ("temperature", "feels_like") and unit == "F":
                    low, high, avg = (v * 9 / 5 + 32 for v in (low, high, avg))
                total_text = f" | Total: {stats['total']:.1f}" if key == "rainfall" else ""
                lines.append(
                    f"{label}: minimum {low:.1f}, maximum {high:.1f}, "
                    f"average {avg:.1f}{total_text}"
                )
            else:
                lines.append(f"{label}: no data")
        if records:
            lines.extend(["", f"First observation: {records[0].get('date', '')} "
                           f"{records[0].get('time', '')}",
                          f"Last observation: {records[-1].get('date', '')} "
                           f"{records[-1].get('time', '')}"])
        self.report_output.text = "\n".join(lines)
        self._last_report_records = records
        self._last_report_summary = summary

    def export_html_report(self):
        self.generate_report()
        records = getattr(self, "_last_report_records", [])
        summary = getattr(self, "_last_report_summary", {"count": 0})
        export_dir = DATA_DIR / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = export_dir / f"weather_report_{stamp}.html"
        unit = self.settings.get("unit", "C")
        rows = []
        for key, label in (
            ("temperature", f"Temperature (°{unit})"), ("humidity", "Humidity (%)"),
            ("pressure", "Pressure (hPa)"), ("wind_speed", "Wind (km/h)"),
            ("rainfall", "Rainfall (mm)")
        ):
            stats = summary[key]
            rows.append(
                f"<tr><th>{html.escape(label)}</th><td>{stats['minimum'] if stats['minimum'] is not None else 'N/A'}</td>"
                f"<td>{stats['maximum'] if stats['maximum'] is not None else 'N/A'}</td>"
                f"<td>{stats['average'] if stats['average'] is not None else 'N/A'}</td></tr>"
            )
        document = """<!doctype html><html><head><meta charset="utf-8">
<title>Weather report</title><style>
body{font:16px Arial,sans-serif;margin:2rem;color:#222}table{border-collapse:collapse;width:100%}
th,td{border:1px solid #bbb;padding:.6rem;text-align:left}th{background:#eee}
@media print{button{display:none}}</style></head><body>"""
        document += f"<h1>Weather Recording System report</h1><p>Period: {html.escape(self.report_period.text)}<br>Location: {html.escape(self.report_location.text)}<br>Observations: {summary['count']}</p>"
        document += "<table><tr><th>Measurement</th><th>Minimum</th><th>Maximum</th><th>Average</th></tr>"
        document += "".join(rows) + "</table><h2>Observation log</h2><table><tr><th>Date</th><th>Time</th><th>Temperature °C</th><th>Humidity</th><th>Rainfall mm</th><th>Condition</th></tr>"
        for r in records:
            cells = [r.get("date", ""), r.get("time", ""), r.get("temperature", ""),
                     r.get("humidity", ""), r.get("rainfall", ""), r.get("condition", "")]
            document += "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in cells) + "</tr>"
        document += "</table><p>Generated " + datetime.now().strftime("%Y-%m-%d %H:%M") + "</p></body></html>"
        path.write_text(document, encoding="utf-8")
        self.popup("Report exported", f"HTML report saved to:\n{path}\n\nOpen it in a browser and use Print to save as PDF.")

    def build_data_management(self):
        p = "Data"
        self.add_text(p, "DATA MANAGEMENT", dp(46), True)
        self.add_text(p, "Backups, CSV import and export", dp(38))
        self.add_button(p, "Create backup now", self.create_backup)
        if platform == "android":
            self.add_text(
                p,
                "Fire tablet storage is private to this app. Backups are kept "
                "inside the app's data folder. CSV import/export through the "
                "Android document picker is not included in this first tablet build.",
                dp(100)
            )
        else:
            self.add_button(p, "Export observations to CSV", self.export_csv_dialog)
            self.add_button(p, "Import observations from CSV", self.import_csv_dialog)
            self.add_text(p, "Backups are stored in data/backups. CSV exports are stored in data/exports.")
        self.backup_list = Spinner(
            text="Select a backup to restore",
            values=tuple(self._backup_files()),
            size_hint_y=None, height=dp(58), font_size="18sp"
        )
        self.pages[p].add_widget(self.backup_list)
        self.add_button(p, "Restore selected backup", self.restore_backup)

    def _backup_files(self):
        folder = DATA_DIR / "backups"
        if not folder.exists():
            return []
        return [x.name for x in sorted(folder.glob("weather_backup_*.zip"), reverse=True)]

    def create_backup(self, quiet=False):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        folder = DATA_DIR / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = folder / f"weather_backup_{stamp}.zip"
        try:
            # Save current in-memory state before making the archive.
            save_json(OBSERVATIONS_FILE, self.observations)
            save_json(LOCATIONS_FILE, self.locations)
            save_json(SETTINGS_FILE, self.settings)
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                for source in (OBSERVATIONS_FILE, LOCATIONS_FILE, SETTINGS_FILE):
                    archive.write(source, arcname=source.name)
            # Re-open and verify the finished archive before reporting success.
            with zipfile.ZipFile(path, "r") as check:
                expected = {OBSERVATIONS_FILE.name, LOCATIONS_FILE.name, SETTINGS_FILE.name}
                if set(check.namelist()) != expected or check.testzip() is not None:
                    raise ValueError("The backup archive did not pass verification.")
            if hasattr(self, "backup_list"):
                self.backup_list.values = tuple(self._backup_files())
                self.backup_list.text = path.name
            if not quiet:
                self.popup("Backup created", f"Backup saved:\n{path}")
            return path
        except Exception as exc:
            self.popup("Backup failed", str(exc))
            return None

    def export_csv_dialog(self):
        self._path_dialog("Export observations to CSV",
                          str(DATA_DIR / "exports" / "observations.csv"),
                          self._export_csv_path)

    def _export_csv_path(self, filename):
        path = Path(filename).expanduser()
        if path.suffix.lower() != ".csv":
            path = path.with_suffix(".csv")
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = sorted({key for record in self.observations for key in record.keys()})
        if not fields:
            fields = ["id", "location_id", "date", "time", "temperature"]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self.observations)
        self.popup("CSV exported", f"{len(self.observations)} observations exported to:\n{path}")

    def import_csv_dialog(self):
        self._path_dialog("Import observations from CSV", "", self._import_csv_path)

    def _import_csv_path(self, filename):
        path = Path(filename).expanduser()
        try:
            with path.open("r", newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                if not reader.fieldnames or not {"location_id", "date"}.issubset(reader.fieldnames):
                    raise ValueError("CSV must contain at least location_id and date columns.")
                imported = []
                next_id = max((r.get("id", 0) for r in self.observations
                               if isinstance(r.get("id"), int)), default=0) + 1
                numeric = {"temperature", "feels_like", "humidity", "pressure",
                           "wind_speed", "wind_direction", "rainfall", "cloud_cover", "uv_index"}
                for row in reader:
                    if not row.get("date"):
                        continue
                    record = dict(row)
                    try:
                        record["location_id"] = int(record["location_id"])
                    except (TypeError, ValueError):
                        raise ValueError(f"Invalid location_id in CSV row {reader.line_num}.")
                    for key in numeric:
                        value = record.get(key)
                        if value in (None, ""):
                            record[key] = None
                        else:
                            record[key] = float(value)
                    try:
                        record["id"] = int(record.get("id") or next_id)
                    except ValueError:
                        record["id"] = next_id
                    next_id = max(next_id, record["id"] + 1)
                    record.setdefault("time", "00:00:00")
                    imported.append(record)
            if not imported:
                raise ValueError("No valid observation rows were found.")
            existing_keys = {(r.get("location_id"), r.get("date"), r.get("time"),
                              r.get("source"), r.get("temperature"), r.get("rainfall"))
                             for r in self.observations}
            additions = [r for r in imported
                         if (r.get("location_id"), r.get("date"), r.get("time"),
                             r.get("source"), r.get("temperature"), r.get("rainfall"))
                         not in existing_keys]
            if not additions:
                self.popup("Import complete", "No new observations were added; these records may already exist.")
                return
            self.create_backup(quiet=True)
            self.observations.extend(additions)
            save_json(OBSERVATIONS_FILE, self.observations)
            self.refresh_all()
            self.popup("Import complete", f"Imported {len(additions)} new observations.\nSkipped {len(imported) - len(additions)} duplicates.")
        except (OSError, ValueError, csv.Error) as exc:
            self.popup("Import failed", str(exc))

    def _path_dialog(self, title, initial, callback):
        layout = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        entry = TextInput(text=initial, hint_text="Full file path", multiline=False,
                          size_hint_y=None, height=dp(58), font_size="18sp")
        layout.add_widget(make_label("Enter the full file path:", dp(40)))
        layout.add_widget(entry)
        buttons = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8))
        popup = Popup(title=title, content=layout, size_hint=(.94, .42))
        cancel = Button(text="Cancel", font_size="18sp")
        proceed = Button(text="Continue", font_size="18sp")
        buttons.add_widget(cancel)
        buttons.add_widget(proceed)
        layout.add_widget(buttons)
        cancel.bind(on_release=popup.dismiss)
        def run_callback(*_):
            value = entry.text.strip()
            if not value:
                self.popup("Path required", "Please enter a file path.")
                return
            popup.dismiss()
            callback(value)
        proceed.bind(on_release=run_callback)
        popup.open()

    def restore_backup(self):
        selected = getattr(self, "backup_list", None)
        if not selected or selected.text not in self._backup_files():
            self.popup("Select backup", "Choose a backup file first.")
            return
        path = DATA_DIR / "backups" / selected.text
        try:
            with zipfile.ZipFile(path, "r") as archive:
                allowed = {"observations.json", "locations.json", "settings.json"}
                listed = archive.namelist()
                names = set(listed)
                required = allowed
                if (len(listed) != len(names) or names != required or
                        any(Path(name).name != name for name in listed)):
                    raise ValueError("Backup is incomplete or contains unexpected/duplicate files.")
                bad_member = archive.testzip()
                if bad_member:
                    raise ValueError(f"Backup integrity check failed: {bad_member}")
                # Parse and validate every member before making any changes.
                restored = {}
                for name in sorted(names):
                    restored[name] = json.loads(archive.read(name).decode("utf-8"))
                # Keep a safety copy only after the selected archive is proven valid.
                if not self.create_backup(quiet=True):
                    raise ValueError("Could not create a safety backup before restore.")
                if "observations.json" in restored and not isinstance(restored["observations.json"], list):
                    raise ValueError("Backup observations data is invalid.")
                if "locations.json" in restored and not isinstance(restored["locations.json"], list):
                    raise ValueError("Backup locations data is invalid.")
                if "settings.json" in restored and not isinstance(restored["settings.json"], dict):
                    raise ValueError("Backup settings data is invalid.")
                for name, value in restored.items():
                    save_json(DATA_DIR / name, value)
            self.observations = load_json(OBSERVATIONS_FILE, [])
            self.locations = load_json(LOCATIONS_FILE, [])
            self.settings = load_json(SETTINGS_FILE, {"unit": "C"})
            if self.settings.get("unit") not in ("C", "F"):
                self.settings["unit"] = "C"
            self.refresh_all()
            self.popup("Restore complete", f"Data restored from:\n{path}")
        except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
            self.popup("Restore failed", str(exc))

    def build_astronomy(self):
        p = "Astronomy"
        self.add_text(p, "ASTRONOMY", dp(44), True)
        self.astronomy_location = self.add_spinner(p)
        self.add_button(p, "Retrieve sunrise, sunset, moonrise and moonset",
                        self.fetch_astronomy)
        self.add_text(p, "Moon phase calculations and rise/set times use the selected location.")

    def fetch_astronomy(self):
        loc = self.selected_location(self.astronomy_location)
        if not loc:
            self.popup("Location required", "Please add and select a location first.")
            return
        self.show_busy("Retrieving astronomical information...")
        self.run_in_background(self._astronomy_worker, loc)

    def _astronomy_worker(self, loc):
        try:
            params = {
                "latitude": loc["latitude"], "longitude": loc["longitude"],
                "daily": "sunrise,sunset,moonrise,moonset,moon_phase",
                "forecast_days": 1, "timezone": "auto"
            }
            data = api_json("https://api.open-meteo.com/v1/forecast?" +
                            urllib.parse.urlencode(params))
            Clock.schedule_once(
                lambda dt, result=data, location=loc:
                    self._display_astronomy(result, location), 0
            )
        except Exception as exc:
            message = str(exc)
            Clock.schedule_once(
                lambda dt, msg=message: (self.close_busy(),
                    self.popup("Astronomy unavailable", msg)), 0
            )

    def _display_astronomy(self, data, loc):
        self.close_busy()
        daily = data.get("daily", {})
        lines = [f"Date: {daily.get('time', [date.today().isoformat()])[0]}"]
        for key in ("sunrise", "sunset", "moonrise", "moonset", "moon_phase"):
            values = daily.get(key, [])
            lines.append(
                f"{key.replace('_', ' ').title()}: "
                f"{values[0] if values else 'Unavailable'}"
            )
        self.popup(f"Astronomy - {loc['name']}", "\n".join(lines))

    def build_warnings(self):
        p = "Warnings"
        self.add_text(p, "SEVERE WEATHER WARNINGS", dp(44), True)
        self.warning_location = self.add_spinner(p)
        self.add_button(p, "Check tornado and hurricane alerts", self.fetch_warnings)
        self.add_text(
            p,
            "Warning coverage depends on official feeds. This feature is "
            "supplementary and is not an emergency warning service."
        )

    def fetch_warnings(self):
        loc = self.selected_location(self.warning_location)
        if not loc:
            self.popup("Location required", "Please add and select a location first.")
            return
        self.show_busy("Checking available weather alerts...")
        self.run_in_background(self._warnings_worker, loc)

    def _warnings_worker(self, loc):
        try:
            query = urllib.parse.urlencode({
                "lat": loc["latitude"], "lon": loc["longitude"]
            })
            data = api_json(
                "https://vigie.auxfilsdesidees.fr/v1/vigilances?" + query, 25
            )
            alerts = data.get("vigilances", [])
            if isinstance(alerts, dict):
                alerts = alerts.get("features", [])
            terms = (
                "tornado", "hurricane", "typhoon", "tropical cyclone",
                "tropical storm", "cyclone"
            )
            found = []
            for item in alerts if isinstance(alerts, list) else []:
                prop = item.get("properties", item)
                text = " ".join(
                    str(prop.get(k, "")) for k in
                    ("event", "title", "headline", "description")
                ).lower()
                if any(term in text for term in terms):
                    found.append(
                        prop.get("event") or prop.get("title") or text[:160]
                    )
            message = "\n".join(found) if found else (
                "No matching alerts returned. This does not prove that no danger exists."
            )
            Clock.schedule_once(
                lambda dt, msg=message: (self.close_busy(),
                    self.popup("Weather alerts", msg)), 0
            )
        except Exception as exc:
            message = str(exc)
            Clock.schedule_once(
                lambda dt, msg=message: (self.close_busy(),
                    self.popup("Alert check failed", msg)), 0
            )

    def build_settings(self):
        p = "Settings"
        self.add_text(p, "SETTINGS", dp(44), True)
        self.add_text(p, f"Temperature unit: {self.settings['unit']}")
        self.add_button(p, "Use Celsius", lambda: self.set_unit("C"))
        self.add_button(p, "Use Fahrenheit", lambda: self.set_unit("F"))
        self.add_button(p, "Save data now", self.save_all)
        self.add_text(p, f"Data folder: {DATA_DIR}")

    def set_unit(self, unit):
        self.settings["unit"] = unit
        save_json(SETTINGS_FILE, self.settings)
        self.refresh_all()

    def save_all(self):
        save_json(OBSERVATIONS_FILE, self.observations)
        save_json(LOCATIONS_FILE, self.locations)
        save_json(SETTINGS_FILE, self.settings)
        self.popup("Saved", "Weather data and settings have been saved.")

    def search_location_dialog(self):
        """Find locations with Open-Meteo geocoding; save only a chosen result."""
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        content.add_widget(make_label(
            "Enter a town, city or postcode. Choose a result to save it.",
            dp(58), "18sp"
        ))
        query = TextInput(
            hint_text="Town, city or postcode", multiline=False,
            size_hint_y=None, height=dp(58), font_size="21sp"
        )
        content.add_widget(query)
        actions = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        search_button = Button(text="Search", font_size="20sp")
        cancel_button = Button(text="Cancel", font_size="20sp")
        actions.add_widget(search_button)
        actions.add_widget(cancel_button)
        content.add_widget(actions)
        popup = Popup(title="Find a location", content=content, size_hint=(.9, .42))

        def search(*_):
            term = query.text.strip()
            if len(term) < 2:
                self.popup("Search required", "Enter at least two characters.")
                return
            popup.dismiss()
            self.show_busy("Searching Open-Meteo locations...")
            self.run_in_background(self._location_search_worker, term)

        search_button.bind(on_release=search)
        cancel_button.bind(on_release=popup.dismiss)
        query.bind(on_text_validate=search)
        popup.open()
        query.focus = True

    def _location_search_worker(self, term):
        try:
            params = urllib.parse.urlencode({
                "name": term, "count": 10, "language": "en", "format": "json"
            })
            data = api_json(
                "https://geocoding-api.open-meteo.com/v1/search?" + params,
                timeout=20
            )
            results = data.get("results") or []
            Clock.schedule_once(
                lambda dt, found=results: self._finish_location_search(found), 0
            )
        except Exception as exc:
            message = str(exc)
            Clock.schedule_once(
                lambda dt, error=message: self._location_search_error(error), 0
            )

    def _location_search_error(self, message):
        self.close_busy()
        self.popup("Location search failed", message)

    def _finish_location_search(self, results):
        self.close_busy()
        if not results:
            self.popup("No locations found", "Try another town, city or postcode.")
            return

        content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        content.add_widget(make_label(
            "Select the correct match. It will then be added to your saved locations.",
            dp(58), "18sp"
        ))
        scroll = ScrollView()
        listing = GridLayout(cols=1, spacing=dp(7), size_hint_y=None)
        listing.bind(minimum_height=listing.setter("height"))
        scroll.add_widget(listing)
        content.add_widget(scroll)
        results_popup = Popup(
            title="Location search results", content=content,
            size_hint=(.92, .82)
        )

        for result in results:
            name = str(result.get("name") or "Unknown location")
            region = result.get("admin1") or result.get("admin2") or ""
            country = result.get("country") or ""
            label = ", ".join(part for part in (name, region, country) if part)
            button = Button(
                text=label, size_hint_y=None, height=dp(62), font_size="18sp"
            )

            def select_result(_button, selected=result):
                try:
                    latitude = float(selected["latitude"])
                    longitude = float(selected["longitude"])
                    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                        raise ValueError("The service returned invalid coordinates.")
                except (KeyError, TypeError, ValueError) as exc:
                    self.popup("Invalid search result", str(exc))
                    return

                display_name = str(selected.get("name") or "Unknown location")
                if selected.get("admin1"):
                    display_name += ", " + str(selected["admin1"])
                if selected.get("country"):
                    display_name += ", " + str(selected["country"])

                duplicate = next((loc for loc in self.locations if
                    (loc.get("latitude") is not None and loc.get("longitude") is not None
                     and abs(float(loc["latitude"]) - latitude) < 0.0001
                     and abs(float(loc["longitude"]) - longitude) < 0.0001)
                    or loc.get("name", "").casefold() == display_name.casefold()), None)
                if duplicate:
                    results_popup.dismiss()
                    self.popup("Already saved", f"{duplicate.get('name', display_name)} is already in your locations.")
                    return

                new_id = max((int(loc.get("id", 0)) for loc in self.locations), default=0) + 1
                self.locations.append({
                    "id": new_id, "name": display_name,
                    "latitude": latitude, "longitude": longitude
                })
                save_json(LOCATIONS_FILE, self.locations)
                results_popup.dismiss()
                self.refresh_all()
                self.popup("Location added", f"{display_name} has been saved and is now available in the location lists.")

            button.bind(on_release=select_result)
            listing.add_widget(button)

        close = Button(text="Cancel", size_hint_y=None, height=dp(54), font_size="19sp")
        close.bind(on_release=results_popup.dismiss)
        content.add_widget(close)
        results_popup.open()

    def add_location_dialog(self):
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        name = TextInput(hint_text="Location name", multiline=False, size_hint_y=None, height=dp(58), font_size="20sp")
        lat = TextInput(hint_text="Latitude", multiline=False, input_filter="float",
                        size_hint_y=None, height=dp(58), font_size="20sp")
        lon = TextInput(hint_text="Longitude", multiline=False, input_filter="float",
                        size_hint_y=None, height=dp(58), font_size="20sp")
        layout.add_widget(name); layout.add_widget(lat); layout.add_widget(lon)
        save = Button(text="Save location", size_hint_y=None, height=dp(54), font_size="21sp")
        layout.add_widget(save)
        popup = Popup(title="Add location", content=layout, size_hint=(.9, .65))
        def commit(*_):
            try:
                latitude, longitude = float(lat.text), float(lon.text)
                if not name.text.strip() or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                    raise ValueError("Enter a name and valid coordinates.")
                new_id = max((x.get("id", 0) for x in self.locations), default=0) + 1
                self.locations.append({"id": new_id, "name": name.text.strip(),
                                       "latitude": latitude, "longitude": longitude})
                save_json(LOCATIONS_FILE, self.locations)
                popup.dismiss()
                self.refresh_all()
            except ValueError as exc:
                self.popup("Invalid location", exc)
        save.bind(on_release=commit)
        popup.open()

    def manual_record_dialog(self):
        loc = self.selected_location(self.weather_location)
        if not loc:
            self.popup("Location required", "Select a location in the Weather tab first.")
            return
        layout = GridLayout(cols=2, spacing=dp(6), padding=dp(10), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))
        fields = {}
        for key, hint in (
            ("temperature", "Temperature (current unit)"),
            ("humidity", "Humidity %"), ("pressure", "Pressure hPa"),
            ("wind_speed", "Wind speed km/h"), ("rainfall", "Rainfall mm"),
            ("condition", "Weather condition")
        ):
            layout.add_widget(make_label(hint, dp(42)))
            entry = TextInput(multiline=False, size_hint_y=None, height=dp(58), font_size="20sp")
            fields[key] = entry
            layout.add_widget(entry)
        save = Button(text="Save observation", size_hint_y=None, height=dp(54), font_size="21sp")
        layout.add_widget(save)
        popup = Popup(title="Manual weather observation", content=layout,
                      size_hint=(.94, .85), auto_dismiss=True)
        def commit(*_):
            try:
                def number(key):
                    value = fields[key].text.strip()
                    if not value:
                        return None
                    result = float(value)
                    if key == "temperature" and self.settings["unit"] == "F":
                        result = (result - 32) * 5 / 9
                    return result
                now = datetime.now()
                record = {
                    "id": max((r.get("id", 0) for r in self.observations), default=0) + 1,
                    "location_id": loc["id"], "date": now.date().isoformat(),
                    "time": now.strftime("%H:%M:%S"),
                    "recorded_at": now.astimezone().isoformat(timespec="seconds"),
                    "temperature": number("temperature"), "humidity": number("humidity"),
                    "pressure": number("pressure"), "wind_speed": number("wind_speed"),
                    "rainfall": number("rainfall"),
                    "condition": fields["condition"].text.strip() or "Not specified",
                    "source": "Manual"
                }
                self.observations.append(record)
                save_json(OBSERVATIONS_FILE, self.observations)
                popup.dismiss()
                self.refresh_all()
            except ValueError:
                self.popup("Invalid value", "Please enter numbers in the measurement fields.")
        save.bind(on_release=commit)
        popup.open()

    def on_stop(self):
        try:
            save_json(OBSERVATIONS_FILE, self.observations)
            save_json(LOCATIONS_FILE, self.locations)
            save_json(SETTINGS_FILE, self.settings)
        except OSError:
            logging.exception("Weather data could not be saved during shutdown")


if __name__ == "__main__":
    WeatherGUI().run()
