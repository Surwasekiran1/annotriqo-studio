"""Real Community integration: requires a running isolated CI Community instance.
Never point this test at an instance containing valuable data.
"""
import os
from pathlib import Path
import tempfile
from uuid import uuid4
import zipfile
import json

from cvat_sdk import make_client, models
from cvat_sdk.core.proxies.tasks import ResourceType
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright, expect

URL = "http://localhost:8080"
USER = os.environ["ANNOTRIQO_TEST_USER"]
PASSWORD = os.environ["ANNOTRIQO_TEST_PASSWORD"]
if os.environ.get("ANNOTRIQO_TEST_DISPOSABLE") != "1":
    raise SystemExit("Run only against a disposable test instance (ANNOTRIQO_TEST_DISPOSABLE=1).")

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    im = Image.new("RGB", (320, 240), "#e2e7f0")
    ImageDraw.Draw(im).rectangle((55, 44, 200, 160), fill="#b84048")
    im.save(folder / "image.png")
    suffix = uuid4().hex[:8]
    name = f"Annotriqo synthetic {suffix}"
    with make_client(URL, credentials=(USER, PASSWORD)) as client:
        project = client.projects.create(models.ProjectWriteRequest(
            name=name, labels=[models.PatchedLabelRequest(name="vehicle")]))
        task = client.tasks.create_from_data(
            models.TaskWriteRequest(name=name, project_id=project.id),
            [folder / "image.png"], resource_type=ResourceType.LOCAL,
            data_params={"image_quality": 70}, status_check_period=2)
        jobs = task.get_jobs()
        assert len(jobs) == 1
        job = jobs[0]
        label = task.get_labels()[0]
        job.set_annotations(models.LabeledDataRequest(shapes=[
            models.LabeledShapeRequest(frame=0, label_id=label.id, type="rectangle", points=[55,44,200,160])
        ]))
        shapes = job.get_annotations().shapes
        assert len(shapes) == 1 and shapes[0].points == [55,44,200,160]
        print("PASS: real project/task, image upload, generated job, persistent annotation API", flush=True)
        export_path = folder / "export.zip"
        task.export_dataset("COCO 1.0", export_path, include_images=False)
        with zipfile.ZipFile(export_path) as archive:
            anns = next(n for n in archive.namelist() if n.endswith(".json") and "instances" in n)
            coco = json.loads(archive.read(anns))
            assert len(coco["annotations"]) == 1 and coco["annotations"][0]["bbox"] == [55,44,145,116]
        print("PASS: real COCO dataset export", flush=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1600, "height": 1000})
            page.goto(URL + "/auth/login", wait_until="domcontentloaded")
            theme = page.get_by_label("Annotriqo theme")
            expect(theme).to_be_visible(timeout=120000)
            expect(page.locator(".cvat-logo-icon img").first).to_have_attribute("alt", "Annotriqo Studio")
            theme.select_option("glacier")
            expect(page.locator("html")).to_have_attribute("data-annotriqo-theme", "glacier")
            page.reload()
            expect(theme).to_have_value("glacier", timeout=60000)
            page.locator("input[autocomplete=credential]").fill(USER)
            page.locator("input[type=password]").fill(PASSWORD)
            page.locator(".cvat-credentials-action-button").click()
            expect(page.locator(".cvat-header")).to_be_visible(timeout=120000)
            page.goto(URL + "/projects", wait_until="domcontentloaded")
            expect(page.get_by_text(name, exact=True).first).to_be_visible(timeout=120000)
            theme.select_option("plum")
            expect(page.locator("html")).to_have_attribute("data-annotriqo-theme", "plum")
            folder_out = Path("community-test-results")
            folder_out.mkdir(exist_ok=True)
            page.screenshot(path=folder_out / "projects.png")
            page.goto(f"{URL}/tasks/{task.id}/jobs/{job.id}", wait_until="domcontentloaded")
            expect(page.locator(".cvat-canvas-controls-sidebar")).to_be_visible(timeout=120000)
            expect(page.locator(".cvat-objects-sidebar")).to_be_visible(timeout=120000)
            expect(page.locator("html")).to_have_attribute("data-annotriqo-theme", "plum")
            page.screenshot(path=folder_out / "editor.png")
            browser.close()
        print("PASS: real login, theme persistence, projects list, and native editor sidebars", flush=True)
        # Keep synthetic assets in disposable CI for troubleshooting; runner cleanup destroys them.
