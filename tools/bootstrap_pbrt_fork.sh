#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.."; pwd)"
upstream_url="${PBRT_UPSTREAM_URL:-https://github.com/mmp/pbrt-v4.git}"
upstream_commit="8c19f304558fd7681e2fef2c395a689d0106fb05"
fork_root="$repo_root/pbrt-fork/vendor/pbrt-v4"
patch_path="$repo_root/pbrt-fork/patches/pbrt-v4-spectral-pipeline.patch"

if [ ! -f "$patch_path" ]; then
  echo "Missing patch file: $patch_path" >&2
  exit 1
fi

mkdir -p "$(dirname "$fork_root")"

if [ -d "$fork_root/.git" ]; then
  if ! git -C "$fork_root" diff --quiet || ! git -C "$fork_root" diff --cached --quiet; then
    echo "Existing fork checkout is dirty: $fork_root" >&2
    echo "Clean or remove it before running bootstrap." >&2
    exit 1
  fi
else
  git clone "$upstream_url" "$fork_root"
fi

git -C "$fork_root" fetch origin
git -C "$fork_root" checkout "$upstream_commit"
git -C "$fork_root" reset --hard "$upstream_commit"
git -C "$fork_root" clean -fd

if ! git -C "$fork_root" apply --check "$patch_path"; then
  echo "Patch check failed against $upstream_commit" >&2
  exit 1
fi

git -C "$fork_root" apply "$patch_path"

echo "PBRT fork prepared at $fork_root"
