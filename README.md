# WishDroid — Tcl/Tk 9.1.0 for Android

WishDroid packages an Android **wish** interpreter with Tcl 9.1.0 and Tk 9.1.0.
The GUI is provided by AndroWish's SDL2/AGG backend, so this is a real Tk
interpreter with windows and widgets, not a command-line-only `tclsh`.

## Current app

- **Tcl:** 9.1.0
- **Tk:** 9.1.0
- **Android package:** `tk.tcl.wish.tcl91`
- **ABI:** `arm64-v8a` only
- **Minimum Android:** API 21
- **Target Android:** API 36
- **Native libraries:** 84
- **Upstream build:** AndroWish Tcl/Tk 9.1.0, release `v1.0b2`

The app opens to an interactive Tcl console. Tk scripts can create native
SDL-backed windows and standard Tk widgets. It installs alongside the original
AndroWish package.

## Get the APK

Run **Actions → Android package** in this repository. The workflow validates
the pinned upstream APK, then publishes it as the artifact
`wishdroid-tcltk-9.1.0-arm64`.

The workflow pins both the exact upstream release URL and SHA-256 digest. It
caches the APK itself, which is the only external build input in this
packaging workflow. A cache hit is still checksum- and ZIP-validated.

## Important build provenance

The upstream Tcl/Tk 9.1.0 Android port is
[ johnbuckman/androwish-tcl91 ](https://github.com/johnbuckman/androwish-tcl91).
That public repository contains the port documentation and native build
configuration, but not the complete AndroWish/Tcl/Tk source build tree. Its
documented build also depends on a manually prepared AndroWish SDL/Tk graft.

For that reason, this initial repository workflow **does not claim to compile
the native interpreter from source**. It reproducibly fetches and verifies the
upstream-built APK rather than presenting an incomplete source-build script as
a working build. The pinned release is the actual Android Tcl/Tk 9.1.0 app.

## Known upstream limitations

This is upstream beta release 1.0b2. The upstream release notes report that
some optional packages still do not load (including nsf/nx/XOTcl, Itcl/Itk,
Thread, Tclx, Ffidl and Tix); some other extensions still have Tcl 9
`int*`/ `Tcl_Size*` compatibility issues. Tktable is disabled. See the
[upstream release notes](https://github.com/johnbuckman/androwish-tcl91/releases/tag/v1.0b2).

## Source and licenses

WishDroid is a distribution/verification wrapper around the upstream app, not
a claim of authorship of AndroWish or Tcl/Tk. See the upstream project's
[license and notices](https://github.com/johnbuckman/androwish-tcl91).
