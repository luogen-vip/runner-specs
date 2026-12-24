#!/usr/bin/env python3
"""满天星引擎 (Gypsophila Engine) 源码补丁集
在 Firefox 源码树根目录执行。所有步骤容错，失败会打印 WARN 但不中断。
"""
import os, re, sys, glob

ROOT = os.getcwd()
log = []

def say(msg):
    print(msg)
    log.append(msg)

def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)

def patch(path, fn, label):
    if not os.path.exists(path):
        say(f"WARN 缺少文件: {path}")
        return False
    try:
        old = read(path)
        new = fn(old)
        if new == old:
            say(f"SKIP {label}（无变化）")
            return False
        write(path, new)
        say(f"OK   {label}")
        return True
    except Exception as e:
        say(f"WARN {label} 失败: {e}")
        return False

BRAND_FULL = "满天星引擎"
BRAND_SHORT = "满天星"
BRAND_EN = "Gypsophila"
VENDOR = "罗根"

# ---------- A. 品牌实体替换 ----------
def brand_dtd(s):
    s = re.sub(r'(<!ENTITY\s+brandFullName\s+)"[^"]*"', rf'\1"{BRAND_FULL}"', s)
    s = re.sub(r'(<!ENTITY\s+brandShortName\s+)"[^"]*"', rf'\1"{BRAND_SHORT}"', s)
    s = re.sub(r'(<!ENTITY\s+brandShorterName\s+)"[^"]*"', rf'\1"{BRAND_SHORT}"', s)
    s = re.sub(r'(<!ENTITY\s+vendorShortName\s+)"[^"]*"', rf'\1"{VENDOR}"', s)
    return s

def brand_props(s):
    s = re.sub(r'(?m)^brandFullName\s*=.*$', f'brandFullName={BRAND_FULL}', s)
    s = re.sub(r'(?m)^brandShortName\s*=.*$', f'brandShortName={BRAND_SHORT}', s)
    s = re.sub(r'(?m)^vendorShortName\s*=.*$', f'vendorShortName={VENDOR}', s)
    return s

for p in glob.glob("browser/branding/*/locales/*/brand.dtd"):
    patch(p, brand_dtd, f"brand.dtd {p}")
for p in glob.glob("browser/branding/*/locales/*/brand.properties"):
    patch(p, brand_props, f"brand.properties {p}")

# ---------- A2. 应用显示名（configure.sh 才允许设置） ----------
def brand_conf(s):
    lines = [l for l in s.splitlines() if not l.startswith("MOZ_APP_DISPLAYNAME")]
    lines.append(f"MOZ_APP_DISPLAYNAME={BRAND_EN}")
    lines.append(f"MOZ_APP_VENDOR={VENDOR}")
    return "\n".join(lines) + "\n"

for p in glob.glob("browser/branding/*/configure.sh"):
    patch(p, brand_conf, f"configure.sh {p}")

# ---------- B. 界面文案去 Firefox 化 ----------
COUNT = {"n": 0}
def deffirefox(s):
    n = s.count("Firefox")
    if n:
        COUNT["n"] += n
        s = s.replace("Firefox", BRAND_EN)
    return s

for pat in ("browser/locales/en-US/**/*.dtd", "browser/locales/en-US/**/*.properties",
            "browser/locales/en-US/**/*.inc", "toolkit/locales/en-US/**/*.dtd",
            "toolkit/locales/en-US/**/*.properties"):
    for p in glob.glob(pat, recursive=True):
        patch(p, deffirefox, "")
say(f"文案替换：共 {COUNT['n']} 处 Firefox -> {BRAND_EN}")

# ---------- C. about:gypsophila ----------
REDIR = "browser/components/about/AboutRedirector.cpp"
def add_redir(s):
    if '"gypsophila"' in s:
        return s
    anchor = "static const RedirEntry kRedirMap[] = {\n"
    entry = (
        '    {"gypsophila", "chrome://browser/content/gypsophila.html",\n'
        '     nsIAboutModule::URI_SAFE_FOR_UNTRUSTED_CONTENT |\n'
        '         nsIAboutModule::URI_CAN_LOAD_IN_CHILD | nsIAboutModule::ALLOW_SCRIPT},\n'
    )
    return s.replace(anchor, anchor + entry, 1)
patch(REDIR, add_redir, "AboutRedirector 注册 about:gypsophila")

JARM = "browser/base/jar.mn"
def add_jar(s):
    if "gypsophila.html" in s:
        return s
    anchor = "        content/browser/aboutRobots.css               (content/aboutRobots.css)\n"
    if anchor not in s:
        return s
    return s.replace(anchor, anchor +
        "        content/browser/gypsophila.html               (content/gypsophila.html)\n", 1)
patch(JARM, add_jar, "jar.mn 打包 about 页面")

# ---------- D. 兼容性与性能偏好 ----------
PREFS = r'''
// ===== 满天星引擎 Gypsophila Engine · 兼容性与性能增强 =====
pref("general.useragent.override", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36");
pref("general.useragent.site_specific_overrides", false);
pref("general.appname.override", "Netscape");
pref("general.appversion.override", "5.0 (Windows)");
pref("general.platform.override", "Win32");
pref("general.oscpu.override", "Windows NT 10.0; Win64; x64");
pref("layout.css.prefixes.webkit", true);
pref("layout.css.prefixes.gradients", true);
pref("layout.css.webkit-text-fill-color.enabled", true);
pref("layout.css.webkit-text-stroke.enabled", true);
pref("layout.css.webkit-fill-available.enabled", true);
pref("layout.css.webkit-line-clamp.enabled", true);
pref("dom.webkitBlink.dirPicker.enabled", true);
pref("dom.webkitBlink.filesystem.enabled", true);
pref("network.http.http3.enable", true);
pref("network.http.http3.enable_0rtt", true);
pref("network.http.http2.enabled", true);
pref("network.websocket.max-connections", 400);
pref("network.http.max-connections", 1800);
pref("network.http.max-persistent-connections-per-server", 12);
pref("network.http.max-urgent-start-excessive-connections-per-host", 8);
pref("network.http.speculative-parallel-limit", 12);
pref("browser.tabs.unloadOnLowMemory", false);
pref("browser.tabs.min_inactive_duration_before_unload", 3600000);
pref("dom.ipc.processCount", 12);
pref("fission.autostart", true);
pref("gfx.webrender.all", true);
pref("gfx.webrender.software", false);
pref("layers.acceleration.force-enabled", true);
pref("gfx.canvas.accelerated", true);
pref("javascript.options.baselinejit", true);
pref("javascript.options.ion", true);
pref("javascript.options.wasm_simd", true);
pref("dom.storage_access.enabled", true);
pref("dom.serviceWorkers.enabled", true);
pref("media.autoplay.default", 0);
pref("media.hardware-video-decoding.enabled", true);
pref("media.av1.enabled", true);
pref("image.avif.enabled", true);
pref("image.jxl.enabled", true);
pref("browser.backspace_action", 2);
pref("browser.sessionstore.interval", 15000);
pref("browser.sessionstore.restore_on_demand", true);
pref("dom.input_events.beforeinput.enabled", true);
pref("ui.key.menuAccessKeyFocuses", false);
pref("gypsophila.brand", "满天星引擎");
pref("gypsophila.engine", "Gypsophila Engine");
pref("gypsophila.vendor", "罗根");
pref("gypsophila.base", "Gecko 162.0.2");
'''
PROF = "browser/app/profile/firefox.js"
def add_prefs(s):
    if "gypsophila.brand" in s:
        return s
    return s + PREFS
patch(PROF, add_prefs, "默认偏好包注入")

say("=== 补丁汇总 ===")
for line in log:
    print("  " + line)
print("PATCH_DONE")
