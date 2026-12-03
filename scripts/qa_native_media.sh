#!/usr/bin/env bash
# QA runner setup only. Never use unsigned packages or bypass apt verification.
native_ready() {
  command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null &&
    ffmpeg -version >/dev/null && ffprobe -version >/dev/null
}

standard_install() {
  sudo apt-get -o Acquire::Retries=3 -o APT::Update::Error-Mode=any update &&
    sudo apt-get -o Acquire::Retries=3 install -y --no-install-recommends ffmpeg
}

signed_noble_install() (
  set -euo pipefail
  # Restrict recovery to the declared Ubuntu 24.04 amd64 CI environment.
  . /etc/os-release
  [[ "$ID" == ubuntu && "$VERSION_CODENAME" == noble ]]
  [[ "$(dpkg --print-architecture)" == amd64 ]]
  keyring=/usr/share/keyrings/ubuntu-archive-keyring.gpg
  test -r "$keyring"
  root="$(mktemp -d)"
  trap 'sudo rm -rf -- "$root"' EXIT
  chmod 755 "$root"
  mkdir -p "$root/lists/partial"
  printf '%s\n' \
    "deb [arch=amd64 signed-by=$keyring] https://archive.ubuntu.com/ubuntu/ noble main universe" \
    "deb [arch=amd64 signed-by=$keyring] https://archive.ubuntu.com/ubuntu/ noble-updates main universe" \
    "deb [arch=amd64 signed-by=$keyring] https://security.ubuntu.com/ubuntu/ noble-security main universe" \
    > "$root/ubuntu.list"
  options=(-o "Dir::Etc::sourcelist=$root/ubuntu.list" -o Dir::Etc::sourceparts=-
           -o "Dir::State::lists=$root/lists" -o Acquire::Retries=3)
  # Use a temporary signed source list; leave the runner's own source files intact.
  sudo apt-get "${options[@]}" -o APT::Update::Error-Mode=any update || exit 1
  sudo apt-get "${options[@]}" install -y --no-install-recommends ffmpeg || exit 1
)

ensure_native_media() {
  if native_ready; then
    return 0
  fi
  if standard_install && native_ready; then
    return 0
  fi
  echo "Standard native package setup failed; trying signed Ubuntu sources." >&2
  if signed_noble_install && native_ready; then
    return 0
  fi
  echo "Native media setup failed; no inference evidence." >&2
  return 1
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  set -euo pipefail
  ensure_native_media
  ffmpeg -version
  ffprobe -version
fi
