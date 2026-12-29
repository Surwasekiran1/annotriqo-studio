# Private self-hosting

**Local evaluation:** run the Windows setup scripts or Linux commands in README. The development server is bound to 127.0.0.1; do not expose it to the Internet. Django admin users are highly trusted. Use ordinary, non-staff accounts for project members.

**Small team on your own infrastructure:** configure a server with Python 3.12 and a persistent data directory. In a trusted shell, set:
```bash
export VISIONLABEL_DEBUG=0
export VISIONLABEL_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
export VISIONLABEL_HOSTS=labels.example.com
export VISIONLABEL_ORIGINS=https://labels.example.com
export VISIONLABEL_DATA=/srv/visionlabel/data
```
Generate the secret once and persist it in a protected service configuration (not Git; regenerating invalidates sessions). Create and restrict the data directory to the service account. Use the actual private DNS name instead of example.com.
```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py collectstatic --noinput
python manage.py check --deploy
waitress-serve --listen=127.0.0.1:8000 --max-request-body-size=471859200 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto config.wsgi:application
```
Use a TLS-terminating reverse proxy that serves /static/ from collected staticfiles, proxies all other requests to Waitress, sets Host and X-Forwarded-Proto securely and redirects plain HTTP to HTTPS. Never expose the backend port or the data/media directory directly. Restrict access to your VPN or office network, enable login rate limiting, tune request body and proxy timeouts, log errors, encrypt disks and backups, and enforce strong individual passwords. Secure cookies are enabled with DEBUG=0. Enable HSTS at the proxy only after verifying HTTPS. Review official [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/). This reference topology is documented, not deployed to a public host.

## Storage and backup
SQLite is appropriate for a small workspace. Stop the service before copying all of VISIONLABEL_DATA (database, media, and any local secret) to a secure backup. Restore into a separate test instance and verify login/project and sample media before relying on it. Avoid syncing active SQLite DB files directly. For heavier teams, plan PostgreSQL and durable object storage, benchmark and migrate before production. Current optional S3 adapter imports a copy; it is not primary storage or sync.

No default accounts, passwords, client assets or credentials are checked in. Users need explicit project membership, and media is authorized through the same project boundary. Admin may read/edit managed records by design. The built-in admin is for trusted operators, not annotators.
