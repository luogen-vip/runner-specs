#!/usr/bin/env python3
"""满天星引擎：源码级 window.chrome（不依赖任何扩展）。

三处改动：
1. dom/webidl/Window.webidl  —— 加 [Throws] readonly attribute any chrome;
2. dom/base/nsGlobalWindowInner.h —— 在 GetOpener 声明后加 GetChrome 声明
3. dom/base/nsGlobalWindowInner.cpp —— 在 SetOpener 定义前插入实现

只用该翻译单元已经 include 的 API：JS_NewPlainObject / JS_DefineProperty /
JS_NewFunction / JS::CallArgsFromVp / ToJSValue / JS::NumberValue，
因此不需要新增任何 #include。
"""
import io
import os
import sys

CPP_CODE = r'''
// ===== Gypsophila Engine: window.chrome 源码级实现 =====
namespace {

bool GypDefStr(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
               const char* aValue) {
  JS::Rooted<JS::Value> v(aCx);
  NS_ConvertUTF8toUTF16 str(aValue);
  if (!ToJSValue(aCx, str, &v)) {
    return false;
  }
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypDefNum(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
               double aValue) {
  JS::Rooted<JS::Value> v(aCx, JS::NumberValue(aValue));
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypDefBool(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
                bool aValue) {
  JS::Rooted<JS::Value> v(aCx, JS::BooleanValue(aValue));
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypDefFn(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
              JSNative aFn, unsigned aNargs) {
  auto* raw = JS_NewFunction(aCx, aFn, aNargs, 0, aName);
  if (!raw) {
    return false;
  }
  JS::Rooted<JSObject*> fnObj(aCx, reinterpret_cast<JSObject*>(raw));
  if (!fnObj) {
    return false;
  }
  JS::Rooted<JS::Value> v(aCx, JS::ObjectValue(*fnObj));
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypDefObj(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
               JS::Handle<JSObject*> aChild) {
  JS::Rooted<JS::Value> v(aCx, JS::ObjectValue(*aChild));
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypNop(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  args.rval().setUndefined();
  return true;
}

bool GypNull(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  args.rval().setNull();
  return true;
}

bool GypFalse(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  args.rval().setBoolean(false);
  return true;
}

bool GypEchoArg(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  if (aArgc >= 1) {
    args.rval().set(args[0]);
  } else {
    args.rval().setUndefined();
  }
  return true;
}

bool GypPort(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  JS::Rooted<JSObject*> port(aCx, JS_NewPlainObject(aCx));
  if (!port) {
    return false;
  }
  const char* evNames[] = {"onDisconnect", "onMessage"};
  for (const char* evName : evNames) {
    JS::Rooted<JSObject*> ev(aCx, JS_NewPlainObject(aCx));
    if (!ev) {
      return false;
    }
    if (!GypDefFn(aCx, ev, "addListener", GypNop, 1)) {
      return false;
    }
    if (!GypDefFn(aCx, ev, "removeListener", GypNop, 1)) {
      return false;
    }
    if (!GypDefObj(aCx, port, evName, ev)) {
      return false;
    }
  }
  if (!GypDefFn(aCx, port, "postMessage", GypNop, 1)) {
    return false;
  }
  if (!GypDefFn(aCx, port, "disconnect", GypNop, 0)) {
    return false;
  }
  args.rval().setObject(*port);
  return true;
}

bool GypLoadTimes(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  JS::Rooted<JSObject*> o(aCx, JS_NewPlainObject(aCx));
  if (!o) {
    return false;
  }
  double now = static_cast<double>(JS_Now()) / 1000.0;
  bool ok = true;
  ok = GypDefNum(aCx, o, "requestTime", now) && ok;
  ok = GypDefNum(aCx, o, "startLoadTime", now) && ok;
  ok = GypDefNum(aCx, o, "commitLoadTime", now) && ok;
  ok = GypDefNum(aCx, o, "finishDocumentLoadTime", 0.0) && ok;
  ok = GypDefNum(aCx, o, "finishLoadTime", 0.0) && ok;
  ok = GypDefNum(aCx, o, "firstPaintTime", 0.0) && ok;
  ok = GypDefNum(aCx, o, "firstPaintAfterLoadTime", 0.0) && ok;
  ok = GypDefStr(aCx, o, "navigationType", "Other") && ok;
  ok = GypDefStr(aCx, o, "npnNegotiatedProtocol", "h2") && ok;
  ok = GypDefStr(aCx, o, "connectionInfo", "h2") && ok;
  ok = GypDefBool(aCx, o, "wasFetchedViaSpdy", true) && ok;
  ok = GypDefBool(aCx, o, "wasNpnNegotiated", true) && ok;
  ok = GypDefBool(aCx, o, "wasAlternateProtocolAvailable", false) && ok;
  if (!ok) {
    return false;
  }
  args.rval().setObject(*o);
  return true;
}

bool GypCsi(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  JS::Rooted<JSObject*> o(aCx, JS_NewPlainObject(aCx));
  if (!o) {
    return false;
  }
  double now = static_cast<double>(JS_Now()) / 1000.0;
  bool ok = true;
  ok = GypDefNum(aCx, o, "startE", now) && ok;
  ok = GypDefNum(aCx, o, "onloadT", now) && ok;
  ok = GypDefNum(aCx, o, "pageT", 0.0) && ok;
  ok = GypDefNum(aCx, o, "tran", 15.0) && ok;
  if (!ok) {
    return false;
  }
  args.rval().setObject(*o);
  return true;
}

bool GypBuildChrome(JSContext* aCx, JS::MutableHandle<JS::Value> aRetval) {
  JS::Rooted<JSObject*> chrome(aCx, JS_NewPlainObject(aCx));
  if (!chrome) {
    return false;
  }

  JS::Rooted<JSObject*> app(aCx, JS_NewPlainObject(aCx));
  if (!app) {
    return false;
  }
  bool ok = true;
  ok = GypDefBool(aCx, app, "isInstalled", false) && ok;
  ok = GypDefFn(aCx, app, "getDetails", GypNull, 0) && ok;
  ok = GypDefFn(aCx, app, "getIsInstalled", GypFalse, 0) && ok;
  ok = GypDefFn(aCx, app, "runningState", GypNull, 0) && ok;

  JS::Rooted<JSObject*> inst(aCx, JS_NewPlainObject(aCx));
  if (!inst) {
    return false;
  }
  ok = GypDefStr(aCx, inst, "DISABLED", "disabled") && ok;
  ok = GypDefStr(aCx, inst, "INSTALLED", "installed") && ok;
  ok = GypDefStr(aCx, inst, "NOT_INSTALLED", "not_installed") && ok;
  ok = GypDefObj(aCx, app, "InstallState", inst) && ok;

  JS::Rooted<JSObject*> run(aCx, JS_NewPlainObject(aCx));
  if (!run) {
    return false;
  }
  ok = GypDefStr(aCx, run, "CANNOT_RUN", "cannot_run") && ok;
  ok = GypDefStr(aCx, run, "READY_TO_RUN", "ready_to_run") && ok;
  ok = GypDefStr(aCx, run, "RUNNING", "running") && ok;
  ok = GypDefObj(aCx, app, "RunningState", run) && ok;
  ok = GypDefObj(aCx, chrome, "app", app) && ok;

  JS::Rooted<JSObject*> rt(aCx, JS_NewPlainObject(aCx));
  if (!rt) {
    return false;
  }
  ok = GypDefFn(aCx, rt, "getManifest", GypNull, 0) && ok;
  ok = GypDefFn(aCx, rt, "getURL", GypEchoArg, 1) && ok;
  ok = GypDefFn(aCx, rt, "sendMessage", GypNop, 1) && ok;
  ok = GypDefFn(aCx, rt, "connect", GypPort, 1) && ok;

  JS::Rooted<JSObject*> reason(aCx, JS_NewPlainObject(aCx));
  if (!reason) {
    return false;
  }
  ok = GypDefStr(aCx, reason, "CHROME_UPDATE", "chrome_update") && ok;
  ok = GypDefStr(aCx, reason, "INSTALL", "install") && ok;
  ok = GypDefStr(aCx, reason, "SHARED_MODULE_UPDATE", "shared_module_update") && ok;
  ok = GypDefStr(aCx, reason, "UPDATE", "update") && ok;
  ok = GypDefObj(aCx, rt, "OnInstalledReason", reason) && ok;

  JS::Rooted<JSObject*> arch(aCx, JS_NewPlainObject(aCx));
  if (!arch) {
    return false;
  }
  ok = GypDefStr(aCx, arch, "ARM", "arm") && ok;
  ok = GypDefStr(aCx, arch, "ARM64", "arm64") && ok;
  ok = GypDefStr(aCx, arch, "X86_32", "x86-32") && ok;
  ok = GypDefStr(aCx, arch, "X86_64", "x86-64") && ok;
  ok = GypDefObj(aCx, rt, "PlatformArch", arch) && ok;

  JS::Rooted<JSObject*> os(aCx, JS_NewPlainObject(aCx));
  if (!os) {
    return false;
  }
  ok = GypDefStr(aCx, os, "ANDROID", "android") && ok;
  ok = GypDefStr(aCx, os, "LINUX", "linux") && ok;
  ok = GypDefStr(aCx, os, "MAC", "mac") && ok;
  ok = GypDefStr(aCx, os, "WIN", "win") && ok;
  ok = GypDefObj(aCx, rt, "PlatformOs", os) && ok;
  ok = GypDefObj(aCx, chrome, "runtime", rt) && ok;

  ok = GypDefFn(aCx, chrome, "loadTimes", GypLoadTimes, 0) && ok;
  ok = GypDefFn(aCx, chrome, "csi", GypCsi, 0) && ok;

  if (!ok) {
    return false;
  }
  aRetval.setObject(*chrome);
  return true;
}

}  // namespace

void nsGlobalWindowInner::GetChrome(JSContext* aCx,
                                    JS::MutableHandle<JS::Value> aRetval,
                                    ErrorResult& aError) {
  if (!aCx) {
    aRetval.setUndefined();
    return;
  }
  if (!GypBuildChrome(aCx, aRetval)) {
    aError.NoteJSContextException(aCx);
  }
}
// ===== Gypsophila Engine: window.chrome 结束 =====

'''


def fail(msg):
    print("GYP_PATCH_FAIL: " + msg)
    sys.exit(1)


def patch_webidl():
    path = "dom/webidl/Window.webidl"
    src = io.open(path, encoding="utf-8").read()
    if "attribute any chrome" in src:
        print("webidl: 已存在，跳过")
        return
    src += """
// Gypsophila Engine: Chrome 兼容层
partial interface Window {
  [Throws]
  readonly attribute any chrome;
};
"""
    io.open(path, "w", encoding="utf-8").write(src)
    print("webidl: 已插入 chrome 属性")


def patch_header():
    path = "dom/base/nsGlobalWindowInner.h"
    src = io.open(path, encoding="utf-8").read()
    if "GetChrome" in src:
        print("header: 已存在，跳过")
        return
    anchor = "void GetOpener(JSContext* aCx, JS::MutableHandle<JS::Value> aRetval,"
    i = src.find(anchor)
    if i < 0:
        fail("header 找不到 GetOpener 声明")
    j = src.find(";", i)
    if j < 0:
        fail("header 找不到声明结束分号")
    j += 1
    ins = ("\n\n  // Gypsophila Engine: window.chrome\n"
           "  void GetChrome(JSContext* aCx, JS::MutableHandle<JS::Value> aRetval,\n"
           "                 mozilla::ErrorResult& aError);")
    src = src[:j] + ins + src[j:]
    io.open(path, "w", encoding="utf-8").write(src)
    print("header: 已加 GetChrome 声明")


def patch_cpp():
    path = "dom/base/nsGlobalWindowInner.cpp"
    src = io.open(path, encoding="utf-8").read()
    if "void nsGlobalWindowInner::GetChrome" in src:
        print("cpp: 已存在，跳过")
        return
    need = ['#include "js/PropertyAndElement.h"', '#include "js/Value.h"',
            '#include "jsapi.h"', '#include "mozilla/dom/BindingUtils.h"',
            '#include "mozilla/TimeStamp.h"']
    missing = [n for n in need if n not in src]
    if missing:
        fail("cpp 缺少依赖 include: " + ", ".join(missing))
    anchor = "void nsGlobalWindowInner::SetOpener("
    if anchor not in src:
        fail("cpp 找不到 SetOpener 定义锚点")
    src = src.replace(anchor, CPP_CODE + anchor, 1)
    io.open(path, "w", encoding="utf-8").write(src)
    print("cpp: 已插入 GetChrome 实现")


def main():
    if not os.path.exists("dom/webidl/Window.webidl"):
        tops = [d for d in os.listdir(".") if d.startswith("firefox-") and os.path.isdir(d)]
        if tops:
            os.chdir(tops[0])
    if not os.path.exists("dom/webidl/Window.webidl"):
        fail("不在源码根目录")
    patch_webidl()
    patch_header()
    patch_cpp()
    print("GYP_PATCH_OK")


if __name__ == "__main__":
    main()
