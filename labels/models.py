import uuid
from pathlib import Path
from django.conf import settings
from django.db import models

class Project(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    # Ordered list of unique class names; import and export use stable positions.
    classes = models.JSONField(default=list)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_projects")
    created = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name

class Membership(models.Model):
    ROLES = [("manager","Manager"),("annotator","Annotator"),("reviewer","Reviewer")]
    project = models.ForeignKey(Project,on_delete=models.CASCADE,related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    role = models.CharField(max_length=16,choices=ROLES)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["project","user"],name="unique_member")]

class Task(models.Model):
    project = models.ForeignKey(Project,on_delete=models.CASCADE,related_name="tasks")
    name = models.CharField(max_length=150)
    instructions = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name

def asset_path(instance, filename):
    return f"assets/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"

class Asset(models.Model):
    STATES = [(x,x.title()) for x in ("open","in_progress","submitted","changes","approved")]
    KINDS = [(x,x.title()) for x in ("image","video","audio","pointcloud")]
    task = models.ForeignKey(Task,on_delete=models.CASCADE,related_name="assets")
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to=asset_path)
    kind = models.CharField(max_length=16,choices=KINDS)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    point_count = models.PositiveIntegerField(default=0)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True,related_name="label_jobs")
    state = models.CharField(max_length=16,choices=STATES,default="open")
    annotations = models.JSONField(default=list)
    revision = models.PositiveIntegerField(default=0)
    updated = models.DateTimeField(auto_now=True)
    last_editor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True,related_name="+")
    class Meta:
        constraints = [models.UniqueConstraint(fields=["task","name"],name="unique_task_filename")]
    def __str__(self): return self.name

class Comment(models.Model):
    asset = models.ForeignKey(Asset,on_delete=models.CASCADE,related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    body = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

class Event(models.Model):
    project = models.ForeignKey(Project,on_delete=models.CASCADE,related_name="events")
    asset = models.ForeignKey(Asset,on_delete=models.SET_NULL,null=True,blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True)
    action = models.CharField(max_length=80)
    detail = models.JSONField(default=dict)
    created = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created"]

class Revision(models.Model):
    asset = models.ForeignKey(Asset,on_delete=models.CASCADE,related_name="history")
    number = models.PositiveIntegerField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True)
    annotations = models.JSONField(default=list)
    created = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["asset","number"],name="unique_asset_revision")]
