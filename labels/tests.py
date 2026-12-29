import io, json, tempfile, zipfile
from pathlib import Path
from unittest.mock import Mock
from django.test import TestCase, override_settings, Client
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.urls import reverse
from PIL import Image
from .models import Project, Membership, Task, Asset, Event, Revision
from .geometry import validate_annotations, qc
from .formats import export_dataset, import_dataset, read_zip
from .media import parse_points
from .storage import s3_file

def image_file(name="test.png"):
    b=io.BytesIO(); Image.new("RGB",(100,80),color="white").save(b,format="PNG")
    return SimpleUploadedFile(name,b.getvalue(),content_type="image/png")

@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FlowTests(TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.override=override_settings(MEDIA_ROOT=self.temp.name)
        self.override.enable();self.addCleanup(self.override.disable)
        U=get_user_model()
        self.owner=U.objects.create_user("owner",password="Strong-pass-6543")
        self.worker=U.objects.create_user("worker",password="Strong-pass-6543")
        self.reviewer=U.objects.create_user("reviewer",password="Strong-pass-6543")
        self.other=U.objects.create_user("other",password="Strong-pass-6543")
        self.p=Project.objects.create(name="Traffic",owner=self.owner,classes=["car","person"])
        for u,r in [(self.worker,"annotator"),(self.reviewer,"reviewer")]: Membership.objects.create(project=self.p,user=u,role=r)
        self.t=Task.objects.create(project=self.p,name="Task")
        self.a=Asset.objects.create(task=self.t,name="test.png",file=image_file(),kind="image",width=100,height=80,assignee=self.worker)
        self.box=[{"type":"box","label":"car","geometry":[.1,.1,.2,.3]}]
    def login(self,u): self.client.force_login(u)
    def save(self,a,items,rev): return self.client.post(reverse("save",args=[a.pk]),json.dumps({"annotations":items,"revision":rev}),content_type="application/json")
    def test_signed_out_redirect(self):
        self.assertEqual(self.client.get(reverse("editor",args=[self.a.pk])).status_code,302)
    def test_other_user_cannot_access_any_resource(self):
        self.login(self.other)
        for route,pk in [("editor",self.a.pk),("media",self.a.pk),("project",self.p.pk),("task",self.t.pk),("dataset_export",self.t.pk),("points",self.a.pk)]:
            self.assertEqual(self.client.get(reverse(route,args=[pk])).status_code,404)
        self.assertEqual(self.save(self.a,self.box,0).status_code,404)
    def test_owner_dashboard(self):
        self.login(self.owner)
        for route,params in [("home",[]),("project",[self.p.pk]),("task",[self.t.pk]),("editor",[self.a.pk])]:
            self.assertEqual(self.client.get(reverse(route,args=params)).status_code,200)
    def test_create_project_task_member(self):
        self.login(self.owner);r=self.client.post("/",{"name":"new","classes":"cat\ndog"})
        self.assertEqual(r.status_code,302)
        p=Project.objects.get(name="new")
        self.client.post(reverse("project",args=[p.pk]),{"action":"task","name":"new task"})
        self.client.post(reverse("project",args=[p.pk]),{"action":"member","username":"worker","role":"annotator"})
        self.assertTrue(p.tasks.filter(name="new task").exists());self.assertTrue(p.memberships.filter(user=self.worker).exists())
    def test_remove_member_revokes_access_and_unassigns(self):
        self.login(self.owner)
        member=self.p.memberships.get(user=self.worker)
        self.client.post(reverse("project",args=[self.p.pk]),{"action":"remove_member","membership":member.pk})
        self.a.refresh_from_db();self.assertIsNone(self.a.assignee)
        self.login(self.worker)
        self.assertEqual(self.client.get(reverse("editor",args=[self.a.pk])).status_code,404)
    def test_worker_cannot_assign_or_export(self):
        self.login(self.worker)
        self.assertEqual(self.client.post(reverse("assign",args=[self.a.pk]),{"assignee":self.worker.pk}).status_code,403)
        self.assertEqual(self.client.get(reverse("dataset_export",args=[self.t.pk])).status_code,403)
    def test_review_and_conflict(self):
        self.login(self.worker);r=self.save(self.a,self.box,0);self.assertEqual(r.status_code,200)
        self.assertEqual(self.save(self.a,self.box,0).status_code,409)
        self.a.refresh_from_db();self.assertEqual(self.a.revision,1)
        self.assertEqual(Revision.objects.filter(asset=self.a).count(),1)
        self.assertEqual(self.client.post(reverse("transition",args=[self.a.pk]),{"action":"submit"}).status_code,302)
        self.a.refresh_from_db();self.assertEqual(self.a.state,"submitted")
        self.assertEqual(self.save(self.a,[],self.a.revision).status_code,403)
        self.assertEqual(self.client.post(reverse("transition",args=[self.a.pk]),{"action":"approve"}).status_code,403)
        self.login(self.reviewer)
        self.client.post(reverse("transition",args=[self.a.pk]),{"action":"changes","note":"check bounds"})
        self.a.refresh_from_db();self.assertEqual(self.a.state,"changes")
        self.assertEqual(self.a.comments.count(),1)
        self.login(self.worker);self.assertEqual(self.save(self.a,self.box,self.a.revision).status_code,200)
        self.client.post(reverse("transition",args=[self.a.pk]),{"action":"submit"})
        self.login(self.reviewer);self.client.post(reverse("transition",args=[self.a.pk]),{"action":"approve"})
        self.a.refresh_from_db();self.assertEqual(self.a.state,"approved")
        self.assertTrue(Event.objects.filter(asset=self.a,action="approved").exists())
        self.assertEqual(self.save(self.a,self.box,self.a.revision).status_code,403)
    def test_unassigned_cannot_save(self):
        self.a.assignee=None;self.a.save();self.login(self.worker)
        self.assertEqual(self.save(self.a,self.box,0).status_code,403)
    def test_geometry_and_class_validation(self):
        self.login(self.worker)
        for box in [[.9,.9,.2,.2],[0,0,0,1],[-.1,0,.2,.2],[0,0,True,.2]]:
            self.assertEqual(self.save(self.a,[{"type":"box","label":"car","geometry":box}],0).status_code,400)
        self.assertEqual(self.save(self.a,[{"type":"tag","label":"invalid","geometry":{}}],0).status_code,400)
    def test_media_range(self):
        self.login(self.worker)
        r=self.client.get(reverse("media",args=[self.a.pk]),HTTP_RANGE="bytes=0-7")
        self.assertEqual(r.status_code,206);self.assertEqual(b"".join(r.streaming_content),b"\x89PNG\r\n\x1a\n")
        self.assertEqual(self.client.get(reverse("media",args=[self.a.pk]),HTTP_RANGE="bytes=99999-").status_code,416)
    def test_upload_and_invalid_geometry(self):
        self.login(self.owner)
        self.client.post(reverse("task",args=[self.t.pk]),{"action":"upload","files":[image_file("new.png"),SimpleUploadedFile("evil.html",b"<script>") ]})
        self.assertTrue(self.t.assets.filter(name="new.png",width=100).exists())
        self.assertFalse(self.t.assets.filter(name="evil.html").exists())
        ply=b"ply\nformat ascii 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nend_header\n1 2 3\n4 5 6\n"
        self.client.post(reverse("task",args=[self.t.pk]),{"action":"upload","files":SimpleUploadedFile("cloud.ply",ply)})
        a=self.t.assets.get(name="cloud.ply");self.assertEqual(a.point_count,2)
        self.assertEqual(self.client.get(reverse("points",args=[a.pk])).json(),{"points":[[1.,2.,3.],[4.,5.,6.]]})
    def test_formats_box_roundtrip(self):
        self.a.annotations=self.box;self.a.save()
        for fmt in ["native","coco","yolo","voc"]:
            raw,_,_=export_dataset([self.a],self.p.classes,fmt)
            converted=import_dataset(raw,[self.a],self.p.classes,fmt)[self.a.pk]
            self.assertEqual(converted[0]["type"],"box")
            for x,y in zip(converted[0]["geometry"],self.box[0]["geometry"]): self.assertAlmostEqual(x,y,places=6)
    def test_polygon_and_mask_roundtrip(self):
        poly={"type":"polygon","label":"person","geometry":[[[.1,.1],[.4,.1],[.4,.4]]]}
        self.a.annotations=[poly];self.a.save()
        for fmt in ["coco","yolo-seg"]:
            raw,_,_=export_dataset([self.a],self.p.classes,fmt)
            self.assertEqual(import_dataset(raw,[self.a],self.p.classes,fmt)[self.a.pk],[poly])
        mask={"type":"mask","label":"car","geometry":{"width":100,"height":80,"counts":[0,1,7999]}}
        self.a.annotations=[mask];self.a.save()
        raw,_,_=export_dataset([self.a],self.p.classes,"coco")
        self.assertEqual(import_dataset(raw,[self.a],self.p.classes,"coco")[self.a.pk],[mask])
        with self.assertRaises(ValidationError): export_dataset([self.a],self.p.classes,"yolo")
    def test_import_replacement_requires_opt_in(self):
        self.a.annotations=self.box;self.a.save();self.login(self.owner)
        raw,_,_=export_dataset([self.a],self.p.classes,"coco")
        self.client.post(reverse("dataset_import",args=[self.t.pk]),{"format":"coco","dataset":SimpleUploadedFile("ann.json",raw)})
        self.a.refresh_from_db();self.assertEqual(self.a.revision,0)
        self.client.post(reverse("dataset_import",args=[self.t.pk]),{"format":"coco","replace":"on","dataset":SimpleUploadedFile("ann.json",raw)})
        self.a.refresh_from_db();self.assertEqual(self.a.revision,1)
    def test_csrf(self):
        c=Client(enforce_csrf_checks=True);c.force_login(self.worker)
        self.assertEqual(c.post(reverse("save",args=[self.a.pk]),"{}",content_type="application/json").status_code,403)
    @override_settings(VISIONLABEL_AI_PLUGIN="labels.ai.demo_adapter")
    def test_ai_suggestions_are_draft_only(self):
        self.login(self.worker)
        self.assertEqual(self.client.post(reverse("ai",args=[self.a.pk])).json()["suggestions"][0]["label"],"car")
        self.a.refresh_from_db();self.assertEqual(self.a.annotations,[])
    def test_point_segment_track_validation(self):
        cases=[("pointcloud",{"type":"points3d","geometry":[0,1],"label":"car"},2),("audio",{"type":"segment","geometry":[1,2],"label":"car"},0),("video",{"type":"track","geometry":{"id":"a","frames":[{"time":0,"box":[0,0,.5,.5]},{"time":1,"box":[.1,.1,.5,.5]}]},"label":"car"},0)]
        for kind,item,count in cases: self.assertEqual(validate_annotations([item],kind,self.p.classes,count),[item])
    def test_qc(self):
        self.assertTrue(qc(self.box+self.box));self.assertTrue(qc([]))
    def test_zip_path_safety(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w") as z:z.writestr("../evil.txt","x")
        with self.assertRaises(ValidationError): read_zip(out.getvalue())
    @override_settings(VISIONLABEL_S3_BUCKET="test",VISIONLABEL_S3_PREFIX="private")
    def test_s3_configured_prefix_and_size(self):
        client=Mock();client.get_object.return_value={"Body":io.BytesIO(b"xyz"),"ContentLength":3}
        with s3_file("folder/a.xyz",client) as f: self.assertEqual(f.read(),b"xyz")
        client.get_object.assert_called_once_with(Bucket="test",Key="private/folder/a.xyz")
        with self.assertRaises(ValidationError):
            with s3_file("../outside",client): pass
