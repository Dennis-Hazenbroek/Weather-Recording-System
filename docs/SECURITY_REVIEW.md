# Source security and privacy review — v1.1.1

Scope: reconstructed source, build configuration and release contents. This is not a penetration test or an audit of the user's locally compiled APK.

## Findings
- HTTPS uses Python's verified default SSL context; the Android branch supplies Certifi's trusted CA bundle. Hostname validation remains enabled. No bypass or unverified SSL context was introduced.
- API requests send location search strings or coordinates to public services. No SMTP settings, passwords, access tokens or API keys are used.
- Runtime data and generated reports, logs, SDK/build artifacts and signing materials are excluded by Git ignore rules and excluded from the release ZIP.
- JSON writes use a temporary file and atomic replacement; corrupt JSON is not silently replaced. Android runtime storage is app-private. Android backup is enabled in the original configuration, so private data is not equivalent to encrypted storage or guaranteed exclusion from OS backup.
- Restore accepts only the expected three JSON archive member names and checks integrity, preventing arbitrary archive-path extraction. Existing limitations: no per-member size limit, limited validation of individual record fields, no multi-file atomic transaction. Only restore trusted self-created backups.
- HTML reports escape user-controlled text. Existing desktop CSV exports do not neutralise spreadsheet formulas in imported/free-text cells; open untrusted CSV as text and review input. This is a follow-up hardening item rather than a change to the tested release.
- Desktop dependencies and the p4a master branch are not fully pinned. For reproducibility record exact dependency versions, p4a commit, SDK/NDK and APK SHA-256 from the successful host. Never share its debug keystore.
- External warning feed coverage and astronomy fields have not been validated; never rely on this application for emergency safety decisions.
- No source license was chosen without the maintainer's permission.

Functional changes are limited to the exact developer-tested TLS and popup patch; documents and build packaging do not alter feature code. Future fixes to the above limitations should be versioned and regression tested rather than merged silently into this tested candidate.
