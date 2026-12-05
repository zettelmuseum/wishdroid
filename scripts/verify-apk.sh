#!/usr/bin/env bash
set -euo pipefail

APK="$*"
if [[ -z "$APK" ]]; then
  APK="dist/wishdroid-tcltk-9.1.0-arm64.apk"
fi
APKSIGNER="$(printenv APKSIGNER || printf apksigner)"

if [[ ! -f "$APK" ]]; then
  echo "APK not found: $APK" >&2
  exit 2
fi

unzip -tq "$APK"
entries="$(mktemp)"
tmpdir="$(mktemp -d)"
trap 'rm -f "$entries"; rm -rf "$tmpdir"' EXIT
unzip -Z1 "$APK" > "$entries"

for path in assets/tcl9.1/ assets/sdl2tk9.1/ lib/arm64-v8a/; do
  grep -q "^$path" "$entries" || {
    echo "Required APK content is missing: $path" >&2
    exit 1
  }
done

native_count="$(grep -Ec '^lib/arm64-v8a/[^/]+\.so$' "$entries" || true)"
if [[ "$native_count" != "84" ]]; then
  echo "Unexpected arm64 native library count: $native_count (expected 84)." >&2
  exit 1
fi

unzip -p "$APK" assets/sdl2tk9.1/text.tcl > "$tmpdir/text.tcl"
unzip -p "$APK" assets/sdl2tk9.1/entry.tcl > "$tmpdir/entry.tcl"
unzip -p "$APK" assets/sdl2tk9.1/ttk/entry.tcl > "$tmpdir/ttk-entry.tcl"
unzip -p "$APK" assets/sdl2tk9.1/console.tcl > "$tmpdir/console.tcl"

grep -q 'proc ::tk::TextSetInput {w}' "$tmpdir/text.tcl" || {
  echo "Tk Text SDL input helper is missing." >&2
  exit 1
}
grep -Fq 'catch {sdltk textinput on $x $y}' "$tmpdir/text.tcl" || {
  echo "Tk Text direct SDL input call is missing." >&2
  exit 1
}
grep -q '::tk::TextSetInput \$w' "$tmpdir/text.tcl" || {
  echo "Tk Text does not request the SDL keyboard on click." >&2
  exit 1
}
grep -q '::tk::TextSetInput \$w' "$tmpdir/entry.tcl" || {
  echo "Tk Entry does not request the SDL keyboard." >&2
  exit 1
}
grep -q '::tk::TextSetInput \$w' "$tmpdir/ttk-entry.tcl" || {
  echo "Ttk Entry does not request the SDL keyboard." >&2
  exit 1
}
grep -Fq 'interp alias {} EvalAttached {} consoleinterp eval' "$tmpdir/console.tcl" || {
  echo "Tk Console attached-interpreter bridge is missing." >&2
  exit 1
}
grep -Fq 'proc ::tk::ConsoleTextInput {w}' "$tmpdir/console.tcl" || {
  echo "Dedicated Console SDL input procedure is missing." >&2
  exit 1
}
grep -Fq '::EvalAttached {sdltk textinput on}' "$tmpdir/console.tcl" || {
  echo "Console keyboard request is not forwarded to the application interpreter." >&2
  exit 1
}
grep -Fq '::EvalAttached {info commands sdltk}' "$tmpdir/console.tcl" || {
  echo "Attached-interpreter sdltk availability check is missing." >&2
  exit 1
}
grep -Fq '::EvalAttached {sdltk textinput 1}' "$tmpdir/console.tcl" || {
  echo "Numeric SDL text-input fallback is missing." >&2
  exit 1
}
if grep -Fq '::sdltk textinput' "$tmpdir/console.tcl"; then
  echo "Console handler incorrectly calls sdltk inside the Console interpreter." >&2
  exit 1
fi
if grep -Fq 'sdltk textinput 1 $x $y' "$tmpdir/text.tcl" "$tmpdir/console.tcl"; then
  echo "Invalid numeric SDL textinput flag is present." >&2
  exit 1
fi
grep -Fq 'bind Console <Button-1>' "$tmpdir/console.tcl" || {
  echo "Dedicated Console touch binding is missing." >&2
  exit 1
}
grep -Fq 'after idle [list ::tk::ConsoleTextInput %W]' "$tmpdir/console.tcl" || {
  echo "Console touch binding does not trigger the keyboard request." >&2
  exit 1
}

"$APKSIGNER" verify --verbose "$APK"
echo "Verified signed Tcl/Tk 9.1.0 APK ($native_count arm64 native libraries)."
sha256sum "$APK"
