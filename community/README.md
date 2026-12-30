# Annotriqo Studio | CVAT Community edition

**Genuine CVAT Community engine, original Annotriqo presentation.** The upstream CVAT repository is MIT-licensed. This edition uses CVAT Community v2.87.0 (commit `10e1daac168dc7afe073000a743c4de7ce596e62`, released December 22, 2026), unmodified server and official amd64 UI image with original branding/CSS and a browser-local palette selector. Intel and CVAT.ai retain their copyright; see [CVAT's MIT license](CVAT-LICENSE.txt). Annotriqo is independently themed, not endorsed by CVAT.ai.

## Local Windows setup (64-bit)
Install [Git](https://git-scm.com/downloads), Python 3.12 (enable the Python launcher), and [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) with Linux containers/WSL2 and Compose 2.24.4+. Allow sufficient disk and memory for this multi-container application; 16 GB RAM and at least 30 GB free disk is a practical starting point. Docker Desktop licensing depends on use; Docker Engine on Linux is a free alternative. No paid CVAT service/AI subscription is required.
1. Download the current Annotriqo repository ZIP, extract.
2. Start Docker and wait until its engine is ready.
3. Double-click **setup-community.bat**. It downloads the pinned upstream source and official images, checks the source commit and license, then builds the theme layer. Wait for containers to start. This may take several minutes.
4. Double-click **create-community-admin.bat**. Choose your own username, email and password; there is no default password. If migrations are still running, use `py -3.12 scripts/community.py wait` first.
5. Visit **http://localhost:8080** in Chrome or Firefox. Log in. In the top header choose Lagoon, Glacier or Plum; your selection persists in this browser.
6. On future days start Docker, run **start-community.bat**, then open the same URL. **stop-community.bat** stops containers, not data. `community-status.bat` checks services.

Linux: install Git, Python 3 and Docker Engine + Compose v2.24.4+; run:
```sh
python3 scripts/community.py start
python3 scripts/community.py wait
python3 scripts/community.py admin
```

### Workflow (CVAT's actual screens and tools)
- **Projects** → Create project, define labels, attributes, skeleton if supported, and task settings.
- **Tasks** → Create visual or audio task, choose project and files, use job/segment options. Upload images, video or supported 3D datasets. Audio has its own task/editor.
- **Jobs** → open the assigned job. Left tool rail, central canvas, top frame controls, right objects/labels/sidebar; standard annotation, attribute, review and 3D workspaces where supported by task type. Use shape or track, edit individual objects, save, navigate frames, undo/redo. Inspect actual available tools for that task rather than assuming all geometry supports all types.
- **Organizations** → create an organization, add accounts/members and assign work. Use official stage/state/review tools, issues/comments, analytics and quality reports available in Community.
- **Cloud storage / datasets** → configure credentialed storage if needed, import/export supported formats including COCO, YOLO, Pascal VOC and CVAT. See the official [workspace docs](https://docs.cvat.ai/docs/workspace/tasks-page/), [editor docs](https://docs.cvat.ai/docs/annotation/annotation-editor/), and [Community guide](https://docs.cvat.ai/docs/products/community/). AI models require separate installation/configuration and hardware; no paid provider or trained model is automatically provisioned. Enterprise/Online-only features are not included.

## Data and compatibility
The original lightweight Annotriqo remains available at port 8000 with the original setup and database. Community creates separate Docker volumes under project `annotriqo-community`. There is **no automatic migration**, no removal of older data, and no modification of a CVAT instance installed separately. For existing datasets, back up the old `data/` folder, export a supported format in the original app and import a copy into a newly created Community task. Cross-format coverage varies; verify counts/classes/shapes and QC before deleting anything. Do not transfer project accounts, review history or point labels with COCO. Keep both systems until you verify the transfer. Native CVAT backups are a separate format.

The Community service is bound to localhost by default; do not expose it to the internet or shared LAN without secure reverse proxy/TLS, secret configuration, access policy, and operational review. Review [official self-hosted installation](https://docs.cvat.ai/docs/administration/community/basics/installation/) before infrastructure deployment. The upstream application retains its documentation and About notices; this theme does not patch server behavior or bypass licensing/feature limits.

## Diagnostics
```sh
python scripts/community.py config
python scripts/community.py status
python scripts/community.py logs
python scripts/community.py wait
python scripts/community.py stop
```
Do not run Docker volume-prune or `down -v` on valuable data. Upstream source is downloaded only into the ignored `.annotriqo-community/source` folder; it will be rejected if the tracked checkout is changed or the commit differs. Build uses a pinned CVAT UI amd64 manifest; ARM and production deployment are not certified.

## Verification
- Source commit and MIT license verified against the official repository.
- Official UI image manifest retrieved; patch tested against its actual production index and assets.
- Chromium checked actual CVAT login frontend with a mocked API (not a live backend): theme selector, logo, three palettes and persistence across reload. The original lightweight edition passed all 20 Django tests and the existing four-media Chromium workflow.
- Official Compose v2.32.4 resolved all 18 services, isolated containers and volumes, and loopback-only port.
- Real Community runtime certification is handled by the separate [Actions workflow](../.github/workflows/community.yml), which starts CVAT and tests login, task creation, label saving, COCO export, theme persistence and editor rendering. Docker Desktop on the user's PC, large-scale deployment, audio/video/3D Community workflows and live cloud storage require separate runtime acceptance. No claim of complete CVAT Enterprise parity.
