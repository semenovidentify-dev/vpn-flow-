"""Scale the approved monochrome portal cat without changing its path."""
def vector(d):
    # Original ink bounds x45..285, y66..262; 1.2x yields x16..304,
    # y42.4..277.6 in the original 320-unit viewport.
    return f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="320" android:viewportHeight="320">
    <group android:scaleX="1.2" android:scaleY="1.2" android:translateX="-38" android:translateY="-36.8">
        <path android:fillColor="#FFFFFFFF" android:fillType="evenOdd" android:pathData="{d}"/>
    </group>
</vector>
'''
