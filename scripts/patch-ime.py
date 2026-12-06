#!/usr/bin/env python3
"""Restore SDL soft-keyboard activation in Tk widgets and the separate Console."""
from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

APK = Path(sys.argv[1]) if len(sys.argv) > 1 else None
HELPER_SO = Path(sys.argv[2]) if len(sys.argv) > 2 else None
if APK is None or not APK.is_file() or HELPER_SO is None or not HELPER_SO.is_file():
    raise SystemExit("usage: patch-ime.py path/to/wishdroid.apk path/to/libwishdroid_sdlinit.so")

HELPER_SO_PATH = "lib/arm64-v8a/libwishdroid_sdlinit.so"

HELPER = """# TextSetInput -- activate SDL text input for ordinary app widgets.
# Tk's interactive Console runs in a separate Tcl interpreter and is handled
# by the explicit Console binding in console.tcl.
proc ::tk::TextSetInput {w} {
    if {"SdlTkNoTextInput" in [bindtags $w]} {
        return
    }
    if {[catch {
        lassign [$w bbox insert] x y
        incr x [winfo rootx $w]
        incr y [winfo rooty $w]
    }]} {
        lassign [winfo pointerxy $w] x y
    }
    if {[llength [info commands ::sdltk]]} {
        catch {::sdltk textinput on $x $y}
    }
}

"""

CONSOLE_INPUT = """# The Console widget and its binding belong to the Tk application interpreter.
# Registering sdltk in this interpreter lets the tap handler call the SDL
# backend directly; EvalAttached is for evaluating prompt commands elsewhere.
proc ::tk::ConsoleTextInput {w} {
    if {"SdlTkNoTextInput" in [bindtags $w]} {
        return
    }
    if {[catch {
        lassign [$w bbox insert] x y
        incr x [winfo rootx $w]
        incr y [winfo rooty $w]
    }]} {
        lassign [winfo pointerxy $w] x y
    }
    if {![llength [info commands ::sdltk]]} {
        puts stderr "WishDroid: Console keyboard request failed: sdltk was not registered during Tk startup"
        return
    }
    if {[catch {::sdltk textinput on $x $y} err]} {
        puts stderr "WishDroid: Console keyboard request failed: $err"
    }
}

"""

SDL_INIT = """# WishDroid: this Tk 9.1 SDL graft contains TkInitSdltkCmd in libtk.so,
# but its generic Tk command table omitted the lazy-init entry for sdltk.
# Register the existing native command with the current Tk main window.
if {![llength [info commands ::sdltk]]} {
    if {[catch {load libwishdroid_sdlinit.so Wishdroid_sdlinit} sdlInitError]} {
        puts stderr "WishDroid: SDL command registration failed: $sdlInitError"
    }
}
set ::tk::sdltk [expr {[llength [info commands ::sdltk]] > 0}]

# Fit oversized Tk applications to the Android display using AndroWish's
# viewport API. Keep applications which explicitly change the viewport in
# control; only adjust the initial/default viewport.
namespace eval ::wishdroid {
    variable initialViewport ""
    variable automaticViewport ""
    variable viewportTimer ""
}
if {$::tk::sdltk && ![catch {::sdltk viewport} ::wishdroid::initialViewport]} {
    proc ::wishdroid::FitViewport {} {
        variable initialViewport
        variable automaticViewport
        if {![winfo exists .] || ![llength [info commands ::sdltk]]} {
            return
        }
        if {[catch {::sdltk viewport} current]} {
            return
        }
        if {$current ne $initialViewport && $current ne $automaticViewport} {
            return
        }
        # The root window is the SDL virtual desktop. Map its complete
        # current extent to the physical Android display; this handles both
        # oversized and undersized root geometries without changing Tk widgets.
        set rootWidth [winfo width .]
        set rootHeight [winfo height .]
        if {$rootWidth < 2 || $rootHeight < 2} {
            set rootWidth [winfo reqwidth .]
            set rootHeight [winfo reqheight .]
        }
        if {$rootWidth < 2 || $rootHeight < 2} {
            return
        }
        if {[catch {
            ::sdltk viewport 0 0 $rootWidth $rootHeight
        } err]} {
            puts stderr "WishDroid: automatic viewport fit failed: $err"
            return
        }
        if {[catch {::sdltk viewport} automaticViewport]} {
            set automaticViewport ""
        }
    }
    proc ::wishdroid::ScheduleViewportFit {} {
        variable viewportTimer
        if {$viewportTimer ne ""} {
            after cancel $viewportTimer
        }
        set viewportTimer [after 250 ::wishdroid::FitViewport]
    }
    bind . <Configure> +::wishdroid::ScheduleViewportFit
    after 750 ::wishdroid::FitViewport
}

"""


def replace_once(data: bytes, old: str, new: str, label: str) -> bytes:
    old_bytes = old.encode("utf-8")
    count = data.count(old_bytes)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one patch anchor, found {count}")
    return data.replace(old_bytes, new.encode("utf-8"), 1)


with zipfile.ZipFile(APK, "r") as source:
    required = {
        "assets/sdl2tk9.1/text.tcl",
        "assets/sdl2tk9.1/entry.tcl",
        "assets/sdl2tk9.1/ttk/entry.tcl",
        "assets/sdl2tk9.1/console.tcl",
        "assets/sdl2tk9.1/tk.tcl",
    }
    missing = required - set(source.namelist())
    if missing:
        raise SystemExit("APK is missing Tk scripts: " + ", ".join(sorted(missing)))

    text = source.read("assets/sdl2tk9.1/text.tcl")
    text = replace_once(
        text,
        "proc ::tk::TextButton1 {w x y} {\n",
        HELPER + "proc ::tk::TextButton1 {w x y} {\n",
        "text.tcl helper insertion",
    )
    text = replace_once(
        text,
        "    focus $w\n    if {[$w cget -autoseparators]} {\n",
        "    focus $w\n    ::tk::TextSetInput $w\n    if {[$w cget -autoseparators]} {\n",
        "text.tcl TextButton1",
    )

    entry = source.read("assets/sdl2tk9.1/entry.tcl")
    entry = replace_once(
        entry,
        '    if {"disabled" ne [$w cget -state]} {\n\tfocus $w\n    }\n}\n\n# ::tk::EntryMouseSelect',
        '    if {"disabled" ne [$w cget -state]} {\n\tfocus $w\n\tif {"readonly" ne [$w cget -state]} {\n\t    ::tk::TextSetInput $w\n\t}\n    }\n}\n\n# ::tk::EntryMouseSelect',
        "entry.tcl EntryButton1",
    )

    ttk_entry = source.read("assets/sdl2tk9.1/ttk/entry.tcl")
    ttk_entry = replace_once(
        ttk_entry,
        "    $w instate !disabled { focus $w }\n",
        "    $w instate !disabled { focus $w }\n    $w instate {!disabled !readonly} { ::tk::TextSetInput $w }\n",
        "ttk/entry.tcl Press",
    )

    tk = source.read("assets/sdl2tk9.1/tk.tcl")
    tk = replace_once(
        tk,
        "}\n# and a ::ttk namespace\n",
        "}\n\n" + SDL_INIT + "# and a ::ttk namespace\n",
        "tk.tcl SDL command registration",
    )
    tk = replace_once(
        tk,
        "    grab release $grab\n    if {[winfo exists $grab]} {",
        "    # SDL/Android may reject a virtual-window grab. The messagebox\n"
        "    # button can still complete its vwait; a failed release must not\n"
        "    # abort cleanup before the dialog is destroyed.\n"
        "    if {[llength [info commands ::sdltk]]} {\n"
        "        catch {grab release $grab}\n"
        "    } else {\n"
        "        grab release $grab\n"
        "    }\n"
        "    if {[winfo exists $grab]} {",
        "tk.tcl RestoreFocusGrab SDL cleanup",
    )

    console = source.read("assets/sdl2tk9.1/console.tcl")
    console = replace_once(
        console,
        "interp alias {} EvalAttached {} consoleinterp eval\n",
        "interp alias {} EvalAttached {} consoleinterp eval\n\n" + CONSOLE_INPUT,
        "console EvalAttached bridge",
    )
    console = replace_once(
        console,
        "    foreach ev [bind Text] {\n\tbind Console $ev [bind Text $ev]\n    }\n",
        "    foreach ev [bind Text] {\n\tbind Console $ev [bind Text $ev]\n    }\n"
        "    bind Console <Button-1> {\n"
        "\ttk::TextButton1 %W %x %y\n"
        "\tafter idle [list ::tk::ConsoleTextInput %W]\n"
        "\t%W tag remove sel 0.0 end\n"
        "    }\n",
        "console ConsoleBind Button-1",
    )

    patched = {
        "assets/sdl2tk9.1/tk.tcl": tk,
        "assets/sdl2tk9.1/text.tcl": text,
        "assets/sdl2tk9.1/entry.tcl": entry,
        "assets/sdl2tk9.1/ttk/entry.tcl": ttk_entry,
        "assets/sdl2tk9.1/console.tcl": console,
    }

    fd, temp_name = tempfile.mkstemp(
        prefix=APK.name + ".", suffix=".tmp", dir=str(APK.parent)
    )
    os.close(fd)
    try:
        helper_data = HELPER_SO.read_bytes()
        if len(helper_data) < 20 or helper_data[:4] != bytes((0x7F, 0x45, 0x4C, 0x46)):
            raise SystemExit("SDL registration helper is not an ELF shared library")
        if helper_data[4] != 2 or helper_data[5] != 1 or int.from_bytes(helper_data[18:20], "little") != 183:
            raise SystemExit("SDL registration helper must be little-endian ELF64 AArch64")
        if HELPER_SO_PATH in source.namelist():
            raise SystemExit(f"APK already contains {HELPER_SO_PATH}")

        with zipfile.ZipFile(temp_name, "w") as destination:
            for info in source.infolist():
                data = patched.get(info.filename)
                if data is None:
                    data = source.read(info.filename)
                destination.writestr(info, data)
            helper_info = zipfile.ZipInfo(HELPER_SO_PATH)
            helper_info.compress_type = zipfile.ZIP_STORED
            helper_info.external_attr = (0o100755 & 0xFFFF) << 16
            destination.writestr(helper_info, helper_data)

        with zipfile.ZipFile(temp_name, "r") as check:
            bad = check.testzip()
            if bad is not None:
                raise SystemExit(f"APK ZIP validation failed at {bad}")
            for path, expected in patched.items():
                if check.read(path) != expected:
                    raise SystemExit(f"APK patch verification failed for {path}")
            if check.read(HELPER_SO_PATH) != helper_data:
                raise SystemExit("APK SDL registration helper verification failed")

        os.replace(temp_name, APK)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

print("Registered the native SDL Tcl command and installed Tk text-input hooks.")
