#!/usr/bin/env python3
"""Restore SDL soft-keyboard activation in Tk widgets and the separate Console."""
from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

APK = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if APK is None or not APK.is_file():
    raise SystemExit("usage: patch-ime.py path/to/wishdroid.apk")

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
    if {![llength [info commands ::EvalAttached]]} {
        catch {sdltk textinput on $x $y}
    }
}

"""

CONSOLE_INPUT = """# The interactive Console runs in its own Tcl interpreter.
# EvalAttached executes a script in the application's interpreter, where the
# AndroWish sdltk command and SDL backend are registered.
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

    if {![llength [info commands ::EvalAttached]]} {
        puts stderr "WishDroid: Console keyboard request failed: EvalAttached bridge is unavailable"
        return
    }

    if {[catch {::EvalAttached {info commands sdltk}} commands]} {
        puts stderr "WishDroid: Console keyboard request failed: attached-interpreter probe failed: $commands"
        return
    }
    if {![llength $commands]} {
        set sdlFlag "unknown"
        catch {set sdlFlag [::EvalAttached {expr {[info exists ::tk::sdltk] && $::tk::sdltk}}]}
        puts stderr "WishDroid: Console keyboard request failed: attached interpreter has no sdltk command (SDL backend flag: $sdlFlag)"
        return
    }

    if {[catch {::EvalAttached {sdltk textinput on}} firstError]} {
        if {[catch {::EvalAttached {sdltk textinput 1}} secondError]} {
            puts stderr "WishDroid: Console keyboard request failed: textinput on: $firstError; textinput 1: $secondError"
        }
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

print("Installed SDL keyboard hooks in Tk Text, Entry, TEntry and Console.")
