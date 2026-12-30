# Architecture and roadmap

- Project owns ordered class labels, tasks and membership roles; each task has jobs (one source asset each). A job tracks source dimensions/type, assignee, state and optimistic revision.
- Annotations are JSON records with type, class and geometry. XY coordinates are normalized; COCO exchange uses image pixels. Video shapes include timestamp in seconds; tracks store ordered unique keyframes. Audio intervals are ordered seconds. Point cloud labels retain original vertex indices. Pixel masks store column-major alternating background/foreground run lengths.
- Save creates a revision record and audit event in one transaction; stale version is rejected. Project managers can assign; only assigned annotators or managers edit open/correction jobs, and a separate reviewer/manager reviews submissions.
- External converters validate candidate annotations before applying all matched records atomically. Unsupported output types fail. Native JSON does not represent a full workspace backup.
- Files use generated storage names; access is authenticated and authorized; no uploaded media is served from static. Source images are verified and point clouds parsed within size limits; browser-compatible audio/video codecs are required.
- Frontend has no third-party JS or CDN dependencies. Plain Canvas and media controls, native geometry selection and handles, viewport zoom/pan, explicit save, undo/redo, comments and QC warning list. The independent geometry module (`labels/static/labels/engine.js`) operates on the same normalized coordinates verified by the server.

## Further development
1. UX: custom keyboard remapping; scalable brush tiling; audio waveform and frame-accurate video.
2. Interoperability: compressed COCO RLE, richer metadata preservation, LabelMe, YOLO pose and exact external fixture certification.
3. 3D: binary PLY/PCD/LAS, calibrated 3D oriented boxes, multicamera overlays.
4. Infrastructure: PostgreSQL, background import/export jobs, quotas, usage metrics, object-storage backend, backups/restore tooling, test deployment and independent audit.
5. AI: trusted adapters for local model inference; confidence and review queue, model versions and human acceptance; no inference or tracking engine promised in the current version.
