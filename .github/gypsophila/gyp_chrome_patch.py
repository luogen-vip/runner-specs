#!/usr/bin/env python3
"""满天星引擎：在引擎源码里原生实现 window.chrome，不依赖任何扩展。

在 dom/webidl/Window.webidl 里加 [Throws] readonly attribute any chrome;
在 nsGlobalWindowInner 里用 JSAPI 造出 Chrome 风格的对象。
"""
import io
import os
import sys

CPP_HELPERS = r'''
// ===== Gypsophila Engine: window.chrome 兼容层（源码级，非扩展） =====
namespace {

bool GypNoop(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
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

bool GypTrue(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  args.rval().setBoolean(true);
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
    JS::Rooted<JSFunction*> add(aCx, JS_NewFunction(aCx, GypNoop, 1, 0, "addListener"));
    JS::Rooted<JSFunction*> rem(aCx, JS_NewFunction(aCx, GypNoop, 1, 0, "removeListener"));
    if (!add || !rem) {
      return false;
    }
    JS::Rooted<JS::Value> addV(aCx, JS::ObjectValue(*add));
    JS::Rooted<JS::Value> remV(aCx, JS::ObjectValue(*rem));
    if (!JS_DefineProperty(aCx, ev, "addListener", addV, JSPROP_ENUMERATE) ||
        !JS_DefineProperty(aCx, ev, "removeListener", remV, JSPROP_ENUMERATE)) {
      return false;
    }
    JS::Rooted<JS::Value> evV(aCx, JS::ObjectValue(*ev));
    if (!JS_DefineProperty(aCx, port, evName, evV, JSPROP_ENUMERATE)) {
      return false;
    }
  }
  JS::Rooted<JSFunction*> post(aCx, JS_NewFunction(aCx, GypNoop, 1, 0, "postMessage"));
  JS::Rooted<JSFunction*> disc(aCx, JS_NewFunction(aCx, GypNoop, 0, 0, "disconnect"));
  if (!post || !disc) {
    return false;
  }
  JS::Rooted<JS::Value> postV(aCx, JS::ObjectValue(*post));
  JS::Rooted<JS::Value> discV(aCx, JS::ObjectValue(*disc));
  if (!JS_DefineProperty(aCx, port, "postMessage", postV, JSPROP_ENUMERATE) ||
      !JS_DefineProperty(aCx, port, "disconnect", discV, JSPROP_ENUMERATE)) {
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
  double nowMs = static_cast<double>(PR_Now()) / 1000.0;
  const char* zeroKeys[] = {"finishDocumentLoadTime", "finishLoadTime",
                            "firstPaintTime", "firstPaintAfterLoadTime"};
  const char* timeKeys[] = {"requestTime", "startLoadTime", "commitLoadTime"};
  bool ok = true;
  for (const char* k : timeKeys) {
    JS::Rooted<JS::Value> v(aCx, JS::NumberValue(nowMs));
    ok = JS_DefineProperty(aCx, o, k, v, JSPROP_ENUMERATE) && ok;
  }
  for (const char* k : zeroKeys) {
    JS::Rooted<JS::Value> v(aCx, JS::NumberValue(0.0));
    ok = JS_DefineProperty(aCx, o, k, v, JSPROP_ENUMERATE) && ok;
  }
  JS::Rooted<JS::Value> navType(aCx);
  JSString* nav = JS_NewStringCopyZ(aCx, "Other");
  if (nav) {
    navType.setString(nav);
    ok = JS_DefineProperty(aCx, o, "navigationType", navType, JSPROP_ENUMERATE) && ok;
  }
  JS::Rooted<JS::Value> proto(aCx);
  JSString* pr = JS_NewStringCopyZ(aCx, "h2");
  if (pr) {
    proto.setString(pr);
    ok = JS_DefineProperty(aCx, o, "npnNegotiatedProtocol", proto, JSPROP_ENUMERATE) && ok;
    ok = JS_DefineProperty(aCx, o, "connectionInfo", proto, JSPROP_ENUMERATE) && ok;
  }
  const char* trueKeys[] = {"wasFetchedViaSpdy", "wasNpnNegotiated"};
  const char* falseKeys[] = {"wasAlternateProtocolAvailable"};
  for (const char* k : trueKeys) {
    JS::Rooted<JS::Value> v(aCx, JS::BooleanValue(true));
    ok = JS_DefineProperty(aCx, o, k, v, JSPROP_ENUMERATE) && ok;
  }
  for (const char* k : falseKeys) {
    JS::Rooted<JS::Value> v(aCx, JS::BooleanValue(false));
    ok = JS_DefineProperty(aCx, o, k, v, JSPROP_ENUMERATE) && ok;
  }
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
  double nowMs = static_cast<double>(PR_Now()) / 1000.0;
  bool ok = true;
  JS::Rooted<JS::Value> startE(aCx, JS::NumberValue(nowMs));
  JS::Rooted<JS::Value> onloadT(aCx, JS::NumberValue(nowMs));
  JS::Rooted<JS::Value> pageT(aCx, JS::NumberValue(0.0));
  JS::Rooted<JS::Value> tran(aCx, JS::NumberValue(15));
  ok = JS_DefineProperty(aCx, o, "startE", startE, JSPROP_ENUMERATE) && ok;
  ok = JS_DefineProperty(aCx, o, "onloadT", onloadT, JSPROP_ENUMERATE) && ok;
  ok = JS_DefineProperty(aCx, o, "pageT", pageT, JSPROP_ENUMERATE) && ok;
  ok = JS_DefineProperty(aCx, o, "tran", tran, JSPROP_ENUMERATE) && ok;
  if (!ok) {
    return false;
  }
  args.rval().setObject(*o);
  return true;
}

bool GypGetUrl(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  if (aArgc < 1 || !args[0].isString()) {
    args.rval().setString(JS_NewStringCopyZ(aCx, ""));
    return true;
  }
  args.rval().set(args[0]);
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
  JS::Rooted<JSObject*> chrome(aCx, JS_NewPlainObject(aCx));
  if (!chrome) {
    aError.NoteJSContextException(aCx);
    return;
  }

  auto defStr = [aCx](JS::Handle<JSObject*> aObj, const char* aName,
                      const char* aValue) -> bool {
    JSString* s = JS_NewStringCopyZ(aCx, aValue);
    if (!s) {
      return false;
    }
    JS::Rooted<JS::Value> v(aCx, JS::StringValue(s));
    return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
  };
  auto defBool = [aCx](JS::Handle<JSObject*> aObj, const char* aName,
                       bool aValue) -> bool {
    JS::Rooted<JS::Value> v(aCx, JS::BooleanValue(aValue));
    return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
  };
  auto defFn = [aCx](JS::Handle<JSObject*> aObj, const char* aName,
                     JSNative aFn, unsigned aNargs) -> bool {
    JS::Rooted<JSFunction*> f(aCx, JS_NewFunction(aCx, aFn, aNargs, 0, aName));
    if (!f) {
      return false;
    }
    JS::Rooted<JS::Value> v(aCx, JS::ObjectValue(*f));
    return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
  };
  auto defObj = [aCx](JS::Handle<JSObject*> aObj, const char* aName,
                      JS::Handle<JSObject*> aChild) -> bool {
    JS::Rooted<JS::Value> v(aCx, JS::ObjectValue(*aChild));
    return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
  };

  bool ok = true;

  // chrome.app
  {
    JS::Rooted<JSObject*> app(aCx, JS_NewPlainObject(aCx));
    if (!app) {
      aError.NoteJSContextException(aCx);
      return;
    }
    ok = defBool(app, "isInstalled", false) && ok;
    ok = defFn(app, "getDetails", GypNull, 0) && ok;
    ok = defFn(app, "getIsInstalled", GypFalse, 0) && ok;
    ok = defFn(app, "runningState", GypNull, 0) && ok;
    JS::Rooted<JSObject*> inst(aCx, JS_NewPlainObject(aCx));
    ok = inst && ok;
    if (inst) {
      ok = defStr(inst, "DISABLED", "disabled") && ok;
      ok = defStr(inst, "INSTALLED", "installed") && ok;
      ok = defStr(inst, "NOT_INSTALLED", "not_installed") && ok;
      ok = defObj(app, "InstallState", inst) && ok;
    }
    JS::Rooted<JSObject*> run(aCx, JS_NewPlainObject(aCx));
    ok = run && ok;
    if (run) {
      ok = defStr(run, "CANNOT_RUN", "cannot_run") && ok;
      ok = defStr(run, "READY_TO_RUN", "ready_to_run") && ok;
      ok = defStr(run, "RUNNING", "running") && ok;
      ok = defObj(app, "RunningState", run) && ok;
    }
    ok = defObj(chrome, "app", app) && ok;
  }

  // chrome.runtime
  {
    JS::Rooted<JSObject*> rt(aCx, JS_NewPlainObject(aCx));
    if (!rt) {
      aError.NoteJSContextException(aCx);
      return;
    }
    ok = defFn(rt, "getManifest", GypNull, 0) && ok;
    ok = defFn(rt, "getURL", GypGetUrl, 1) && ok;
    ok = defFn(rt, "sendMessage", GypNoop, 1) && ok;
    ok = defFn(rt, "connect", GypPort, 1) && ok;
    JS::Rooted<JSObject*> reason(aCx, JS_NewPlainObject(aCx));
    ok = reason && ok;
    if (reason) {
      ok = defStr(reason, "CHROME_UPDATE", "chrome_update") && ok;
      ok = defStr(reason, "INSTALL", "install") && ok;
      ok = defStr(reason, "SHARED_MODULE_UPDATE", "shared_module_update") && ok;
      ok = defStr(reason, "UPDATE", "update") && ok;
      ok = defObj(rt, "OnInstalledReason", reason) && ok;
    }
    JS::Rooted<JSObject*> arch(aCx, JS_NewPlainObject(aCx));
    ok = arch && ok;
    if (arch) {
      ok = defStr(arch, "ARM", "arm") && ok;
      ok = defStr(arch, "ARM64", "arm64") && ok;
      ok = defStr(arch, "X86_32", "x86-32") && ok;
      ok = defStr(arch, "X86_64", "x86-64") && ok;
      ok = defObj(rt, "PlatformArch", arch) && ok;
    }
    JS::Rooted<JSObject*> os(aCx, JS_NewPlainObject(aCx));
    ok = os && ok;
    if (os) {
      ok = defStr(os, "ANDROID", "android") && ok;
      ok = defStr(os, "LINUX", "linux") && ok;
      ok = defStr(os, "MAC", "mac") && ok;
      ok = defStr(os, "WIN", "win") && ok;
      ok = defObj(rt, "PlatformOs", os) && ok;
    }
    ok = defObj(chrome, "runtime", rt) && ok;
  }

  ok = defFn(chrome, "loadTimes", GypLoadTimes, 0) && ok;
  ok = defFn(chrome, "csi", GypCsi, 0) && ok;

  if (!ok) {
    aError.NoteJSContextException(aCx);
    return;
  }
  aRetval.setObject(*chrome);
}
// ===== Gypsophila Engine: window.chrome 兼容层结束 =====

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
// Gypsophila Engine: Chrome 兼容层（源码级原生实现）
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
    anchor = ("  void GetOpener(JSContext* aCx, JS::MutableHandle<JS::Value> aRetval,\n"
              "                 ErrorResult& aError);\n")
    if "GetChrome(JSContext" in src:
        print("header: 已存在，跳过")
        return
    if anchor not in src:
        fail("header 锚点未找到")
    decl = (anchor +
            "\n  // Gypsophila Engine\n"
            "  void GetChrome(JSContext* aCx, JS::MutableHandle<JS::Value> aRetval,\n"
            "                 ErrorResult& aError);\n")
    src = src.replace(anchor, decl, 1)
    io.open(path, "w", encoding="utf-8").write(src)
    print("header: 已加 GetChrome 声明")


def patch_cpp():
    path = "dom/base/nsGlobalWindowInner.cpp"
    src = io.open(path, encoding="utf-8").read()
    if "void nsGlobalWindowInner::GetChrome" in src:
        print("cpp: 已存在，跳过")
        return
    anchor = "void nsGlobalWindowInner::SetOpener("
    if anchor not in src:
        fail("cpp 锚点未找到")
    src = src.replace(anchor, CPP_HELPERS + anchor, 1)

    need = ['#include "js/CallArgs.h"', '#include "js/Object.h"',
            '#include "js/PropertyAndElement.h"', '#include "js/String.h"',
            '#include "js/Value.h"', '#include "prtime.h"']
    missing = [i for i in need if i not in src]
    if missing:
        first = '// Gypsophila Engine: 依赖\n' + "\n".join(missing) + "\n\n"
        src = first + src
        print("cpp: 追加 includes " + ", ".join(missing))
    io.open(path, "w", encoding="utf-8").write(src)
    print("cpp: 已插入 GetChrome 实现")


def main():
    tops = [d for d in os.listdir(".") if d.startswith("firefox-") and os.path.isdir(d)]
    if tops:
        os.chdir(tops[0])
        print("进入源码目录: " + tops[0])
    if not os.path.exists("dom/webidl/Window.webidl"):
        fail("不在源码根目录")
    patch_webidl()
    patch_header()
    patch_cpp()
    print("GYP_PATCH_OK")


if __name__ == "__main__":
    main()
