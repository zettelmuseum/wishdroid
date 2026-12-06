#!/usr/bin/env python3
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
A = "{http://schemas.android.com/apk/res/android}"
permission = "android.permission.MANAGE_EXTERNAL_STORAGE"
assert any(x.tag == "uses-permission" and x.get(A+"name") == permission
           for x in root.findall("uses-permission")), "MANAGE_EXTERNAL_STORAGE missing"
app = root.find("application")
activity = next((x for x in app.findall("activity")
                if x.get(A+"name", "").endswith("AndroWishLauncher")), None)
assert activity is not None, "AndroWishLauncher missing"
filters = activity.findall("intent-filter")
def has(action, scheme=None, mime=None, pattern=None):
    for f in filters:
        if not any(x.get(A+"name") == action for x in f.findall("action")):
            continue
        for d in f.findall("data"):
            if scheme and d.get(A+"scheme") != scheme: continue
            if mime and d.get(A+"mimeType") != mime: continue
            if pattern and d.get(A+"pathPattern") != pattern: continue
            return True
    return False
for scheme in ("file", "content"):
    for ext in ("tcl", "wish"):
        pat = r".*\." + ext
        assert has("android.intent.action.VIEW", scheme=scheme, pattern=pat), (scheme, ext)
assert has("android.intent.action.VIEW", scheme="content", mime="text/plain")
assert has("android.intent.action.SEND", mime="text/plain")
assert has("android.intent.action.VIEW", scheme="content", mime="application/x-tcl")
assert has("android.intent.action.SEND", mime="application/x-tcl")
print("Verified Android .tcl/.wish VIEW and application/x-tcl SEND filters.")
