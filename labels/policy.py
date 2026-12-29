from django.db.models import Q
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from .models import Project, Task, Asset

def projects_for(user):
    if user.is_superuser:
        return Project.objects.all()
    return Project.objects.filter(Q(owner=user)|Q(memberships__user=user)).distinct()

def project_for(user, pk):
    return get_object_or_404(projects_for(user),pk=pk)

def task_for(user, pk):
    return get_object_or_404(Task.objects.filter(project__in=projects_for(user)),pk=pk)

def asset_for(user, pk):
    return get_object_or_404(Asset.objects.select_related("task__project","assignee").filter(task__project__in=projects_for(user)),pk=pk)

def role(user, project):
    if user.is_superuser or project.owner_id == user.pk: return "manager"
    return project.memberships.filter(user=user).values_list("role",flat=True).first()

def require_manager(user, project):
    if role(user,project) != "manager": raise PermissionDenied

def can_edit(user, asset):
    r = role(user,asset.task.project)
    return asset.state in ("open","in_progress","changes") and (r == "manager" or (r == "annotator" and asset.assignee_id == user.pk))

def can_review(user, asset):
    return role(user,asset.task.project) in ("manager","reviewer") and asset.state == "submitted" and asset.last_editor_id not in (None,user.pk)
