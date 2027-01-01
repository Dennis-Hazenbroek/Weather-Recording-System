# Weather Recording System

**v1.1.1 | Python · Kivy · Linux desktop · Android / Amazon Fire HD 8**

A personal weather observation and reporting application by Dennis Hazenbroek. It records weather by location, retrieves forecasts, and presents historical measurements as graphs and statistics. The first working Fire HD 8 APK was produced on 31 December 2026; the HTTPS fix was tested on 1 January 2027.

## Features
- Automatic town/city lookup with Open-Meteo geocoding and manual coordinate entry.
- Current weather retrieval and local observation history.
- Forecasts, charts, statistics, manual observations, Celsius/Fahrenheit display.
- Local JSON records, backups, HTML reports; desktop CSV import/export.
- Astronomy and supplementary weather-alert lookups, dependent on external API coverage and availability.

## Desktop quick start (Linux Mint / Ubuntu)

Install Python 3 and venv support (for example, `sudo apt install python3 python3-venv`), then:

```sh
chmod +x install.sh main.py
./install.sh
.venv/bin/python main.py
```

The installer uses a project-local virtual environment and does not change existing weather data. See [installation guide](docs/INSTALLATION.md) for manual setup and Android build instructions.

## Android / Fire HD 8

The tested configuration is Android API 28 minimum, API 35 target, 32-bit ARM (`armeabi-v7a`). The APK was built with Buildozer on Linux Mint 22.2 and installed on a 10th-generation Fire HD 8. This repository contains source, not the tested APK. It is not a signed store release.

Build and install using [the Android guide](docs/INSTALLATION.md#android-build). Keep the same app ID and signing key to update an existing installation without uninstalling it.

## Data and privacy

Desktop records are stored in `data/`; Android uses app-private storage. A new install starts with no locations. Saved coordinates and observations are not published. Weather, location search, forecast and astronomy requests contact Open-Meteo; alert requests contact the configured third-party vigilance endpoint. Queries transmit searched place names or selected coordinates. Internet access is needed for these lookups; manual entry and stored history can work offline. No API credentials are hardcoded or required by the existing app.

Synthetic sample records are available in [demo_data](demo_data/README.md) and are not loaded by default.

## Limitations
- Weather alerts are supplementary, not an emergency notification service. Check official local weather services for safety decisions; missing alerts do not mean conditions are safe.
- Astronomy and alert API availability/coverage are not established for all locations.
- Android document-picker CSV import/export is not implemented; exports and backups reside in private app storage. Do not uninstall or clear storage unless you can recover important data.
- No claim of compatibility with every Android device or OS. No Google Play/Appstore release.
- The public source was reconstructed using the developer-tested patch; the binary has not been independently reproduced. See [verification notes](docs/TESTING.md) and [security review](docs/SECURITY_REVIEW.md).

## Dependencies and data sources
- Python 3, Kivy, Certifi; for Android, Buildozer and Python for Android.
- [Open-Meteo](https://open-meteo.com/) and its geocoding service. Check provider attribution, terms and applicable usage limits before redistributing data or using commercially.
- [Buildozer documentation](https://buildozer.readthedocs.io/en/latest/installation/).
- [Release history](CHANGELOG.md).

## Maintainer
Dennis Hazenbroek — [portfolio](https://dennishazenbroek.com/) · [GitHub](https://github.com/Dennis-Hazenbroek)

Source distribution license is pending the owner's approval. No open-source license has been assigned yet.
