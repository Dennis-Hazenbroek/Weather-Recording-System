[app]

# Weather Recording System - Amazon Fire HD 8 (10th generation) test build
# Build from this directory with: buildozer android debug

title = Weather Recording System
package.name = weatherrecording
package.domain = com.dennishazenbroek
source.dir = .
source.exclude_dirs = data,bin,tests,docs,demo_data,.venv,.git,.buildozer
source.include_exts = py,png,jpg,kv,atlas,json,txt
version = 1.1.1
requirements = python3,kivy,certifi
orientation = all
fullscreen = 0

# Network access is required for weather, forecast, astronomy and location APIs.
android.permissions = INTERNET
android.api = 35
android.skip_update = True
android.minapi = 28
android.ndk = 25b
android.ndk_api = 28
android.archs = armeabi-v7a
android.private_storage = True
android.allow_backup = True
android.accept_sdk_license = False
android.enable_androidx = True
p4a.branch = master

# Keep app source and build files out of the packaged app where possible.

[buildozer]
log_level = 2
warn_on_root = 1
