#!/usr/bin/env python3
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
A = "{http://schemas.android.com/apk/res/android}"
permission = "android.permission.MANAGE_EXTERNAL_STORAGE"
assert any(x.tag == "uses-permission" and x.get(A+"name") == permission
           for x in root.findall("uses-permission")), "MANAGE_EXTERNAL_STORAGE missing"

app = root.find("application")
assert app is not None, "application missing"
name = "tk.tcl.wish.WishFileOpenActivity"
activity = next((x for x in app.findall("activity")
                 if x.get(A+"name") == name), None)
assert activity is not None, "WishFileOpenActivity missing"
assert activity.get(A+"exported") == "true", "file opener must be exported"
filters = activity.findall("intent-filter")

def has(action, scheme=None, mime=None, pattern=None):
    for f in filters:
        if not any(x.get(A+"name") == action for x in f.findall("action")):
            continue
        for d in f.findall("data"):
            if scheme is not None and d.get(A+"scheme") != scheme:
                continue
            if mime is not None and d.get(A+"mimeType") != mime:
                continue
            if pattern is not None and d.get(A+"pathPattern") != pattern:
                continue
            return True
    return False

# This exact spelling is significant: one backslash escapes the dot in
# Android's simple-glob pathPattern syntax.
for scheme in ("file", "content"):
    for ext in ("tcl", "wish"):
        pattern = ".*" + chr(92) + "." + ext
        assert has("android.intent.action.VIEW", scheme=scheme, pattern=pattern), (scheme, ext)
        for mime in ("text/plain", "application/x-tcl", "application/octet-stream"):
            assert has("android.intent.action.VIEW", scheme=scheme,
                       mime=mime, pattern=pattern), (scheme, mime, ext)

for mime in ("text/plain", "text/*", "application/x-tcl", "application/octet-stream"):
    assert has("android.intent.action.VIEW", scheme="content", mime=mime), ("VIEW", mime)
    assert has("android.intent.action.SEND", mime=mime), ("SEND", mime)

print("Verified exact Android .tcl/.wish path patterns, MIME variants and storage permission.")
