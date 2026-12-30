# Annotriqo Studio
A private, self-hosted computer vision and multimodal AI dataset annotation workspace.

**Two local editions:** 
- **CVAT Community edition (recommended for CVAT-style work):** genuine CVAT Community v2.87.0 backend and UI with Annotriqo branding, Lagoon/Glacier/Plum themes, native job workspaces, dataset formats and collaboration. [Installation and workflows](community/README.md). Windows: Docker Desktop + Git + Python 3.12, then `setup-community.bat`, `create-community-admin.bat`, open http://localhost:8080.
- **Lightweight edition (original v0.1.0):** the existing Python/Django application at port 8000 remains available, with its original database unchanged. The instructions and limitations below apply to the lightweight edition only.

The Community edition is not a migration of your existing lightweight database or a copy of CVAT's hosted/enterprise offering. Read the [CVAT MIT notice](community/CVAT-LICENSE.txt) and verify your environment before use.

For the lightweight edition, the project was renamed to Annotriqo Studio; the existing `VISIONLABEL_*` configuration variables, `visionlabel/1` exchange schema and database filename are retained for backward compatibility. No paid service, external AI API or cloud account is needed for the core workflow. Runs on your own machine. It is not yet a production-scale replacement for CVAT or Label Studio.

## Lightweight quick start (Windows 10/11)
1. Download/clone the repository and extract it. Install 64-bit Python 3.12 with the Python launcher.
2. Double-click `setup.bat` (installs dependencies and creates the local database).
3. Double-click `create-admin.bat` and choose your own username/password. There is **no hard-coded admin password**.
4. Double-click `start.bat` and visit http://127.0.0.1:8000.
5. Sign in. Create a project with one class per line, create a task, upload files and open an annotation job.
6. In Admin (/admin/), create individual users with passwords. Add their exact usernames to a project as annotators, reviewers or managers. Assign jobs in the editor.

First setup requires internet for Python packages; ordinary local use works offline. Keep the server running while using it. Your data is stored under `data/` (ignored by Git).

## Linux/macOS
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Optional local Docker evaluation: `docker compose up --build -d`, then `docker compose exec visionlabel python manage.py createsuperuser`. Ports are bound to loopback only. Docker configuration is supplied but not runtime-certified. See [deployment instructions](docs/deployment.md) for proper self-hosted HTTPS.

## Capabilities
| Area | Implemented |
|---|---|
| Projects & work | Project classes, task instructions, multi-file uploads, asset-level jobs, assignments |
| Image | Boxes, polygons, ordered keypoints, brush/eraser pixel masks, tags, undo/redo, relabel/delete |
| Video | Timestamped boxes/polygons/keypoints, manual box tracks with keyframe interpolation preview, tags, seeking |
| Audio | Playback, labeled time intervals, tags |
| Point cloud | ASCII XYZ/PLY (up to 100,000 vertices), rotation/zoom, click or marquee point-index labels |
| Team | Authenticated accounts, project roles, membership revocation, independent review, revision conflict checks, comments |
| QC | Geometry/class validation, duplicate/very small box flags, intentional negative confirmation, approve/request changes/reopen, revision history |
| Analytics | Job status totals, approved percentage, per-assignee progress, annotation class counts, audit activity |
| Exchange | Native JSON; COCO, YOLO boxes/segments, Pascal VOC (see exact coverage below) |
| Storage | Local uploads, optional configured filesystem mount and S3-compatible object import |
| AI | Disabled-by-default server adapter, editable suggestions; no model included |

### Supported inputs and limits
JPEG/PNG/WebP (20 megapixels); MP4/WebM/OGV; WAV/MP3/OGG/M4A/FLAC (actual playback depends on browser codec); TXT-style XYZ and ASCII PLY x/y/z. Up to 150 MiB per media file, 400 MiB per upload batch, 100 files per request. Point cloud cap 20 MiB, 100,000 points. Unsupported formats are not silently converted. For large videos, transcode externally to a browser-supported codec. The viewer does not provide an audio waveform, 3D cuboids, LAS/LAZ/binary PCD, automated tracking, skeleton schema configuration or live simultaneous painting on the same asset. Video annotations use seconds, not a guaranteed source-frame index.

### Collaboration
An asset is one job. A manager assigns it to a project annotator; managers can also edit. Other project members can read/comment. A separate reviewer or manager can approve or request corrections only after the author submits. Submitted/approved data is locked; approved jobs can be reopened by a manager. Each save is an optimistic revision check, so an outdated tab cannot overwrite newer work. This is collaborative job workflow, not real-time multi-cursor editing.

## Import/export
Upload matching image/media files first. Import annotation data, not arbitrary archives of media. Native format includes all supported annotation types and dimensions; import requires exact class order and filenames. External formats intentionally cover common subsets:
- **COCO JSON:** detection boxes, polygon rings, ordered keypoints and uncompressed RLE masks. Compressed COCO RLE and combined keypoints + segmentation are rejected. Class names and image dimensions must match. Extra metadata (e.g. licenses, custom attributes, category skeletons, original IDs) is not preserved.
- **YOLO detection ZIP:** `classes.txt` + `labels/<image-stem>.txt`, normalized center-x/center-y/w/h. Segmentation is a separate mode with one polygon ring per object. No oriented boxes or pose format yet.
- **Pascal VOC ZIP:** `Annotations/*.xml` with filename/size and one-indexed inclusive integer boxes. Export rounds subpixel boxes outward. Standard extra fields are not preserved.
- **Native JSON:** `visionlabel/1` schema for annotations across all supported media; retains track timestamps, mask runs and point indices, not source media or users/review history.

Exports contain annotation records only. Keep source media in a separate folder; for YOLO put them in `images/` and choose actual train/val splits (generated data.yaml intentionally points both to the same folder for convenience; do not use for evaluation before splitting). Incompatible annotation types cause an explicit error; select native export rather than losing data. Import is transactional, and replacing existing labels requires explicit opt-in. Approved-only export is available.

## Tests
```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
node --check labels/static/labels/editor.js
```
The test suite covers account isolation/permissions, CSRF, job workflow & revisions, media range requests, uploads, supported format round trips, safe archives, validation, optional storage and AI suggestion contract. CI targets Windows and Linux. Browser smoke test described in [verification](docs/verification.md).

## Optional integrations
- Set `VISIONLABEL_IMPORT_ROOT` to a server-controlled read-only mount (local NAS, mounted cloud bucket, synchronized folder). A project manager can type a relative filename. It copies files into managed local storage.
- Optional S3-compatible import: `pip install -r requirements-s3.txt`, set `VISIONLABEL_S3_BUCKET`, `VISIONLABEL_S3_PREFIX` and optionally `VISIONLABEL_S3_ENDPOINT` at server startup. Use normal SDK environment/role credentials; restrict IAM to GetObject under the prefix. This copies object data, does not upload/modify cloud storage. Integration is contract-tested with a mock, not a live bucket. Cloud provider may charge for storage or transfer; no cloud service is provisioned by this repository.
- AI plugin: set `VISIONLABEL_AI_PLUGIN=my_module.predict` to a trusted Python callable with signature `predict(local_path, media_kind, classes) -> list[annotation]`. It runs only upon user request; suggestions must be accepted into a draft and saved. `labels.ai.demo_adapter` returns a synthetic tag for contract testing, not an AI model. See `labels/geometry.py` for the schema.

## Architecture and next milestones
Django 5.2, SQLite, native browser Canvas/HTML media, server-side access isolation. No Node build step. See [design and roadmap](docs/architecture.md) and [deployment](docs/deployment.md). Before a large or internet-facing deployment, test concurrency and performance on representative datasets, move to PostgreSQL and background processing, add quota/rate limits, harden infrastructure, and conduct security review.
