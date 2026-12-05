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
- **Native libraries:** 84
- **Upstream build:** AndroWish Tcl/Tk 9.1.0, release v1.0b2

The app opens to an interactive Tcl console. Tk scripts can create native
SDL-backed windows and standard Tk widgets.

## Android soft-keyboard fix

The upstream APK shipped Tk 9.1's stock text.tcl, entry.tcl and
ttk/entry.tcl scripts without the SDL text-input callbacks used by the
Android backend. A tap could move the Tk insertion cursor and set focus, but
never called sdltk textinput, so Android's on-screen keyboard was not asked
to appear.

The Tk Console needs one additional detail: Tk implements it in a separate Tcl
interpreter. The sdltk command is registered in the app's main interpreter,
not in the Console interpreter. The patched TextSetInput helper therefore
detects Tk's ::EvalAttached bridge and forwards the keyboard request, including
the insertion-cursor coordinates, to the main interpreter. Ordinary Tk Text,
Entry and Ttk Entry widgets continue to call sdltk directly.

The APK verifier checks both sides of this bridge: the forwarding call in
text.tcl and the EvalAttached alias in console.tcl. This is a static
packaging check; the final soft-keyboard behavior still needs confirmation on
the Android device.

## Get the APK

Run **Actions → Android package** in this repository. Download the artifact
wishdroid-tcltk-9.1.0-arm64-imefix from the successful workflow run.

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

This workflow does **not** claim to compile the native interpreter from source.
It checksum-verifies the upstream-built APK, patches the Tcl/Tk script assets,
aligns and signs the result, and verifies the APK signature and native payload.
It caches the pinned upstream APK, Android build-tools and the CI signing key.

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
