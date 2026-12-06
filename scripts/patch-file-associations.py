#!/usr/bin/env python3
"""Add robust Android intent filters for opening Tcl/Wish files."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

manifest = Path(sys.argv[1])
tree = ET.parse(manifest)
root = tree.getroot()
A = "{http://schemas.android.com/apk/res/android}"
application = root.find("application")
if application is None:
    raise SystemExit("AndroidManifest.xml has no application element")

permission = "android.permission.MANAGE_EXTERNAL_STORAGE"
if not any(x.tag == "uses-permission" and x.get(A + "name") == permission
           for x in root.findall("uses-permission")):
    root.insert(list(root).index(application),
                ET.Element("uses-permission", {A + "name": permission}))

activity_name = "tk.tcl.wish.WishFileOpenActivity"
opener = next((x for x in application.findall("activity")
               if x.get(A + "name") == activity_name), None)
if opener is None:
    opener = ET.SubElement(application, "activity", {
        A + "name": activity_name,
        A + "exported": "true",
        A + "excludeFromRecents": "true",
        A + "theme": "@android:style/Theme.Translucent.NoTitleBar",
    })
else:
    for old_filter in list(opener.findall("intent-filter")):
        opener.remove(old_filter)

def add_filter(action, scheme=None, mime=None, pattern=None):
    f = ET.SubElement(opener, "intent-filter")
    ET.SubElement(f, "action", {A + "name": action})
    ET.SubElement(f, "category", {
        A + "name": "android.intent.category.DEFAULT"
    })
    attrs = {}
    if scheme is not None:
        attrs[A + "scheme"] = scheme
    if mime is not None:
        attrs[A + "mimeType"] = mime
    if pattern is not None:
        attrs[A + "pathPattern"] = pattern
    ET.SubElement(f, "data", attrs)

# Android pathPattern uses a simple glob. A single backslash escapes the dot.
extensions = tuple(".*" + chr(92) + "." + ext for ext in ("tcl", "wish"))
for scheme in ("file", "content"):
    for pattern in extensions:
        add_filter("android.intent.action.VIEW", scheme=scheme, pattern=pattern)
        # Some file managers attach a MIME type even to file:// intents.
        for mime in ("text/plain", "application/x-tcl", "application/octet-stream"):
            add_filter("android.intent.action.VIEW", scheme=scheme,
                       mime=mime, pattern=pattern)

# Providers often omit the filename extension from content URIs. These MIME
# fallbacks are deliberately limited to common text/script MIME types.
for mime in ("text/plain", "text/*", "application/x-tcl",
             "application/octet-stream"):
    add_filter("android.intent.action.VIEW", scheme="content", mime=mime)
    add_filter("android.intent.action.SEND", mime=mime)

ET.indent(tree, space="    ")
tree.write(manifest, encoding="utf-8", xml_declaration=True)
print("Added corrected .tcl/.wish path patterns and MIME fallbacks.")
