import os, secrets
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("VISIONLABEL_DATA", BASE_DIR / "data")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DEBUG = os.environ.get("VISIONLABEL_DEBUG", "1") == "1"
SECRET_KEY = os.environ.get("VISIONLABEL_SECRET")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("Set VISIONLABEL_SECRET for production")
    keyfile = DATA_DIR / ".secret"
    try:
        with keyfile.open("x") as f:
            f.write(secrets.token_urlsafe(64))
        keyfile.chmod(0o600)
    except FileExistsError:
        pass
    SECRET_KEY = keyfile.read_text().strip()
ALLOWED_HOSTS = os.environ.get("VISIONLABEL_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
CSRF_TRUSTED_ORIGINS = [x for x in os.environ.get("VISIONLABEL_ORIGINS", "").split(",") if x]
INSTALLED_APPS = ["django.contrib.admin","django.contrib.auth","django.contrib.contenttypes","django.contrib.sessions","django.contrib.messages","django.contrib.staticfiles","labels"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware","django.contrib.sessions.middleware.SessionMiddleware","django.middleware.common.CommonMiddleware","django.middleware.csrf.CsrfViewMiddleware","django.contrib.auth.middleware.AuthenticationMiddleware","django.contrib.messages.middleware.MessageMiddleware","django.middleware.clickjacking.XFrameOptionsMiddleware"]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND":"django.template.backends.django.DjangoTemplates","DIRS":[],"APP_DIRS":True,"OPTIONS":{"context_processors":["django.template.context_processors.request","django.contrib.auth.context_processors.auth","django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {"default":{"ENGINE":"django.db.backends.sqlite3","NAME":DATA_DIR/"visionlabel.sqlite3","OPTIONS":{"timeout":30}}}
AUTH_PASSWORD_VALIDATORS = [{"NAME":"django.contrib.auth.password_validation."+name} for name in ["UserAttributeSimilarityValidator","MinimumLengthValidator","CommonPasswordValidator","NumericPasswordValidator"]]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = DATA_DIR / "media"
MEDIA_URL = "/protected/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 100
VISIONLABEL_MAX_FILE = 150 * 1024 * 1024
VISIONLABEL_IMPORT_ROOT = os.environ.get("VISIONLABEL_IMPORT_ROOT", "")
VISIONLABEL_AI_PLUGIN = os.environ.get("VISIONLABEL_AI_PLUGIN", "")
VISIONLABEL_S3_BUCKET = os.environ.get("VISIONLABEL_S3_BUCKET","")
VISIONLABEL_S3_PREFIX = os.environ.get("VISIONLABEL_S3_PREFIX","")
VISIONLABEL_S3_ENDPOINT = os.environ.get("VISIONLABEL_S3_ENDPOINT","")
