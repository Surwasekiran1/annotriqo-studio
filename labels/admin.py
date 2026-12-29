from django.contrib import admin
from .models import Project, Membership, Task, Asset, Comment, Event, Revision
class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["name","owner","created"]
    inlines = [MembershipInline]
@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ["name","kind","state","assignee","revision"]
    list_filter = ["kind","state"]
    readonly_fields = ["annotations","revision","last_editor","file","kind","width","height","point_count"]
@admin.register(Event, Revision)
class AuditAdmin(admin.ModelAdmin):
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
admin.site.register([Task, Comment])
admin.site.site_header = "VisionLabel administration"
