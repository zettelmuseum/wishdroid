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

ANDROID_MESSAGEBOX = "# WishDroid Android message box implementation.\n# SDL's framebuffer backend does not provide reliable Tk modal grabs and\n# Ttk button hit handling for virtual toplevels. Use classic Tk buttons,\n# avoid grab/vwait cleanup coupling, and provide an in-dialog close control.\nproc ::tk::WishDroidMessageBoxFinish {resultVar result window} {\n    if {[winfo exists $window]} {\n        catch {destroy $window}\n    }\n    uplevel #0 [list set $resultVar $result]\n}\n\nproc ::tk::WishDroidMessageBoxDestroyed {window resultVar cancel actual} {\n    if {$actual eq $window && [uplevel #0 [list info exists $resultVar]]} {\n        if {[uplevel #0 [list set $resultVar]] eq \"__wishdroid_pending__\"} {\n            uplevel #0 [list set $resultVar $cancel]\n        }\n    }\n}\n\nproc ::tk::MessageBox {args} {\n    variable WishDroidMessageBoxSerial\n    if {![info exists WishDroidMessageBoxSerial]} {\n        set WishDroidMessageBoxSerial 0\n    }\n\n    array set opts {\n        -default \"\"\n        -detail \"\"\n        -icon info\n        -message \"\"\n        -parent .\n        -title \" \"\n        -type ok\n    }\n    if {[llength $args] % 2} {\n        return -code error \"value for [lindex $args end] missing\"\n    }\n    foreach {key value} $args {\n        if {![info exists opts($key)]} {\n            return -code error \"unknown option \\\"$key\\\"\"\n        }\n        set opts($key) $value\n    }\n    if {$opts(-icon) ni {info warning error question}} {\n        return -code error \"bad -icon value \\\"$opts(-icon)\\\"\"\n    }\n    if {![winfo exists $opts(-parent)]} {\n        return -code error \"bad window path name \\\"$opts(-parent)\\\"\"\n    }\n\n    switch -- $opts(-type) {\n        abortretryignore {\n            set names {abort retry ignore}\n            set labels {Abort Retry Ignore}\n            set cancel abort\n        }\n        ok {\n            set names {ok}\n            set labels {OK}\n            set cancel ok\n        }\n        okcancel {\n            set names {ok cancel}\n            set labels {OK Cancel}\n            set cancel cancel\n        }\n        retrycancel {\n            set names {retry cancel}\n            set labels {Retry Cancel}\n            set cancel cancel\n        }\n        yesno {\n            set names {yes no}\n            set labels {Yes No}\n            set cancel no\n        }\n        yesnocancel {\n            set names {yes no cancel}\n            set labels {Yes No Cancel}\n            set cancel cancel\n        }\n        default {\n            return -code error \"bad -type value \\\"$opts(-type)\\\"\"\n        }\n    }\n    if {$opts(-default) eq \"\"} {\n        set opts(-default) [lindex $names 0]\n    }\n    if {$opts(-default) ni $names} {\n        return -code error \"bad -default value \\\"$opts(-default)\\\"\"\n    }\n\n    set id [incr WishDroidMessageBoxSerial]\n    set window .__wishdroid_messagebox_$id\n    set resultVar ::tk::WishDroidMessageBoxResult($id)\n    set $resultVar __wishdroid_pending__\n\n    toplevel $window -class Dialog\n    wm title $window $opts(-title)\n    wm resizable $window 0 0\n    if {$opts(-parent) ne \".\"} {\n        catch {wm transient $window $opts(-parent)}\n    }\n\n    frame $window.header -bd 0\n    label $window.header.title -text $opts(-title) -anchor w\n    button $window.header.close -text \"X\" -width 3 \\\n        -command [list ::tk::WishDroidMessageBoxFinish $resultVar $cancel $window]\n    pack $window.header.title -side left -fill x -expand 1\n    pack $window.header.close -side right\n    pack $window.header -side top -fill x -padx 8 -pady 6\n\n    frame $window.content -bd 0\n    set wrap [expr {max(120, [winfo screenwidth .] - 48)}]\n    label $window.content.message -text $opts(-message) -justify left \\\n        -anchor nw -wraplength $wrap\n    pack $window.content.message -side top -fill both -expand 1 -padx 12 -pady 8\n    if {$opts(-detail) ne \"\"} {\n        label $window.content.detail -text $opts(-detail) -justify left \\\n            -anchor nw -wraplength $wrap\n        pack $window.content.detail -side top -fill x -padx 12 -pady 4\n    }\n    pack $window.content -side top -fill both -expand 1\n\n    frame $window.buttons -bd 0\n    foreach name $names labelText $labels {\n        button $window.buttons.$name -text $labelText -width 9 \\\n            -command [list ::tk::WishDroidMessageBoxFinish $resultVar $name $window]\n        pack $window.buttons.$name -side left -padx 6 -pady 8\n    }\n    pack $window.buttons -side bottom -fill x\n\n    wm protocol $window WM_DELETE_WINDOW \\\n        [list ::tk::WishDroidMessageBoxFinish $resultVar $cancel $window]\n    bind $window <Escape> \\\n        [list ::tk::WishDroidMessageBoxFinish $resultVar $cancel $window]\n    bind $window <Destroy> \\\n        [list ::tk::WishDroidMessageBoxDestroyed $window $resultVar $cancel %W]\n    bind $window <Return> \\\n        [list $window.buttons.$opts(-default) invoke]\n\n    update idletasks\n    set reqWidth [winfo reqwidth $window]\n    set reqHeight [winfo reqheight $window]\n    set screenWidth [winfo screenwidth $window]\n    set screenHeight [winfo screenheight $window]\n    set x [expr {max(0, ($screenWidth - $reqWidth) / 2)}]\n    set y [expr {max(0, ($screenHeight - $reqHeight) / 2)}]\n    wm geometry $window +$x+$y\n    wm deiconify $window\n    raise $window\n    focus $window.buttons.$opts(-default)\n\n    # No grab: touch events must be delivered to the visible classic buttons.\n    vwait $resultVar\n    set result [set $resultVar]\n    unset $resultVar\n    return $result\n}\n\n"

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

# Match the Tk root and SDL viewport to the Android framebuffer.
# Do this immediately after Tk initialization, then once more after the SDL
# surface has settled. Re-apply when Android reports a viewport/screen change.
namespace eval ::wishdroid {
    variable rootFitCount 0
}
if {$::tk::sdltk} {
    proc ::wishdroid::FitRootWindow {} {
        variable rootFitCount
        if {![winfo exists .] || ![llength [info commands ::sdltk]]} {
            return
        }
        if {[catch {::sdltk root 0 0} err]} {
            puts stderr "WishDroid: Android root resize failed: $err"
            return
        }
        if {[catch {::sdltk root} rootSize] || [llength $rootSize] != 2} {
            puts stderr "WishDroid: cannot query Android root size"
            return
        }
        lassign $rootSize rootWidth rootHeight
        if {$rootWidth < 2 || $rootHeight < 2} {
            puts stderr "WishDroid: invalid Android root size: $rootSize"
            return
        }
        update idletasks
        # Explicitly map the entire Tk root to the full SDL display. This is
        # needed on framebuffer devices where a Tk toplevel has no WM to
        # negotiate geometry with.
        if {[catch {
            ::sdltk viewport 0 0 $rootWidth $rootHeight
        } err]} {
            puts stderr "WishDroid: Android viewport fit failed: $err"
            return
        }
        update idletasks
        incr rootFitCount
        puts stderr "WishDroid: Android display fit #$rootFitCount root=$rootSize screen=[winfo screenwidth .]x[winfo screenheight .] window=[winfo width .]x[winfo height .]"
    }
    after idle ::wishdroid::FitRootWindow
    after 600 ::wishdroid::FitRootWindow
    bind . <<ViewportUpdate>> +{after idle ::wishdroid::FitRootWindow}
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
        "assets/sdl2tk9.1/msgbox.tcl",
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

    msgbox = source.read("assets/sdl2tk9.1/msgbox.tcl")
    if "WishDroid Android message box implementation" in msgbox.decode("utf-8"):
        raise SystemExit("WishDroid message box patch is already present")
    msgbox += b"\n" + ANDROID_MESSAGEBOX.encode("utf-8")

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
        "assets/sdl2tk9.1/msgbox.tcl": msgbox,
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
