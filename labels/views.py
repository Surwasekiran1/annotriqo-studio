import json, mimetypes, re
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files import File
from django.db import transaction, IntegrityError, OperationalError
from django.db.models import Q, Count, F
from django.http import JsonResponse, FileResponse, HttpResponse, StreamingHttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.utils import timezone
from .models import Project, Membership, Task, Asset, Comment, Event, Revision
from .policy import projects_for, project_for, task_for, asset_for, role, require_manager, can_edit, can_review
from .media import inspect_upload, parse_points, MIME
from .geometry import validate_annotations, qc
from .formats import FORMATS, import_dataset, export_dataset
from .ai import suggestions
from .storage import s3_file

def event(user,p,action,asset=None,detail=None):
    Event.objects.create(actor=user,project=p,asset=asset,action=action,detail=detail or {})

def err(request,e):
    messages.error(request,"; ".join(e.messages) if isinstance(e,ValidationError) else str(e))

def name_field(request,key,limit):
    value=request.POST.get(key,"").strip()
    if not value or len(value)>limit: raise ValidationError(f"{key} must contain 1–{limit} characters")
    return value

@login_required
def home(request):
    if request.method=="POST":
        try:
            name=name_field(request,"name",150)
            classes=[c.strip() for c in request.POST.get("classes","").splitlines() if c.strip()]
            if not classes or len(classes)>500 or len(set(classes))!=len(classes) or any(len(c)>100 for c in classes): raise ValidationError("Enter 1–500 unique classes, one per line (maximum 100 characters each)")
            with transaction.atomic():
                p=Project.objects.create(name=name,owner=request.user,description=request.POST.get("description","")[:10000],classes=classes)
                event(request.user,p,"project_created")
            return redirect("project",pk=p.pk)
        except ValidationError as e: err(request,e)
    projects=projects_for(request.user).annotate(task_count=Count("tasks",distinct=True)).order_by("-created")
    return render(request,"labels/home.html",{"projects":projects})

@login_required
def project(request,pk):
    p=project_for(request.user,pk); manager=role(request.user,p)=="manager"
    if request.method=="POST":
        require_manager(request.user,p)
        try:
            action=request.POST.get("action")
            if action=="task":
                t=Task.objects.create(project=p,name=name_field(request,"name",150),instructions=request.POST.get("instructions","")[:10000])
                event(request.user,p,"task_created",detail={"task":t.pk})
                return redirect("task",pk=t.pk)
            elif action=="member":
                user=get_user_model().objects.filter(username=request.POST.get("username"),is_active=True).first()
                r=request.POST.get("role")
                if not user or user==p.owner or r not in dict(Membership.ROLES): raise ValidationError("Select a valid existing non-owner account and role")
                Membership.objects.update_or_create(project=p,user=user,defaults={"role":r})
                event(request.user,p,"membership_changed",detail={"user":user.username,"role":r})
                messages.success(request,"Membership updated")
            elif action=="remove_member":
                member=get_object_or_404(Membership,project=p,pk=request.POST.get("membership"))
                with transaction.atomic():
                    Asset.objects.filter(task__project=p,assignee=member.user,state__in=["open","in_progress","changes"]).update(assignee=None,revision=F("revision")+1,updated=timezone.now())
                    event(request.user,p,"membership_removed",detail={"user":member.user.username})
                    member.delete()
                messages.success(request,"Membership removed; editable jobs unassigned")
            else: raise ValidationError("Unknown action")
        except ValidationError as e: err(request,e)
        return redirect("project",pk=p.pk)
    assets=Asset.objects.filter(task__project=p)
    counts={x:0 for x,_ in Asset.STATES}
    counts.update({r["state"]:r["total"] for r in assets.values("state").annotate(total=Count("id"))})
    classes={c:0 for c in p.classes}
    for items in assets.values_list("annotations",flat=True):
        for a in items:
            if a.get("label") in classes: classes[a["label"]]+=1
    total=sum(counts.values())
    team_rows={}
    for row in assets.values("assignee__username","state").annotate(total=Count("id")):
        name=row["assignee__username"] or "Unassigned"
        item=team_rows.setdefault(name,{"name":name,"total":0,"approved":0,"submitted":0,"active":0})
        item["total"]+=row["total"]
        if row["state"]=="approved": item["approved"]+=row["total"]
        elif row["state"]=="submitted": item["submitted"]+=row["total"]
        else: item["active"]+=row["total"]
    return render(request,"labels/project.html",{"p":p,"tasks":p.tasks.annotate(asset_count=Count("assets")),"manager":manager,"counts":counts,"total":total,"percent":round(100*counts["approved"]/total) if total else 0,"classes":classes,"events":p.events.select_related("actor","asset")[:20],"members":p.memberships.select_related("user"),"team_rows":team_rows.values()})

def store_file(t,file):
    name=Path(file.name.replace("\\","/")).name
    if not name or len(name)>255 or name.startswith("."): raise ValidationError("Invalid filename")
    if t.assets.filter(name=name).exists(): raise ValidationError(f"Filename already exists: {name}")
    info=inspect_upload(file)
    a=Asset(task=t,name=name,**info)
    a.file.save(name,file,save=False)
    try: a.save()
    except Exception:
        a.file.delete(save=False)
        raise
    return a

@login_required
def task(request,pk):
    t=task_for(request.user,pk); p=t.project; manager=role(request.user,p)=="manager"
    if request.method=="POST":
        require_manager(request.user,p)
        action=request.POST.get("action")
        try:
            if action=="upload":
                files=request.FILES.getlist("files")
                if not files: raise ValidationError("Choose files")
                if sum(f.size for f in files)>400*1024*1024: raise ValidationError("Batch exceeds 400 MiB")
                for f in files:
                    try:
                        a=store_file(t,f); event(request.user,p,"asset_uploaded",a)
                        messages.success(request,f"Added {a.name}")
                    except (ValidationError,IntegrityError) as e: err(request,ValidationError(f"{f.name}: {e}"))
            elif action=="mount":
                if not settings.VISIONLABEL_IMPORT_ROOT: raise ValidationError("Mounted storage import is disabled")
                root=Path(settings.VISIONLABEL_IMPORT_ROOT).resolve()
                path=(root/request.POST.get("relative_path","")).resolve()
                if not path.is_relative_to(root) or not path.is_file(): raise ValidationError("Choose a file inside configured mount")
                with path.open("rb") as f: a=store_file(t,File(f,name=path.name))
                event(request.user,p,"asset_mounted",a); messages.success(request,f"Imported {a.name}")
            elif action=="s3":
                try:
                    with s3_file(request.POST.get("object_key","")) as f: a=store_file(t,f)
                except ValidationError: raise
                except Exception as e: raise ValidationError("S3 import failed; check server configuration and object access") from e
                event(request.user,p,"asset_s3",a); messages.success(request,f"Imported {a.name}")
            else: raise ValidationError("Unknown action")
        except (ValidationError,IntegrityError,OSError) as e: err(request,e)
        return redirect("task",pk=t.pk)
    jobs=t.assets.select_related("assignee").order_by("id")
    return render(request,"labels/task.html",{"t":t,"p":p,"jobs":jobs,"manager":manager,"formats":FORMATS,"mount_enabled":bool(settings.VISIONLABEL_IMPORT_ROOT),"s3_enabled":bool(settings.VISIONLABEL_S3_BUCKET)})

@login_required
@require_POST
def assign(request,pk):
    a=asset_for(request.user,pk); p=a.task.project; require_manager(request.user,p)
    try:
        uid=request.POST.get("assignee","")
        user=None if uid=="" else get_user_model().objects.filter(pk=uid,is_active=True).first()
        if uid and (not user or (user!=p.owner and not p.memberships.filter(user=user,role__in=["annotator","manager"]).exists())): raise ValidationError("Assignee must be a project annotator or manager")
        if a.state in ("submitted","approved"): raise ValidationError("Resolve review before reassigning")
        with transaction.atomic():
            if not Asset.objects.filter(pk=a.pk,revision=a.revision,state=a.state).update(assignee=user,revision=F("revision")+1,updated=timezone.now()): raise ValidationError("Job changed; refresh")
            event(request.user,p,"assigned",a,{"assignee":user.username if user else None})
        messages.success(request,"Assignment saved")
    except (ValidationError,ValueError) as e: err(request,e)
    return redirect("editor",pk=a.pk)

@login_required
def editor(request,pk):
    a=asset_for(request.user,pk); p=a.task.project
    members=get_user_model().objects.filter(Q(pk=p.owner_id)|Q(membership__project=p,membership__role__in=["manager","annotator"]),is_active=True).distinct()
    siblings=a.task.assets.order_by("id")
    previous=siblings.filter(pk__lt=a.pk).order_by("-pk").values_list("pk",flat=True).first()
    following=siblings.filter(pk__gt=a.pk).values_list("pk",flat=True).first()
    return render(request,"labels/editor.html",{"previous":previous,"following":following,"position":siblings.filter(pk__lte=a.pk).count(),"total_jobs":siblings.count(),"a":a,"p":p,"editable":can_edit(request.user,a),"reviewable":can_review(request.user,a),"manager":role(request.user,p)=="manager","members":members,"comments":a.comments.select_related("author").order_by("created"),"ai_enabled":bool(settings.VISIONLABEL_AI_PLUGIN),"payload":{"id":a.pk,"kind":a.kind,"width":a.width,"height":a.height,"revision":a.revision,"annotations":a.annotations,"classes":p.classes,"editable":can_edit(request.user,a),"warnings":qc(a.annotations)}})

def save_items(user,a,items,version):
    validate_annotations(items,a.kind,a.task.project.classes,a.point_count)
    for item in items:
        if item["type"]=="mask" and (item["geometry"]["width"],item["geometry"]["height"])!=(a.width,a.height):
            raise ValidationError("Mask dimensions must match image")
    if not can_edit(user,a): raise PermissionDenied
    if type(version) is not int or version!=a.revision: raise ValidationError("Stale revision. Refresh before saving.")
    with transaction.atomic():
        changed=Asset.objects.filter(pk=a.pk,revision=version,state=a.state,assignee_id=a.assignee_id).update(annotations=items,revision=F("revision")+1,last_editor=user,state="in_progress",updated=timezone.now())
        if not changed: raise ValidationError("Stale revision. Refresh before saving.")
        Revision.objects.create(asset=a,number=version+1,author=user,annotations=items)
        event(user,a.task.project,"annotations_saved",a,{"count":len(items),"revision":version+1})
    return version+1

@login_required
@require_POST
def save(request,pk):
    a=asset_for(request.user,pk)
    try:
        data=json.loads(request.body)
        revision=save_items(request.user,a,data["annotations"],data["revision"])
        return JsonResponse({"revision":revision,"warnings":qc(data["annotations"])})
    except (KeyError,ValueError,TypeError) as e: return JsonResponse({"error":f"Invalid request: {e}"},status=400)
    except ValidationError as e: return JsonResponse({"error":"; ".join(e.messages)},status=409 if "Stale revision" in str(e) else 400)
    except OperationalError: return JsonResponse({"error":"Database busy. Retry or refresh."},status=409)

@login_required
@require_POST
def transition(request,pk):
    a=asset_for(request.user,pk); p=a.task.project; action=request.POST.get("action"); note=request.POST.get("note","").strip()[:4000]
    try:
        if action=="submit":
            if not can_edit(request.user,a) or a.last_editor_id!=request.user.pk: raise PermissionDenied
            if not a.annotations and request.POST.get("negative")!="on": raise ValidationError("Confirm intentional negative sample")
            new="submitted"
        elif action in ("approve","changes"):
            if not can_review(request.user,a): raise PermissionDenied
            if action=="changes" and not note: raise ValidationError("Explain requested corrections")
            new="approved" if action=="approve" else "changes"
        elif action=="reopen":
            require_manager(request.user,p)
            if a.state!="approved": raise ValidationError("Only approved jobs can be reopened")
            new="changes"
        else: raise ValidationError("Unknown transition")
        with transaction.atomic():
            if not Asset.objects.filter(pk=a.pk,revision=a.revision,state=a.state).update(state=new,revision=F("revision")+1,updated=timezone.now()): raise ValidationError("Job changed; refresh")
            if note: Comment.objects.create(asset=a,author=request.user,body=note)
            event(request.user,p,new,a,{"note":note})
        messages.success(request,f"Job status: {new}")
    except ValidationError as e: err(request,e)
    return redirect("editor",pk=a.pk)

@login_required
@require_POST
def comment(request,pk):
    a=asset_for(request.user,pk)
    try:
        body=name_field(request,"body",4000)
        Comment.objects.create(asset=a,author=request.user,body=body)
        event(request.user,a.task.project,"commented",a)
    except ValidationError as e: err(request,e)
    return redirect("editor",pk=a.pk)

@login_required
def media(request,pk):
    a=asset_for(request.user,pk)
    content_type=MIME.get(Path(a.file.name).suffix.lower(),"application/octet-stream")
    if a.kind=="pointcloud": content_type="text/plain"
    size=a.file.size
    header=request.headers.get("Range")
    if header:
        match=re.fullmatch(r"bytes=(\d*)-(\d*)",header)
        if not match or not any(match.groups()): return HttpResponse(status=416,headers={"Content-Range":f"bytes */{size}"})
        l,r=match.groups()
        first=int(l) if l else max(0,size-int(r))
        last=min(size-1,int(r)) if l and r else size-1
        if first>last or first>=size: return HttpResponse(status=416,headers={"Content-Range":f"bytes */{size}"})
        def chunks():
            with a.file.open("rb") as f:
                f.seek(first); remaining=last-first+1
                while remaining:
                    data=f.read(min(65536,remaining))
                    if not data: break
                    remaining-=len(data)
                    yield data
        response=StreamingHttpResponse(chunks(),status=206,content_type=content_type)
        response["Content-Range"]=f"bytes {first}-{last}/{size}"
        response["Content-Length"]=str(last-first+1)
    else: response=FileResponse(a.file.open("rb"),content_type=content_type)
    response["Accept-Ranges"]="bytes"; response["Cache-Control"]="private, no-store"
    return response

@login_required
def points(request,pk):
    a=asset_for(request.user,pk)
    if a.kind!="pointcloud": return JsonResponse({"error":"Not a point cloud"},status=400)
    with a.file.open("rb") as f: result=parse_points(f,Path(a.file.name).suffix.lower())
    return JsonResponse({"points":result})

@login_required
@require_POST
def ai(request,pk):
    a=asset_for(request.user,pk)
    if not can_edit(request.user,a): raise PermissionDenied
    try: return JsonResponse({"suggestions":suggestions(a)})
    except ValidationError as e: return JsonResponse({"error":"; ".join(e.messages)},status=400)

@login_required
@require_POST
def dataset_import(request,pk):
    t=task_for(request.user,pk); require_manager(request.user,t.project)
    try:
        fmt=request.POST.get("format")
        file=request.FILES.get("dataset")
        if fmt not in FORMATS or not file or file.size>20*1024*1024: raise ValidationError("Choose format and annotation file under 20 MiB")
        assets=list(t.assets.select_related("task__project"))
        result=import_dataset(file.read(),assets,t.project.classes,fmt)
        for a in assets:
            if a.pk not in result: continue
            if not can_edit(request.user,a): raise ValidationError(f"Job locked for review: {a.name}")
            if a.annotations and request.POST.get("replace")!="on": raise ValidationError("Existing annotations found; tick explicit replace to continue")
        with transaction.atomic():
            for a in assets:
                if a.pk in result: save_items(request.user,a,result[a.pk],a.revision)
            event(request.user,t.project,"dataset_imported",detail={"format":fmt,"assets":len(result)})
        messages.success(request,f"Imported {len(result)} annotation records")
    except (ValidationError,OperationalError) as e: err(request,e)
    return redirect("task",pk=t.pk)

@login_required
def dataset_export(request,pk):
    t=task_for(request.user,pk); require_manager(request.user,t.project)
    fmt=request.GET.get("format","native")
    if fmt not in FORMATS: return HttpResponse("Unknown format",status=400)
    assets=t.assets.order_by("pk")
    if request.GET.get("approved")=="1": assets=assets.filter(state="approved")
    try:
        data,mime,filename=export_dataset(assets,t.project.classes,fmt)
        return HttpResponse(data,content_type=mime,headers={"Content-Disposition":f'attachment; filename="{filename}"',"Cache-Control":"private, no-store"})
    except ValidationError as e: err(request,e); return redirect("task",pk=t.pk)
