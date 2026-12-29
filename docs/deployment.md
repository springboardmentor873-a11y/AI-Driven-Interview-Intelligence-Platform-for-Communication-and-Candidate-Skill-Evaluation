# Deploying on AWS (one EC2 server with Docker)

## 1. Server
1. Launch Ubuntu 24.04, `t3.small` or larger (the live server was launched as `m7i-flex.large`), 20 GB disk. This costs money unless your account credits cover it.
2. Security group: ports 80 and 443 open to everyone, port 22 open to **your IP only**.
3. Attach an Elastic IP.
4. Point a domain (or a free subdomain such as DuckDNS) at that IP. Camera and microphone only work over https.

## 2. Install
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER   # then log out and in
git clone <your repo> smarthire && cd smarthire
git checkout Amandeep
cp .env.prod.example .env.prod && nano .env.prod
```

## 3. Values in .env.prod (replace your-domain)
```
DJANGO_SECRET_KEY=<python3 -c "import secrets; print(secrets.token_urlsafe(64))">
DB_PASSWORD=<a strong password>
DJANGO_ALLOWED_HOSTS=your-domain,127.0.0.1,localhost
FRONTEND_URL=https://your-domain
PUBLIC_API_URL=https://your-domain
CSRF_TRUSTED_ORIGINS=https://your-domain
WEB_PORT=127.0.0.1:8080
DOMAIN=your-domain
```
Set `GEMINI_MODEL` to a model your key can use (default `gemini-3.5-flash-lite`).
Also set `GEMINI_API_KEY`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `GOOGLE_CLIENT_ID` and `VITE_GOOGLE_CLIENT_ID`.
In Google Cloud Console add `https://your-domain` to the authorised JavaScript origins.

## 4. Start
```bash
docker compose -f docker-compose.prod.yml -f docker-compose.https.yml --env-file .env.prod up -d --build
docker compose -f docker-compose.prod.yml -f docker-compose.https.yml --env-file .env.prod exec backend python manage.py createsuperuser
curl https://your-domain/api/health/ready/
python3 backend/scripts/perf_check.py https://your-domain 100 10
```

## Update, logs, backup
```bash
git pull && docker compose -f docker-compose.prod.yml -f docker-compose.https.yml --env-file .env.prod up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f backend
docker compose -f docker-compose.prod.yml --env-file .env.prod exec db sh -c 'pg_dump -U $POSTGRES_USER $POSTGRES_DB' > backup.sql
```
Uploads and the database live in Docker volumes on this server's disk. Never run `down -v`; take EBS snapshots.

## Stop, start and cost
Stop (never terminate) the instance between demos. The containers restart by themselves on the next start. The disk
and Elastic IP still cost a little while stopped. Keep an eye on the credit balance in AWS Billing.

## Troubleshooting
- Resume shows "Basic scan": check `logs backend` for Gemini errors. A 404 means the model name is retired.
- Changing the instance type: stop the instance first.
- SSH times out: set the security group's SSH rule to "My IP" again.
