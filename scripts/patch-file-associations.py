#!/usr/bin/env python3
"""Add a dedicated Android activity for opening Tcl/Wish files."""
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
    node = ET.Element("uses-permission", {A + "name": permission})
    root.insert(list(root).index(application), node)

activity_name = "tk.tcl.wish.WishFileOpenActivity"
opener = next((x for x in application.findall("activity")
               if x.get(A + "name") == activity_name), None)
if opener is None:
    opener = ET.SubElement(application, "activity", {
        A + "name": activity_name,
        A + "exported": "true",
        A + "noHistory": "true",
        A + "excludeFromRecents": "true",
        A + "theme": "@android:style/Theme.Translucent.NoTitleBar",
    })
else:
    for old_filter in list(opener.findall("intent-filter")):
        opener.remove(old_filter)

def add_filter(action, scheme=None, mime=None, patterns=()):
    f = ET.SubElement(opener, "intent-filter")
    ET.SubElement(f, "action", {A + "name": action})
    ET.SubElement(f, "category", {
        A + "name": "android.intent.category.DEFAULT"
    })
    data = {}
    if scheme:
        data[A + "scheme"] = scheme
    if mime:
        data[A + "mimeType"] = mime
    if not patterns:
        ET.SubElement(f, "data", data)
    else:
        for pattern in patterns:
            attrs = dict(data)
            attrs[A + "pathPattern"] = pattern
            ET.SubElement(f, "data", attrs)

# File managers that expose filesystem paths.
for ext in ("tcl", "wish"):
    add_filter("android.intent.action.VIEW", scheme="file",
               patterns=(r".*\\." + ext,))

# Modern Android providers expose content:// URIs and commonly label scripts
# as plain text rather than application/x-tcl.
for ext in ("tcl", "wish"):
    add_filter("android.intent.action.VIEW", scheme="content",
               mime="text/plain", patterns=(r".*\\." + ext,))
    add_filter("android.intent.action.VIEW", scheme="content",
               patterns=(r".*\\." + ext,))

add_filter("android.intent.action.VIEW", scheme="content", mime="text/plain")
add_filter("android.intent.action.SEND", mime="text/plain")
add_filter("android.intent.action.VIEW", scheme="content", mime="application/x-tcl")
add_filter("android.intent.action.SEND", mime="application/x-tcl")

ET.indent(tree, space="    ")
tree.write(manifest, encoding="utf-8", xml_declaration=True)
print("Added WishFileOpenActivity with .tcl/.wish VIEW and text/Tcl SEND associations.")
