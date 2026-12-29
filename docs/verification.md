# Verification
- Django system checks and migration generation.
- 20 Django tests covering role isolation, workflows, CSRF, revision conflicts, protected ranged media, image/point cloud upload, geometry validation, COCO/YOLO/VOC/native round trips, safe archive inputs, AI contract and mocked S3 transfer.
- The fixtures are synthetic, not private datasets. No claim of full external dataset certification.
- Windows/Linux CI is configured. Runtime on the user's Windows PC, Docker, live cloud storage, load tests, and production security review are not yet verified.

## Browser smoke

Run `python -m pip install -r requirements.txt playwright`, `python -m playwright install chromium`, then `python scripts/browser_smoke.py` with FFmpeg on PATH. It starts a temporary isolated DB and development server, creates synthetic fixtures and test-only accounts, exercises all four media editors, save/reload and review, then removes the temporary workspace. The cloud machine's Chromium executable was unavailable and the browser download was denied, so that run did not reach the application. A Linux browser job is configured in CI for an actual browser check.
