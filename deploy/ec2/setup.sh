#!/usr/bin/env bash
# Runs on the EC2 instance as root. Idempotent: safe to rerun for every redeploy.
# Expects /tmp/resilio.tgz and /tmp/nginx.conf (uploaded by deploy.py).
set -euo pipefail

APP_DIR=/opt/resilio
IMAGE=resilio:latest
CONTAINER=resilio

echo "==> Detecting operating system"
. /etc/os-release
if [[ "${ID}" == "amzn" ]]; then
  dnf install -y docker nginx
elif [[ "${ID}" == "ubuntu" || "${ID}" == "debian" ]]; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y docker.io nginx
  rm -f /etc/nginx/sites-enabled/default
else
  echo "Unsupported OS: ${ID}. Use Amazon Linux 2023 or Ubuntu." >&2
  exit 1
fi
systemctl enable --now docker

echo "==> Adding swap if memory is below 2 GB"
MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [[ "${MEM_MB}" -lt 1900 && ! -f /swapfile ]]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

echo "==> Unpacking application to ${APP_DIR}"
rm -rf "${APP_DIR}.new"
mkdir -p "${APP_DIR}.new"
tar -xzf /tmp/resilio.tgz -C "${APP_DIR}.new"
rm -rf "${APP_DIR}"
mv "${APP_DIR}.new" "${APP_DIR}"

echo "==> Building container image"
docker build -t "${IMAGE}" "${APP_DIR}"

echo "==> (Re)starting container on 127.0.0.1:8501 (DEMO mode, no secrets)"
ENV_ARGS=()
if [[ -f /tmp/resilio.env ]]; then
  install -d -m 700 /etc/resilio
  install -m 600 /tmp/resilio.env /etc/resilio/resilio.env
  rm -f /tmp/resilio.env
fi
if [[ -f /etc/resilio/resilio.env ]]; then
  ENV_ARGS=(--env-file /etc/resilio/resilio.env)
  echo "    Runtime settings loaded from /etc/resilio/resilio.env (root-only)"
fi
docker rm -f "${CONTAINER}" >/dev/null 2>&1 || true
docker run -d --name "${CONTAINER}" --restart unless-stopped \
  -p 127.0.0.1:8501:8501 -e APP_MODE=DEMO "${ENV_ARGS[@]}" "${IMAGE}"

echo "==> Configuring nginx on port 80"
cp /tmp/nginx.conf /etc/nginx/nginx.conf
nginx -t
systemctl enable nginx
systemctl restart nginx

echo "==> Waiting for Streamlit health"
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8501/_stcore/health >/dev/null 2>&1; then
    echo "Streamlit healthy."
    break
  fi
  sleep 2
done
curl -fsS http://127.0.0.1/_stcore/health && echo " (via nginx)"
docker image prune -f >/dev/null
rm -f /tmp/resilio.tgz
echo "==> Deployment complete"
