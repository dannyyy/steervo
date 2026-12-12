#!/usr/bin/env bash
# Publishes the web application and builds its container image (STEERVO_IMAGE, default steervo:local).
# STEERVO_VERSION overrides the version from Directory.Build.props, e.g. 0.3.0-preview.4 in CI.
set -euo pipefail
cd "$(dirname "$0")/.."

version_options=()

if [[ -n "${STEERVO_VERSION:-}" ]]; then
  version_options+=("-p:Version=$STEERVO_VERSION")
fi

dotnet restore Steervo.sln --locked-mode

# Files of an earlier publish must not end up in the image.
rm -rf .artifacts/publish

# bash before 4.4 (the macOS system bash) treats an empty array as unset under `set -u`;
# the `+` form expands to nothing in that case and to the quoted elements otherwise.
dotnet publish src/Steervo.Web \
  -c Release \
  --no-restore \
  --disable-build-servers \
  -m:1 \
  -p:UseAppHost=false \
  ${version_options[@]+"${version_options[@]}"} \
  -o .artifacts/publish

docker build --pull=false -t "${STEERVO_IMAGE:-steervo:local}" .
