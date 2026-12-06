# WishDroid — Tcl/Tk 9.1.0 for Android

WishDroid packages an Android **wish** interpreter with Tcl 9.1.0 and Tk 9.1.0.
The GUI is provided by AndroWish's SDL2/AGG backend, so this is a real Tk
interpreter with windows and widgets, not a command-line-only Tcl shell.

## Current app

- **Tcl:** 9.1.0
- **Tk:** 9.1.0
- **Android package:** tk.tcl.wish.tcl91
- **ABI:** arm64-v8a only
- **Minimum Android:** API 21
- **Target Android:** API 36
- **Native libraries:** 85 (84 upstream + one small WishDroid shim)
- **Upstream build:** AndroWish Tcl/Tk 9.1.0, release v1.0b2

The app opens to an interactive Tcl console. Tk scripts can create native
SDL-backed windows and standard Tk widgets.

Android file managers can open `.tcl` and `.wish` files directly with
WishDroid. Use **Open with → WishDroid** (or set it as the default app).
A small dedicated Android activity receives `ACTION_VIEW` and `ACTION_SEND`
intents. For `content://` URIs it copies the supplied stream into the app's
private cache and passes that real path to the existing AndroWish interpreter.
For readable `file://` URIs it passes the original path directly.

If Android blocks a direct shared-storage path, WishDroid opens the system
**All files access** settings. The user must enable this special access; Android
does not allow the app to grant it silently. This permission is not needed for
content-provider URIs that grant WishDroid read access. No separate editor or
file browser is added.

## Android soft-keyboard fix

The pinned upstream APK contains the SDL backend and the native
`TkInitSdltkCmd` initializer, but its Tk 9.1 generic command table omitted
the lazy-initialization entry that exposes the Tcl command `sdltk`. The
native function was therefore present in `libtk.so`, but no Tcl interpreter
registered the command.

WishDroid builds a tiny ARM64 companion library, linked against the APK's
existing `libtk.so`. During `tk.tcl` startup it calls
`TkInitSdltkCmd` with the current Tk main window, matching the original
`PASSMAINWINDOW` registration contract. This registers the real SDL command
ensemble; it does not emulate or replace the SDL keyboard backend.

The Tk Text, Entry, Ttk Entry and interactive Console handlers then call
`sdltk textinput on x y` directly in the interpreter that owns their Tk
widgets. The Console tap handler does not route this native GUI request
through the prompt interpreter.

The APK verifier checks the native symbols, the helper's `libtk.so`
dependency, 16 KiB ELF LOAD alignment, startup registration and the Tcl
event bindings. These are packaging checks; actual keyboard display still
requires confirmation on an Android device.

## Get the APK

Run **Actions → Android package** in this repository. Download the artifact
wishdroid-tcltk-9.1.0-arm64-fileopen from the successful workflow run.

**First installation of this patched build:** it is signed with the WishDroid
CI key, not the original upstream release key. Android therefore will not
install it as an update over the original tk.tcl.wish.tcl91 APK. Uninstall
the previous upstream-signed copy first, then install this artifact. Main
branch builds reuse the signing key stored in the GitHub Actions cache, so
subsequent builds can update the patched installation while that cache remains
available.

## Build provenance and caching

The upstream Tcl/Tk 9.1.0 Android port is
[johnbuckman/androwish-tcl91](https://github.com/johnbuckman/androwish-tcl91).
That public repository contains the port documentation and native build
configuration, but not the complete AndroWish/Tcl/Tk source build tree.

This workflow does **not** compile the Tcl/Tk interpreter or SDL backend from
source. It checksum-verifies the upstream-built APK, compiles one small ARM64
registration shim against the already-built `libtk.so`, patches the Tcl/Tk
script assets, aligns and signs the result, and verifies the APK signature,
native symbols and payload. It caches the pinned upstream APK, Android
build-tools, Android NDK r27d and the CI signing key. Before each build, it
deletes all previous workflow artifacts to stay within GitHub's artifact-storage limit.

## Known upstream limitations

This is upstream beta release 1.0b2. The upstream release notes report that
some optional packages still do not load (including nsf/nx/XOTcl, Itcl/Itk,
Thread, Tclx, Ffidl and Tix); some other extensions still have Tcl 9
int*/Tcl_Size* compatibility issues. Tktable is disabled. See the
[upstream release notes](https://github.com/johnbuckman/androwish-tcl91/releases/tag/v1.0b2).

## Source and licenses

WishDroid is a distribution/patch wrapper around the upstream app, not a claim
of authorship of AndroWish or Tcl/Tk. See the upstream project's
[license and notices](https://github.com/johnbuckman/androwish-tcl91).
