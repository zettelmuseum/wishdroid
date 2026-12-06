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

grep -qx 'classes2.dex' "$entries" || {
  echo "Dedicated Android Tcl file opener dex is missing." >&2
  exit 1
}
unzip -p "$APK" classes2.dex > "$tmpdir/classes2.dex"
strings "$tmpdir/classes2.dex" | grep -Fq 'Ltk/tcl/wish/WishFileOpenActivity;' || {
  echo "WishFileOpenActivity class is missing from classes2.dex." >&2
  exit 1
}

for path in assets/tcl9.1/ assets/sdl2tk9.1/ lib/arm64-v8a/; do
  grep -q "^$path" "$entries" || {
    echo "Required APK content is missing: $path" >&2
    exit 1
  }
done

native_count="$(grep -Ec '^lib/arm64-v8a/[^/]+\.so$' "$entries" || true)"
if [[ "$native_count" != "85" ]]; then
  echo "Unexpected arm64 native library count: $native_count (expected 85: 84 upstream plus WishDroid shim)." >&2
  exit 1
fi

unzip -p "$APK" assets/sdl2tk9.1/text.tcl > "$tmpdir/text.tcl"
unzip -p "$APK" assets/sdl2tk9.1/entry.tcl > "$tmpdir/entry.tcl"
unzip -p "$APK" assets/sdl2tk9.1/ttk/entry.tcl > "$tmpdir/ttk-entry.tcl"
unzip -p "$APK" assets/sdl2tk9.1/console.tcl > "$tmpdir/console.tcl"
unzip -p "$APK" assets/sdl2tk9.1/tk.tcl > "$tmpdir/tk.tcl"
unzip -p "$APK" assets/sdl2tk9.1/msgbox.tcl > "$tmpdir/msgbox.tcl"
unzip -p "$APK" lib/arm64-v8a/libtk.so > "$tmpdir/libtk.so"
unzip -p "$APK" lib/arm64-v8a/libwishdroid_sdlinit.so > "$tmpdir/libwishdroid_sdlinit.so"


grep -q 'proc ::tk::TextSetInput {w}' "$tmpdir/text.tcl" || {
  echo "Tk Text SDL input helper is missing." >&2
  exit 1
}
grep -Fq 'catch {::sdltk textinput on $x $y}' "$tmpdir/text.tcl" || {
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
grep -Fq '::sdltk textinput on $x $y' "$tmpdir/console.tcl" || {
  echo "Console tap handler does not call the registered SDL command." >&2
  exit 1
}
grep -Fq 'load libwishdroid_sdlinit.so Wishdroid_sdlinit' "$tmpdir/tk.tcl" || {
  echo "Tk startup does not load the SDL command registration shim." >&2
  exit 1
}
grep -Fq 'set ::tk::sdltk [expr {[llength [info commands ::sdltk]] > 0}]' "$tmpdir/tk.tcl" || {
  echo "Tk startup does not record SDL command registration state." >&2
  exit 1
}
grep -Fq 'proc ::wishdroid::FitRootWindow {}' "$tmpdir/tk.tcl" || {
  echo "Android root-window resize procedure is missing." >&2
  exit 1
}
grep -Fq '::sdltk root 0 0' "$tmpdir/tk.tcl" || {
  echo "Android root-window resize does not request the device screen size." >&2
  exit 1
}
grep -Fq '::sdltk viewport 0 0 $rootWidth $rootHeight' "$tmpdir/tk.tcl" || {
  echo "Android SDL viewport is not fitted to the resized root." >&2
  exit 1
}
grep -Fq 'after idle ::wishdroid::FitRootWindow' "$tmpdir/tk.tcl" || {
  echo "Android root resize is not performed immediately after Tk startup." >&2
  exit 1
}
grep -Fq 'after 600 ::wishdroid::FitRootWindow' "$tmpdir/tk.tcl" || {
  echo "Android root resize is not retried after the SDL surface is ready." >&2
  exit 1
}
grep -Fq 'proc ::tk::MessageBox {args}' "$tmpdir/msgbox.tcl" || {
  echo "WishDroid Android messagebox override is missing." >&2
  exit 1
}
grep -Fq 'button $window.buttons.$name' "$tmpdir/msgbox.tcl" || {
  echo "Android messagebox does not use classic Tk buttons." >&2
  exit 1
}
grep -Fq '::tk::WishDroidMessageBoxFinish' "$tmpdir/msgbox.tcl" || {
  echo "Android messagebox close callback is missing." >&2
  exit 1
}
grep -Fq 'wm protocol $window WM_DELETE_WINDOW' "$tmpdir/msgbox.tcl" || {
  echo "Android messagebox window-close handler is missing." >&2
  exit 1
}
if grep -Fq 'EvalAttached {sdltk textinput' "$tmpdir/console.tcl"; then
  echo "Console keyboard tap incorrectly forwards the SDL command to consoleinterp." >&2
  exit 1
fi

if ! readelf --dyn-syms -W "$tmpdir/libtk.so" | grep -Eq '[[:space:]]TkInitSdltkCmd$'; then
  echo "Bundled libtk.so does not export TkInitSdltkCmd." >&2
  exit 1
fi
if ! readelf --dyn-syms -W "$tmpdir/libtk.so" | grep -Eq '[[:space:]]Tk_MainWindow$'; then
  echo "Bundled libtk.so does not export Tk_MainWindow." >&2
  exit 1
fi
readelf -d "$tmpdir/libwishdroid_sdlinit.so" | grep -Fq 'Shared library: [libtk.so]' || {
  echo "SDL registration shim is not linked against the APK's libtk.so." >&2
  exit 1
}
load_alignments="$(readelf -lW "$tmpdir/libwishdroid_sdlinit.so" | awk '$1 == "LOAD" {print $NF}')"
if [[ -z "$load_alignments" ]]; then
  echo "SDL registration shim has no ELF LOAD segments." >&2
  exit 1
fi
for alignment in $load_alignments; do
  if (( alignment < 0x4000 )); then
    echo "SDL registration shim LOAD alignment is below 16 KiB: $alignment" >&2
    exit 1
  fi
done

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
