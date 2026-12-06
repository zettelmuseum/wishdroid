#!/usr/bin/env python3
"""Add Android file associations to the existing AndroWish launcher."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

manifest = Path(sys.argv[1])
tree = ET.parse(manifest)
root = tree.getroot()
A = "{http://schemas.android.com/apk/res/android}"
# Android 11+ special access: lets the app read shared-storage paths directly.
# The user must still enable this in Android Settings; it cannot be granted silently.
permission = "android.permission.MANAGE_EXTERNAL_STORAGE"
if not any(x.tag == "uses-permission" and x.get(A + "name") == permission
           for x in root.findall("uses-permission")):
    node = ET.Element("uses-permission", {A + "name": permission})
    app_index = list(root).index(root.find("application"))
    root.insert(app_index, node)

application = root.find("application")
if application is None:
    raise SystemExit("AndroidManifest.xml has no application element")

launcher = None
for activity in application.findall("activity"):
    name = activity.get(A + "name", "")
    if name.endswith("AndroWishLauncher"):
        launcher = activity
        break
if launcher is None:
    raise SystemExit("Existing AndroWishLauncher activity was not found")
if launcher.get(A + "exported") != "true":
    raise SystemExit("AndroWishLauncher is not exported; cannot receive file intents")

def add_filter(action, scheme=None, mime=None, patterns=()):
    f = ET.SubElement(launcher, "intent-filter")
    ET.SubElement(f, "action", {A + "name": action})
    ET.SubElement(f, "category", {A + "name": "android.intent.category.DEFAULT"})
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

# File managers using file:// URIs.
for ext in ("tcl", "wish"):
    add_filter("android.intent.action.VIEW", scheme="file",
               patterns=(r".*\." + ext,))
# Modern Android file managers normally grant a content:// URI instead.
for ext in ("tcl", "wish"):
    add_filter("android.intent.action.VIEW", scheme="content",
               mime="text/plain", patterns=(r".*\." + ext,))
    add_filter("android.intent.action.VIEW", scheme="content",
               patterns=(r".*\." + ext,))
# Providers often report Tcl files as plain text and expose no usable filename
# in the content URI. Keep a MIME-only fallback in addition to extension filters.
add_filter("android.intent.action.VIEW", scheme="content", mime="text/plain")
add_filter("android.intent.action.SEND", mime="text/plain")

# Explicit Tcl MIME type for share/open-with providers.
add_filter("android.intent.action.VIEW", scheme="content", mime="application/x-tcl")
add_filter("android.intent.action.SEND", mime="application/x-tcl")

ET.indent(tree, space="    ")
tree.write(manifest, encoding="utf-8", xml_declaration=True)
print("Added .tcl/.wish VIEW associations and application/x-tcl SEND association to AndroWishLauncher.")
