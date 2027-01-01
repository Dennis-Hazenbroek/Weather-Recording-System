# Installation and build guide

## Desktop

On Linux Mint 22.2:

```sh
sudo apt install python3 python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

If desktop graphics or input dependencies are missing, see Kivy's official installation guide: https://kivy.org/doc/stable/gettingstarted/installation.html . Avoid installing packages globally with sudo pip.

## Android build

The successful build host used Linux Mint 22.2 (Ubuntu 24.04 base), x86_64, Python 3.12.3, OpenJDK 17, Buildozer 1.6.0, Cython 0.29.34, Rust/Cargo, Android platform 35, stable build-tools 35.0.0 and NDK r25b. The prior project used the p4a master branch, which is mutable; its exact tested commit and final dependency versions were not captured. This is a reconstruction, not a byte-for-byte reproducible build.

### 1. Prepare the host

Follow the Ubuntu 24.04 instructions at https://buildozer.readthedocs.io/en/latest/installation/ for required packages, Java and Rust. Check `java -version`, `javac -version`, `rustc --version` and `cargo --version`. Use Java 17.

```sh
python3 -m venv ~/buildozer-env
source ~/buildozer-env/bin/activate
python -m pip install -r requirements-build.txt
buildozer --version
cython --version
```

### 2. Prepare the SDK before compiling

The supplied spec includes `android.skip_update = True` to avoid the preview build-tools selection that previously failed. For a new machine, install the official Android SDK command-line tools first following https://developer.android.com/tools/sdkmanager . Set up the SDK under Buildozer's default directory or set `android.sdk_path` in the spec to your actual SDK root.

Example for the default SDK directory, with modern command-line tools installed there:

```sh
SDK="$HOME/.buildozer/android/platform/android-sdk"
SDKMANAGER="$SDK/cmdline-tools/latest/bin/sdkmanager"
# On older Buildozer installations, use $SDK/tools/bin/sdkmanager instead.
"$SDKMANAGER" --sdk_root="$SDK" --licenses
"$SDKMANAGER" --sdk_root="$SDK" --channel=0 "platform-tools" "platforms;android-35" "build-tools;35.0.0"
ls "$SDK/build-tools" "$SDK/platforms"
```

Review/accept licenses interactively. Leave minimum and NDK API at **28** and the ABI at **armeabi-v7a** for the tested tablet. The NDK is configured as r25b; ensure that exact NDK is available to Buildozer. The first build may download additional components and can take hours; retain the existing cache for updates.

### 3. Build

From the project directory with the build environment active:

```sh
buildozer android debug
ls -lh bin/
```

The tested output filename was `weatherrecording-1.1.1-armeabi-v7a-debug.apk`. Build logs can include environment variables; use a clean environment and redact all secrets and personal information before sharing logs. Do not publish signing keys, real weather records, or build caches.

### 4. Install on the tablet

USB/ADB is optional. For wireless installation on a trusted private LAN, copy only the APK you intend to transfer into a temporary directory, serve it using `python3 -m http.server 8000 --bind YOUR_LAPTOP_LAN_IP` from that directory (replace the placeholder IP), and navigate to the laptop IP and port in the tablet browser. Download and install the APK, allowing installation from that browser if prompted. Stop the HTTP server with Ctrl+C and revoke that permission afterward. Do not expose the server to the internet.

For updates, keep the application ID and original signing key. A debug build from another machine may be signed differently and may not update an existing installation. Never uninstall a working app without first safeguarding data. Debug APKs are suitable for testing, not store distribution.

## Troubleshooting

- Preview build-tools unavailable: manually install only stable 35.0.0 and retain the skip-update setting.
- Python compilation errors involving `preadv`/`pwritev`: ensure both minimum API and NDK API are 28.
- Certificate verification failures: confirm the version includes Certifi and uses the Android CA bundle. Verify device time and connectivity. Never disable TLS verification.
- USB charging without device detection: use wireless transfer on a trusted network.
