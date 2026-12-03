## 0. Gate

- [x] 0.1 Confirm `diagnostics-logging` is archived and the user's interface authorization is recorded in `proposal.md`. Verify: `openspec list --specs` shows `diagnostic-logging`, and the proposal's authorization line is filled in.

## 1. Browser error intake

- [x] 1.1 Add `POST /api/log/client` to `app/eval_coach/server.py` (token, 4 KB limit, allow-listed fields, rate limit, drop record) writing through `diaglog` with `source=browser`. Add tests for missing token, oversized body, burst and injection. Verify: `python -m unittest discover -s tests -p "test_http.py"`.
- [x] 1.2 Call the intake from `reportError` and the `unhandledrejection` listener in `app/eval_coach/web/js/app.js` without changing what the page shows. Verify: `node tests/frontend/.tmp/node_modules/@playwright/test/cli.js test --config tests/frontend/playwright.config.js` (ui spec).

## 2. Bundle

- [x] 2.1 Create `app/eval_coach/diagbundle.py` (allow-list, `environment.json`, `steps-summary.json` from ids and statuses, `MANIFEST.txt`, never overwrite an existing zip). Tests: contents, manifest, sentinel (no participant text, key or token in the zip). Verify: `python -m unittest discover -s tests -p "test_diagbundle.py"`.
- [x] 2.2 Add `GET /api/diagnostics/preview`, `POST /api/diagnostics/export`, `POST /api/diagnostics/open` (open via `hostos.py`) and the log-detail preference. Tests for each, including cancel leaving no file. Verify: `python -m unittest discover -s tests -p "test_http.py"`.
- [x] 2.3 Add `--diagnostics` to `app/eval_coach/__main__.py`. Test with an empty home. Verify: `python -m unittest discover -s tests -p "test_diagbundle.py"`.

## 3. Settings Help section

- [x] 3.1 Add the words to `app/eval_coach/content/settings.json` and the Help section, preview dialog and detail toggle to `web/`, reusing existing components. Add interface tests. Verify: `node tests/frontend/.tmp/node_modules/@playwright/test/cli.js test --config tests/frontend/playwright.config.js` and `python -m unittest discover -s tests -p "test_participant_vocabulary.py"`.

## 4. Docs and wrap-up

- [x] 4.1 Update `docs/SPEC.md` (route, bundle contents and exclusions, Help section, no automatic send). Verify: `python -m unittest discover -s tests -p "test_participant_vocabulary.py"`.
- [x] 4.2 Build check. Verify: `python tools\build_pyz.py --smoke`. Full suites run once at archive; record with `python tools\verify_receipt.py check --change diagnostics-support-bundle --require backend --require backend-embedded --require interface --require build`.
