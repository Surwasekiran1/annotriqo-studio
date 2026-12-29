from django.urls import path
from . import views
urlpatterns=[
 path("",views.home,name="home"),path("projects/<int:pk>/",views.project,name="project"),
 path("tasks/<int:pk>/",views.task,name="task"),path("tasks/<int:pk>/import/",views.dataset_import,name="dataset_import"),path("tasks/<int:pk>/export/",views.dataset_export,name="dataset_export"),
 path("jobs/<int:pk>/",views.editor,name="editor"),path("jobs/<int:pk>/assign/",views.assign,name="assign"),path("jobs/<int:pk>/save/",views.save,name="save"),path("jobs/<int:pk>/transition/",views.transition,name="transition"),path("jobs/<int:pk>/comment/",views.comment,name="comment"),path("jobs/<int:pk>/media/",views.media,name="media"),path("jobs/<int:pk>/points/",views.points,name="points"),path("jobs/<int:pk>/ai/",views.ai,name="ai"),
]
