#!/usr/bin/env bash
set -euo pipefail

printf '=== Pemeriksaan EC2 Linux ===\n'
printf 'Waktu UTC: %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S')"
printf '\nSistem operasi\n'
if [[ -r /etc/os-release ]]; then
  source /etc/os-release
  printf '%s\n' "${PRETTY_NAME:-Linux}"
fi
printf 'Kernel: %s\n' "$(uname -r)"
printf 'Jumlah CPU logis: %s\n' "$(getconf _NPROCESSORS_ONLN)"
printf '\nPerangkat penyimpanan\n'
if ! lsblk -o NAME,SIZE,TYPE,MOUNTPOINT 2>/dev/null; then
  printf 'Informasi block device tidak tersedia di lingkungan ini.\n'
fi
printf '\nPenggunaan filesystem root\n'
df -h /
printf '\nPenggunaan RAM\n'
free -h
printf '\nUptime dan load average\n'
uptime

if [[ ${1:-} == --health ]]; then
  printf '\nPemeriksaan HTTP API lokal\n'
  curl --fail --silent --show-error --max-time 5     "http://127.0.0.1:${TRACKER_PORT:-8000}/api/health"
  printf '\n'
fi
