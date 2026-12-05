#!/usr/bin/env bash
set -euo pipefail

APK="${1:-dist/wishdroid-tcltk-9.1.0-arm64.apk}"
EXPECTED_SHA256="e0e91ad91186f415223f7998b23187a9ed006115da3ba7cf419b1b835f8ad80f"
EXPECTED_SIZE="32451745"

if [[ ! -f "$APK" ]]; then
  echo "APK not found: $APK" >&2
  exit 2
fi

actual_size="$(stat -c '%s' "$APK")"
if [[ "$actual_size" != "$EXPECTED_SIZE" ]]; then
  echo "Unexpected APK size: $actual_size (expected $EXPECTED_SIZE)" >&2
  exit 1
fi

printf '%s  %s\n' "$EXPECTED_SHA256" "$APK" | sha256sum --check

unzip -tq "$APK"
entries="$(mktemp)"
trap 'rm -f "$entries"' EXIT
unzip -Z1 "$APK" > "$entries"

grep -q '^assets/tcl9.1/' "$entries" || {
  echo "Tcl 9.1 runtime assets are missing." >&2
  exit 1
}
grep -q '^assets/sdl2tk9.1/' "$entries" || {
  echo "Tk 9.1 runtime assets are missing." >&2
  exit 1
}
grep -q '^lib/arm64-v8a/' "$entries" || {
  echo "arm64-v8a native libraries are missing." >&2
  exit 1
}

native_count="$(grep -Ec '^lib/arm64-v8a/[^/]+\.so$' "$entries" || true)"
if [[ "$native_count" != "84" ]]; then
  echo "Unexpected arm64 native library count: $native_count (expected 84)." >&2
  exit 1
fi

echo "Verified Tcl/Tk 9.1.0 Android APK ($native_count arm64 native libraries)."
