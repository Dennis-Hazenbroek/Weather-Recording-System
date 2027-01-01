# Changelog

## 1.1.1 — 2027-01-01

### Fixed
- Android HTTPS requests use the packaged Certifi CA bundle while retaining hostname and certificate verification.
- Error popups wrap text within the label on tablet screens.

### Build
- Add the Certifi dependency.
- Set Android minimum and NDK API to 28; target API 35 and armeabi-v7a.
- Keep the existing application ID for in-place updates using the same signing key.
- Document use of stable SDK build-tools 35.0.0 and the manual SDK update workaround.

### Verification
- Developer reported successful debug APK compilation, wireless update, automatic location search and manual location entry on Fire HD 8.
- Source release reconstructed from the original project and the exact recorded Python patch. The locally built binary and final local spec have not been independently compared or rebuilt here.

## 1.1.0 — 2026-12-31

- Initial working Fire HD 8 debug APK.
- Android-private writable storage, tablet keyboard handling, and desktop-compatible data format.
- Known Android HTTPS certificate verification issue addressed in 1.1.1.
