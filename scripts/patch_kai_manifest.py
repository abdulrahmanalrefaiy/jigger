from pathlib import Path
import sys

p = Path(sys.argv[1])
t = p.read_text(encoding="utf-8")
perms = [
    '<uses-permission android:name="android.permission.INTERNET" />',
    '<uses-permission android:name="android.permission.RECORD_AUDIO" />',
    '<uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />',
    '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />',
]
ins = "\n    ".join(x for x in perms if x not in t)
if ins:
    t = t.replace("<application", ins + "\n    <application", 1)
    p.write_text(t, encoding="utf-8")
print("OK: patched", p)
