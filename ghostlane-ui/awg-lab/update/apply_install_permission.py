#!/usr/bin/env python3
"""This private sideload-only RC may request Android's user-approved installer.
Keep the Play flavor's broad package visibility restriction and all other
components. Never bypass Android installation consent."""
import pathlib,sys
p=pathlib.Path(sys.argv[1])/"androidApp/src/play/AndroidManifest.xml"
s=p.read_text()
old='''    <uses-permission
        android:name="android.permission.REQUEST_INSTALL_PACKAGES"
        tools:node="remove" />
'''
assert s.count(old)==1,"unexpected Play manifest"
s=s.replace(old,'''    <!-- Private side-by-side AWG RC: allow explicit package installation prompt.
         Original Play release and package visibility policy remain untouched. -->
''',1)
assert 'android:name="android.permission.QUERY_ALL_PACKAGES"' in s
p.write_text(s)
print("AWG_RC_USER_APPROVED_INSTALL_PERMISSION_APPLIED")
