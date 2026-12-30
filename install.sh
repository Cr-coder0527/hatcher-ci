#!/usr/bin/env bash
# Install from a trusted checkout on a dedicated Linux worker.
set -euo pipefail
cd "$(dirname "$0")"
if [[ $EUID != 0 || ! ${1:-} =~ ^[A-Za-z0-9][A-Za-z0-9-]{0,38}$ ]]; then
    echo "Usage: sudo bash install.sh OWNER [REPO ...]" >&2
    exit 2
fi
owner=$1
shift
for repo in "$@"; do
    [[ $repo =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$ ]] || { echo 'Invalid project' >&2; exit 2; }
done
for path in /etc/hatcher-ci /usr/local/sbin/hatcher-ci /usr/local/lib/hatcher-ci-status /var/lib/hatcher-ci{,-outbox,-published} /etc/systemd/system/hatcher-ci*; do
    if [[ -e "$path" || -L "$path" ]]; then echo "Existing installation at $path. Stop and review it first." >&2; exit 1; fi
done
test -x /usr/bin/python3 && /usr/bin/python3 -c 'import sys; assert sys.version_info >= (3,10)' || exit 1
test -d /run/systemd/system && test -S /run/docker.sock || { echo 'Start systemd and Docker first.' >&2; exit 1; }
image=$(sed -n "s/^IMAGE='\(node@sha256:[0-9a-f]*\)'$/\1/p" hatcher-ci)
[[ $image =~ ^node@sha256:[a-f0-9]{64}$ ]]
/usr/bin/docker pull "$image"
/usr/bin/python3 -I hatcher-ci probe
install -d -m755 /etc/hatcher-ci /var/lib/hatcher-ci-outbox
install -d -m700 /etc/hatcher-ci/projects /var/lib/hatcher-ci
printf '%s\n' "$owner" > /etc/hatcher-ci/owner
chmod 644 /etc/hatcher-ci/owner
install -Dm755 hatcher-ci /usr/local/sbin/hatcher-ci
install -Dm755 hatcher-ci-notify /usr/local/lib/hatcher-ci-notify
install -Dm755 hatcher-ci-status /usr/local/lib/hatcher-ci-status
install -m644 systemd/hatcher-ci* /etc/systemd/system/
for repo in "$@"; do /usr/local/sbin/hatcher-ci add "$repo"; done
systemctl daemon-reload
systemctl enable --now hatcher-ci.timer
echo "Ready for $owner. Use sudo hatcher-ci status. GitHub publishing starts disabled."
