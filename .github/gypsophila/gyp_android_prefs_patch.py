#!/usr/bin/env python3
# 满天星引擎：安卓产品 prefs 补丁
# 依据：真机基准页在满天星内核下缺 Vibration、WebCodecs 两项，且源码已核实原因——
#   dom.vibrator.enabled 全局默认 false；
#   dom.media.webcodecs.enabled 在 MOZ_WIDGET_ANDROID 下是 @IS_NIGHTLY_BUILD@，release 为 false。
# 做法：写进 mobile/android/app/geckoview-prefs.js（同一文件后写者生效）。
# 不做：蓝牙 / USB / NFC / File System Access / beforeinstallprompt —— Gecko 无这些实现。
import sys, pathlib

P = pathlib.Path("mobile/android/app/geckoview-prefs.js")
MARK = "GYP_ANDROID_PREFS"

BLOCK = """
// %s —— 满天星引擎安卓产品默认值
// 振动 API：源码默认关，安卓有 Vibrator HAL，可直接开
pref("dom.vibrator.enabled", true);
pref("dom.vibrator.max_vibrate_ms", 10000);
pref("dom.vibrator.max_vibrate_list_len", 128);
// WebCodecs：引擎有实现，但安卓 release 默认关，开出来
pref("dom.media.webcodecs.enabled", true);
pref("dom.media.webcodecs.image-decoder.enabled", true);
""" % MARK

def fail(m):
    print("GYP_ANDPREFS_RESULT FAIL " + m)
    sys.exit(1)

if not P.exists():
    fail("找不到 %s" % P)
else:
    s = P.read_text()
    if MARK in s:
        print("  已打过，跳过")
    else:
        if not s.endswith("\n"):
            s += "\n"
        s += BLOCK
        P.write_text(s)
        print("  追加 %d 行 prefs" % len(BLOCK.strip().splitlines()))

s = P.read_text()
ok = True
for name, cond in [
    ("振动已开", 'pref("dom.vibrator.enabled", true);' in s),
    ("WebCodecs 已开", 'pref("dom.media.webcodecs.enabled", true);' in s),
    ("标识存在", MARK in s),
]:
    print(("  OK   " if cond else "  MISS ") + name)
    ok = ok and cond
if not ok:
    fail("校验未通过")
print("GYP_ANDPREFS_RESULT OK")
