"""End-to-end local synthetic fixture; install playwright and Chromium to run."""
import os, sys, tempfile, subprocess, time, socket, urllib.request, wave, struct, math, json
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
PYTHON=os.environ.get("VISIONLABEL_TEST_PYTHON",sys.executable)
def run(*cmd,env): subprocess.run([PYTHON,"manage.py",*cmd],cwd=ROOT,env=env,check=True,stdout=subprocess.DEVNULL)
with tempfile.TemporaryDirectory(prefix="visionlabel-") as tmp:
    d=Path(tmp);env=dict(os.environ,VISIONLABEL_DATA=str(d/"data"),VISIONLABEL_DEBUG="1",VISIONLABEL_HOSTS="127.0.0.1",DJANGO_SUPERUSER_USERNAME="demo-owner",DJANGO_SUPERUSER_PASSWORD="Local-demo-Only-7854!",DJANGO_SUPERUSER_EMAIL="demo@example.invalid")
    run("migrate","--noinput",env=env)
    run("createsuperuser","--noinput",env=env)
    run("shell","-c","from django.contrib.auth import get_user_model; get_user_model().objects.create_user('demo-reviewer',password='Local-review-Only-7854!')",env=env)
    im=Image.new("RGB",(640,400),"#9cd0dc");p=ImageDraw.Draw(im)
    p.rectangle((0,265,640,400),fill="#525b62");p.rectangle((0,300,640,305),fill="#ece5a0")
    p.rounded_rectangle((140,165,455,310),radius=25,fill="#b33f43");p.rectangle((205,110,365,190),fill="#d1f0ee");p.ellipse((170,270,230,330),fill="#24323b");p.ellipse((365,270,425,330),fill="#24323b")
    im.save(d/"scene.png")
    (d/"cloud.xyz").write_text("0 0 0\n1 0 0\n0 1 0\n1 1 1\n")
    with wave.open(str(d/"sound.wav"),"w") as wav:
        wav.setparams((1,2,8000,0,"NONE","not compressed")); wav.writeframes(b"".join(struct.pack("<h",int(3000*math.sin(i*.1))) for i in range(16000)))
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-loop","1","-i",str(d/"scene.png"),"-t","2","-c:v","libvpx-vp9","-vf","scale=320:200","-pix_fmt","yuv420p",str(d/"clip.webm")],check=True)
    sock=socket.socket();sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
    url=f"http://127.0.0.1:{port}"
    server=subprocess.Popen([PYTHON,"manage.py","runserver",f"127.0.0.1:{port}","--noreload"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=(d/"server.log").open("w"))
    try:
        for i in range(80):
            try: urllib.request.urlopen(url+"/login/",timeout=.5);break
            except Exception: time.sleep(.25)
        else: raise RuntimeError("Server failed to start")
        with sync_playwright() as pw:
            args={"headless":True,"args":["--no-sandbox"]}
            if os.environ.get("VISIONLABEL_CHROMIUM"): args["executable_path"]=os.environ["VISIONLABEL_CHROMIUM"]
            browser=pw.chromium.launch(**args)
            page=browser.new_page(viewport={"width":1400,"height":1000})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            def login(username,password):
                page.goto(url+"/login/");page.get_by_label("Username").fill(username);page.get_by_label("Password").fill(password);page.get_by_role("button",name="Sign in").click();expect(page.get_by_role("heading",name="Datasets & projects")).to_be_visible()
            def open_job(name):
                page.goto(task_url);page.get_by_role("link",name=name+" ↗").click();expect(page.get_by_role("heading",name=name)).to_be_visible()
            def save():
                page.locator("#save").click();expect(page.locator("#save-status")).to_contain_text("Saved",timeout=10000)
            def canvas_drag(sel,coords):
                element=page.locator(sel);element.scroll_into_view_if_needed();r=element.bounding_box()
                x1,y1,x2,y2=coords
                page.mouse.move(r["x"]+r["width"]*x1,r["y"]+r["height"]*y1);page.mouse.down();page.mouse.move(r["x"]+r["width"]*x2,r["y"]+r["height"]*y2,steps=8);page.mouse.up()
            def canvas_click(x,y):
                r=page.locator("#canvas").bounding_box();page.mouse.click(r["x"]+r["width"]*x,r["y"]+r["height"]*y)
            login("demo-owner","Local-demo-Only-7854!")
            page.get_by_label("Name",exact=True).fill("Synthetic scenes");page.get_by_label("Classes (one per line)").fill("car\nobject");page.get_by_role("button",name="Create project").click()
            page.get_by_label("Existing username").fill("demo-reviewer");page.get_by_label("Role").select_option("reviewer");page.get_by_role("button",name="Add / update member").click()
            page.get_by_label("Name",exact=True).fill("Multi-media");page.get_by_role("button",name="Create task").click();task_url=page.url
            page.locator('input[type=file][name=files]').set_input_files([d/"scene.png",d/"cloud.xyz",d/"sound.wav",d/"clip.webm"])
            page.get_by_role("button",name="Add jobs").click();expect(page.get_by_role("link",name="scene.png ↗")).to_be_visible()
            open_job("scene.png");image_url=page.url
            page.wait_for_function("document.getElementById('source-image').naturalWidth>0");page.locator("#canvas").scroll_into_view_if_needed()
            canvas_drag("#canvas",(.2,.25,.75,.83))
            page.locator("#theme-choice").select_option("daybreak")
            expect(page.locator("html")).to_have_attribute("data-theme","daybreak")
            page.locator("#tool").select_option("select")
            canvas_drag("#canvas",(.45,.50,.50,.55))
            canvas_drag("#canvas",(.25,.30,.18,.23))
            page.locator("#undo").click();page.locator("#redo").click()
            page.locator("#object-filter").fill("not present")
            expect(page.locator(".annotation-row")).to_have_count(0)
            page.locator("#object-filter").fill("")
            expect(page.locator(".annotation-row")).to_have_count(1)
            page.locator("#zoom-in").click();expect(page.locator("#zoom-level")).to_have_text("125%")
            page.locator("#fit-view").click();expect(page.locator("#zoom-level")).to_have_text("100%")
            page.locator("#tool").select_option("polygon");canvas_click(.2,.2);canvas_click(.3,.2);canvas_click(.3,.3);page.locator("#finish").click()
            page.locator("#tool").select_option("keypoints");canvas_click(.3,.55);canvas_click(.6,.55);page.locator("#finish").click()
            page.locator("#tool").select_option("mask");canvas_drag("#canvas",(.3,.6,.55,.6));page.locator("#finish").click()
            page.locator("#add-tag").click();expect(page.locator("#count")).to_have_text("5");save()
            if os.environ.get("VISIONLABEL_SCREENSHOT"): page.screenshot(path=os.environ["VISIONLABEL_SCREENSHOT"],full_page=True)
            page.reload();expect(page.locator("#count")).to_have_text("5")
            expect(page.locator("html")).to_have_attribute("data-theme","daybreak")
            saved=page.evaluate("JSON.parse(document.getElementById('job-data').textContent).annotations")
            assert abs(saved[0]["geometry"][0]-.18)<.015, saved[0]
            assert abs(saved[0]["geometry"][1]-.23)<.015, saved[0]
            assert abs(saved[0]["geometry"][2]-.62)<.015, saved[0]
            expect(page.get_by_role("link",name="Next job →")).to_be_visible()
            page.locator("#theme-choice").select_option("orchid")
            expect(page.locator("html")).to_have_attribute("data-theme","orchid")
            page.get_by_role("button",name="Submit for review").click();expect(page.get_by_text("Submitted",exact=True)).to_be_visible()
            open_job("sound.wav");page.locator("#start-time").fill(".2");page.locator("#end-time").fill("1.1");page.locator("#finish").click();save();expect(page.locator("#count")).to_have_text("1")
            open_job("cloud.xyz");page.wait_for_function("document.getElementById('point-canvas')!==null");page.wait_for_timeout(500)
            canvas_drag("#point-canvas",(.05,.05,.95,.95));page.locator("#finish").click();expect(page.locator("#count")).to_have_text("1");save()
            open_job("clip.webm");page.wait_for_function("document.getElementById('source-video').readyState>=2")
            canvas_drag("#canvas",(.2,.2,.7,.7));page.locator("#frame-next").click();page.wait_for_timeout(300);canvas_drag("#canvas",(.25,.2,.75,.7));expect(page.locator("#count")).to_have_text("1");save()
            page.get_by_role("button",name="Sign out").click()
            login("demo-reviewer","Local-review-Only-7854!");page.goto(image_url)
            page.get_by_label("Review note").fill("Synthetic review passed");page.get_by_role("button",name="Approve",exact=True).click();expect(page.get_by_text("Approved",exact=True)).to_be_visible();expect(page.get_by_text("Synthetic review passed",exact=True)).to_be_visible()
            assert not errors,errors
            browser.close()
            print("Browser smoke PASS: login, project, member, task, 4 uploads, 5 image labels, audio interval, point selection, video track, save/reload and separate reviewer approval.")
    finally:
        server.terminate();server.wait(timeout=10)
