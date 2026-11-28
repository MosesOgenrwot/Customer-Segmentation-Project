#!/bin/sh
# One-command install on Ubuntu/Debian. Run as root from the unzipped project folder:
#   sudo ./deploy/install_ubuntu.sh troyreece.com        (real domain, automatic HTTPS)
#   sudo ./deploy/install_ubuntu.sh http://troyreece     (plain HTTP on a private hostname)
set -e
DOMAIN="${1:-http://troyreece}"
apt-get update -y && apt-get install -y python3 python3-venv rsync curl debian-keyring debian-archive-keyring apt-transport-https gnupg
if ! command -v caddy >/dev/null 2>&1; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y && apt-get install -y caddy
fi
mkdir -p /opt/troyreece
rsync -a --exclude .venv --exclude storage --exclude docs ./ /opt/troyreece/
cd /opt/troyreece
[ -f .env ] || cp .env.example .env
sed -i "s|^APP_DOMAIN=.*|APP_DOMAIN=$DOMAIN|" .env
sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$(python3 -c 'import secrets;print(secrets.token_hex(32))')|" .env
python3 -m venv .venv && .venv/bin/pip install --quiet -r requirements.txt
mkdir -p storage/models && chown -R www-data:www-data /opt/troyreece
cp deploy/troyreece.service /etc/systemd/system/troyreece.service
sed "s|{\$APP_DOMAIN:http://troyreece}|$DOMAIN|" deploy/Caddyfile.host > /etc/caddy/Caddyfile
systemctl daemon-reload && systemctl enable --now troyreece && systemctl restart caddy
echo "Installed. Open $DOMAIN (the first start trains the demo model; allow about a minute)."
echo "Change ADMIN_PASSWORD and VIEWER_PASSWORD in /opt/troyreece/.env, then: systemctl restart troyreece"
