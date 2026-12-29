"""Server-owner configured local adapter. No external calls or models by default."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.module_loading import import_string
from .geometry import validate_annotations

def suggestions(asset):
    if not settings.VISIONLABEL_AI_PLUGIN: raise ValidationError("AI plugin is disabled")
    adapter=import_string(settings.VISIONLABEL_AI_PLUGIN)
    items=adapter(asset.file.path,asset.kind,list(asset.task.project.classes))
    return validate_annotations(items,asset.kind,asset.task.project.classes,asset.point_count)

def demo_adapter(path,kind,classes):
    # Deliberately synthetic placeholder, NOT an AI model.
    return [{"type":"tag","label":classes[0],"geometry":{}}] if classes else []
