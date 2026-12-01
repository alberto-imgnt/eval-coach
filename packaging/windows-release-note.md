# eval-coach for Windows: release note

Fill in the bracketed values when a release is packaged. Packaging a release needs the user's go-ahead.

## What to download

- **`eval-coach.exe`** is the primary download. Double-click it. It needs nothing installed and no administrator rights.
- **`eval-coach.cmd`** is the fallback. It does the same. Use it if Windows or security software blocks the `.exe`.

SHA-256 of `eval-coach.exe`: `[paste the 64-character value from: certutil -hashfile eval-coach.exe SHA256]`

Compare it with the file you downloaded before you run it.

## What it does

It looks for Python 3.9 or later. If none works, it asks first, then installs a private copy of Python that only eval-coach uses, after checking the download against a fixed fingerprint. It then starts eval-coach and opens it in your browser. It changes no settings, no PATH and no registry.

## Before publishing each version (free steps)

1. Build with `python tools\build_pyz.py --require-exe`, then run the smoke check (`--smoke`).
2. Upload `dist\eval-coach.exe` to VirusTotal and keep the report link. A few engines may still flag an unsigned file; note which ones.
3. For any antivirus detection, submit the file as a false positive through the Microsoft Defender file submission portal, and to the other vendor when one is named.
4. Publish the SHA-256 value above next to the download.
5. Share the file from a place that adds no Mark of the Web: a network share or drive we control. A file saved from a browser, email, SharePoint or Teams gets the mark.

## Known limits (not fixed by this release)

- The file is unsigned, so every new version starts with no SmartScreen reputation. A Defender submission clears antivirus detections, not the "unknown app" prompt.
- A file from a browser, email, SharePoint or Teams may show "Windows protected your PC". Choose "More info", then "Run anyway".
- Windows 11 Smart App Control may block an unsigned file outright. Use `eval-coach.cmd` or install Python from the company's software portal in that case.
- Only a code signature or a Microsoft Store package removes these prompts. If signing becomes acceptable later, the build can take a certificate as a setting.
