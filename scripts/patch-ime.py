#!/usr/bin/env python3
"""Restore SDL soft-keyboard activation in Tk 9.1 widgets and Console."""
from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

APK = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if APK is None or not APK.is_file():
    raise SystemExit("usage: patch-ime.py path/to/wishdroid.apk")

HELPER = """# TextSetInput -- tell the SDL backend that this text widget is ready for
# input. The Tk console runs in a separate Tcl interpreter, so its request
# must be forwarded through EvalAttached to the app interpreter.
proc ::tk::TextSetInput {w} {
    if {[focus] ne $w} {
        return
    }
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
    if {[llength [info commands ::EvalAttached]]} {
        catch {::EvalAttached [list sdltk textinput on $x $y]}
    } else {
        catch {sdltk textinput on $x $y}
    }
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
    }
    missing = required - set(source.namelist())
    if missing:
        raise SystemExit("APK is missing Tk scripts: " + ", ".join(sorted(missing)))

    console = source.read("assets/sdl2tk9.1/console.tcl")
    if b"interp alias {} EvalAttached {} consoleinterp eval" not in console:
        raise SystemExit(
            "Tk Console EvalAttached bridge is missing; refusing an unverified IME patch"
        )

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

    patched = {
        "assets/sdl2tk9.1/text.tcl": text,
        "assets/sdl2tk9.1/entry.tcl": entry,
        "assets/sdl2tk9.1/ttk/entry.tcl": ttk_entry,
    }

    fd, temp_name = tempfile.mkstemp(
        prefix=APK.name + ".", suffix=".tmp", dir=str(APK.parent)
    )
    os.close(fd)
    try:
        with zipfile.ZipFile(temp_name, "w") as destination:
            for info in source.infolist():
                data = patched.get(info.filename)
                if data is None:
                    data = source.read(info.filename)
                destination.writestr(info, data)

        with zipfile.ZipFile(temp_name, "r") as check:
            bad = check.testzip()
            if bad is not None:
                raise SystemExit(f"APK ZIP validation failed at {bad}")
            for path, expected in patched.items():
                if check.read(path) != expected:
                    raise SystemExit(f"APK patch verification failed for {path}")

        os.replace(temp_name, APK)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

print("Restored SDL keyboard activation in Tk Text, Entry, TEntry and Console.")
