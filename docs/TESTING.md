# Verification

## Device tests reported by Dennis (1 January 2027)
- Debug APK v1.1.1 produced (20 MB on the build host).
- Application installed and running on the Fire HD 8.
- Automatic location search succeeded after the TLS fix.
- Manual coordinate entry succeeded.

The developer also reported the application works overall. The individual items below have not been separately recorded with explicit results.

## Recheck before tagging a stable release
- [ ] Current weather and forecast retrieval (7 and 14 days).
- [ ] Automatic location search and manual entry; selection and duplicate handling.
- [ ] Save a manual reading; restart and confirm persistence.
- [ ] History, charts, statistics and Celsius/Fahrenheit display.
- [ ] Reports, local backups and restore using disposable data.
- [ ] Desktop CSV import/export (not exposed on Android).
- [ ] Astronomy and warning lookup, including clear failure for unavailable services.
- [ ] Portrait and landscape, keyboard and long error text wrapping.
- [ ] Verify upgrade preserves existing data.
- [ ] Compare this reconstructed source/spec with the exact successful local build and record APK SHA-256; attach only that verified binary if releasing it.

## Automated source tests

```sh
python3 -m unittest discover -s tests -v
```

Tests execute selected actual source functions via AST extraction, not a replacement implementation. They avoid needing a graphical display or contacting live APIs. TLS tests use a mocked HTTPS response; the actual SSL context verifies certificates. They do not validate the APK, UI rendering, or live API response schemas.
