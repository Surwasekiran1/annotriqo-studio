# Verification

## Verified independent-engine build

[Main-branch GitHub Actions run 52731776424](https://github.com/Surwasekiran1/annotriqo-studio/actions/runs/52731776424), December 30, 2026, commit [`f4f1eb8`](https://github.com/Surwasekiran1/annotriqo-studio/commit/f4f1eb84a16fc817325b3f3f8c45410d127262fe): all three jobs passed.

| Job | Result |
| --- | --- |
| Windows | Django system check, migration check, 20 Django tests, JavaScript syntax check and 4 native engine tests passed |
| Ubuntu | Same automated checks passed |
| Chromium (Linux) | End-to-end browser smoke passed |

The browser test covers sign-in, project/member/task creation, uploads of four media types, five image label types, box movement and resizing, undo/redo, filtering, zoom, theme persistence, job navigation, audio interval, point selection, video track, save/reload and separate reviewer approval.

![Actual Daybreak browser-test screenshot, synthetic image](images/native-workbench.png)

The screenshot is from this run's `native-workbench` artifact. All images and accounts used in the test are synthetic. No private or external client dataset is used.

## Reproduce the checks

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
node --check labels/static/labels/editor.js
node --test scripts/engine.test.js
```

The Django tests cover role isolation, workflows, CSRF, revision conflicts, protected ranged media, image/point cloud upload, geometry validation, COCO/YOLO/VOC/native round trips, safe archive inputs, the AI contract and mocked S3 transfer.

## Browser smoke

With FFmpeg on PATH:

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_smoke.py
```

On Linux, use `python -m playwright install --with-deps chromium` if system browser dependencies are missing. The script starts an isolated temporary database and development server, creates its own test-only accounts and media fixtures, and removes its temporary workspace afterward.

## Limits of verification

The Windows CI checks do not certify the user's own Windows installation or the batch launchers themselves. Docker runtime, live cloud storage, production load/concurrency, security review and full external dataset certification remain unverified.
