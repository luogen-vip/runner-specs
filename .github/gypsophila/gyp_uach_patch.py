#!/usr/bin/env python3
"""满天星引擎：从零实现 navigator.userAgentData（UA Client Hints）。
Gecko 162 完全没有该接口（Navigator.webidl 里不存在 userAgentData），
所以这里做三处真实实现：
  1) Navigator.webidl  追加 [Throws] readonly attribute any userAgentData;
  2) Navigator.h       声明 GetUserAgentData(JSContext*, MutableHandle<JS::Value>, ErrorResult&)
  3) Navigator.cpp     实现 brands / mobile / platform / getHighEntropyValues（返回真 Promise）
品牌列表只声明 Gypsophila + GREASE 品牌，不冒充 Chromium。
"""
import sys
import pathlib

MARK = "Gypsophila UA-CH"

WEBIDL_OLD = """interface Navigator {
  // objects implementing this interface also implement the interfaces given below
};"""

WEBIDL_NEW = """interface Navigator {
  // objects implementing this interface also implement the interfaces given below
  // Gypsophila UA-CH: 原生实现 UA Client Hints 入口，品牌只报 Gypsophila，不冒充 Chromium。
  [Throws] readonly attribute any userAgentData;
};"""

H_OLD = "  void GetProduct(nsAString& aProduct);"

H_NEW = """  void GetProduct(nsAString& aProduct);
  // Gypsophila UA-CH
  void GetUserAgentData(JSContext* aCx, JS::MutableHandle<JS::Value> aRetVal,
                        ErrorResult& aRv);"""

H_INCLUDE_OLD = '#include "nsString.h"'
H_INCLUDE_NEW = '#include "nsString.h"\n\n#include "js/RootingAPI.h"  // Gypsophila UA-CH: JS::MutableHandle\n#include "js/TypeDecls.h"    // Gypsophila UA-CH: JSContext'

CPP_INCLUDES = """// Gypsophila UA-CH: 本文件原本完全不涉及 JSAPI，以下为原生实现所需头文件
#include "js/Array.h"              // JS::NewArrayObject
#include "js/CallArgs.h"          // JS::CallArgsFromVp
#include "js/PropertyAndElement.h"  // JS_DefineProperty / JS_DefineElement
#include "js/Value.h"
#include "jsapi.h"
#include "mozilla/dom/ToJSValue.h"
#include "xpcpublic.h"  // xpc::CurrentNativeGlobal

"""

CPP_IMPL = """
// ===== Gypsophila UA-CH begin =====
namespace {

void GypUAAppVersion(nsACString& aOut) {
  aOut.AssignLiteral("0");
  nsCOMPtr<nsIXULAppInfo> appInfo = do_GetService("@mozilla.org/xre/app-info;1");
  if (appInfo) {
    nsresult rv = appInfo->GetVersion(aOut);
    if (NS_FAILED(rv)) {
      aOut.AssignLiteral("0");
    }
  }
}

bool GypUADefStr(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
                 const nsACString& aValue) {
  JS::Rooted<JS::Value> v(aCx);
  if (!ToJSValue(aCx, NS_ConvertUTF8toUTF16(aValue), &v)) {
    return false;
  }
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypUADefBool(JSContext* aCx, JS::Handle<JSObject*> aObj, const char* aName,
                  bool aValue) {
  JS::Rooted<JS::Value> v(aCx, JS::BooleanValue(aValue));
  return JS_DefineProperty(aCx, aObj, aName, v, JSPROP_ENUMERATE);
}

bool GypUAPushBrand(JSContext* aCx, JS::Handle<JSObject*> aArr, uint32_t aIndex,
                    const nsACString& aBrand, const nsACString& aVersion) {
  JS::Rooted<JSObject*> item(aCx, JS_NewPlainObject(aCx));
  if (!item) {
    return false;
  }
  if (!GypUADefStr(aCx, item, "brand", aBrand) ||
      !GypUADefStr(aCx, item, "version", aVersion)) {
    return false;
  }
  JS::Rooted<JS::Value> v(aCx, JS::ObjectValue(*item));
  return JS_DefineElement(aCx, aArr, aIndex, v, JSPROP_ENUMERATE);
}

bool GypUAMobile() {
#if defined(ANDROID)
  return true;
#else
  return false;
#endif
}

const char* GypUAPlatform() {
#if defined(XP_WIN)
  return "Windows";
#elif defined(XP_MACOSX)
  return "macOS";
#elif defined(ANDROID)
  return "Android";
#else
  return "Linux";
#endif
}

const char* GypUAArch() {
#if defined(__aarch64__)
  return "arm";
#elif defined(__x86_64__) || defined(_M_X64)
  return "x86";
#else
  return "unknown";
#endif
}

// brands / fullVersionList：Gypsophila + GREASE 品牌，不冒充 Chromium
bool GypUABuildBrands(JSContext* aCx, JS::MutableHandle<JSObject*> aRet) {
  nsAutoCString version;
  GypUAAppVersion(version);
  JS::Rooted<JSObject*> arr(aCx, JS::NewArrayObject(aCx, 2));
  if (!arr) {
    return false;
  }
  if (!GypUAPushBrand(aCx, arr, 0, nsDependentCString("Gypsophila"), version) ||
      !GypUAPushBrand(aCx, arr, 1, nsDependentCString("Not.A/Brand"),
                      nsDependentCString("99"))) {
    return false;
  }
  aRet.set(arr);
  return true;
}

// navigator.userAgentData.getHighEntropyValues() -> Promise
bool GypUAGetHighEntropyValues(JSContext* aCx, unsigned aArgc, JS::Value* aVp) {
  JS::CallArgs args = JS::CallArgsFromVp(aArgc, aVp);
  nsIGlobalObject* global = xpc::CurrentNativeGlobal(aCx);
  JS::Rooted<JSObject*> res(aCx, JS_NewPlainObject(aCx));
  if (!global || !res) {
    args.rval().setUndefined();
    return true;
  }
  nsAutoCString version;
  GypUAAppVersion(version);
  JS::Rooted<JSObject*> brands(aCx);
  bool ok = GypUABuildBrands(aCx, &brands) &&
            GypUADefStr(aCx, res, "architecture", nsDependentCString(GypUAArch())) &&
            GypUADefStr(aCx, res, "bitness", nsDependentCString("64")) &&
            GypUADefStr(aCx, res, "model", nsCString()) &&
            GypUADefStr(aCx, res, "platform", nsDependentCString(GypUAPlatform())) &&
            GypUADefStr(aCx, res, "platformVersion", nsCString()) &&
            GypUADefStr(aCx, res, "uaFullVersion", version);
  if (ok) {
    JS::Rooted<JS::Value> bv(aCx, JS::ObjectValue(*brands));
    ok = JS_DefineProperty(aCx, res, "brands", bv, JSPROP_ENUMERATE) &&
         JS_DefineProperty(aCx, res, "fullVersionList", bv, JSPROP_ENUMERATE);
  }
  if (ok) {
    ok = GypUADefBool(aCx, res, "mobile", GypUAMobile()) &&
         GypUADefBool(aCx, res, "wow64", false);
  }
  if (!ok) {
    args.rval().setUndefined();
    return true;
  }
  ErrorResult err;
  JS::Rooted<JS::Value> rv(aCx, JS::ObjectValue(*res));
  RefPtr<Promise> promise = Promise::Resolve(global, aCx, rv, err);
  if (err.Failed() || !promise) {
    err.SuppressException();
    args.rval().setUndefined();
    return true;
  }
  JS::Rooted<JS::Value> pv(aCx);
  if (!ToJSValue(aCx, *promise, &pv)) {
    args.rval().setUndefined();
    return true;
  }
  args.rval().set(pv);
  return true;
}

}  // namespace

void Navigator::GetUserAgentData(JSContext* aCx,
                                 JS::MutableHandle<JS::Value> aRetVal,
                                 ErrorResult& aRv) {
  JS::Rooted<JSObject*> data(aCx, JS_NewPlainObject(aCx));
  if (!data) {
    aRv.Throw(NS_ERROR_OUT_OF_MEMORY);
    return;
  }
  JS::Rooted<JSObject*> brands(aCx);
  if (!GypUABuildBrands(aCx, &brands)) {
    aRv.Throw(NS_ERROR_OUT_OF_MEMORY);
    return;
  }
  JS::Rooted<JS::Value> bv(aCx, JS::ObjectValue(*brands));
  if (!JS_DefineProperty(aCx, data, "brands", bv, JSPROP_ENUMERATE) ||
      !GypUADefBool(aCx, data, "mobile", GypUAMobile()) ||
      !GypUADefStr(aCx, data, "platform", nsDependentCString(GypUAPlatform()))) {
    aRv.Throw(NS_ERROR_OUT_OF_MEMORY);
    return;
  }
  JS::Rooted<JSFunction*> fn(
      aCx, JS_NewFunction(aCx, GypUAGetHighEntropyValues, 0, 0,
                          "getHighEntropyValues"));
  if (!fn) {
    aRv.Throw(NS_ERROR_OUT_OF_MEMORY);
    return;
  }
  JS::Rooted<JS::Value> fv(
      aCx, JS::ObjectValue(*reinterpret_cast<JSObject*>(fn.get())));
  if (!JS_DefineProperty(aCx, data, "getHighEntropyValues", fv,
                         JSPROP_ENUMERATE)) {
    aRv.Throw(NS_ERROR_OUT_OF_MEMORY);
    return;
  }
  aRetVal.setObject(*data);
}
// ===== Gypsophila UA-CH end =====
"""


def fail(msg):
    print("GYP_UACH_MISS %s" % msg, file=sys.stderr)
    return False


def patch_webidl(root):
    p = pathlib.Path(root) / "dom/webidl/Navigator.webidl"
    if not p.exists():
        return fail("Navigator.webidl")
    s = p.read_text(encoding="utf-8")
    if MARK in s:
        print("GYP_UACH_ALREADY Navigator.webidl")
        return True
    if WEBIDL_OLD not in s:
        return fail("Navigator.webidl anchor")
    p.write_text(s.replace(WEBIDL_OLD, WEBIDL_NEW, 1), encoding="utf-8")
    print("GYP_UACH_OK Navigator.webidl")
    return True


def patch_header(root):
    p = pathlib.Path(root) / "dom/base/Navigator.h"
    if not p.exists():
        return fail("Navigator.h")
    s = p.read_text(encoding="utf-8")
    if MARK in s:
        print("GYP_UACH_ALREADY Navigator.h")
        return True
    if H_OLD not in s:
        return fail("Navigator.h GetProduct")
    s = s.replace(H_OLD, H_NEW, 1)
    if H_INCLUDE_OLD in s:
        s = s.replace(H_INCLUDE_OLD, H_INCLUDE_NEW, 1)
    else:
        # 找不到 nsString.h 时退回：把 include 塞到第一个 #include 之后
        i = s.find("#include")
        j = s.find("\n", i)
        s = s[: j + 1] + '\n#include "js/RootingAPI.h"  // Gypsophila UA-CH\n#include "js/TypeDecls.h"    // Gypsophila UA-CH\n' + s[j + 1 :]
    p.write_text(s, encoding="utf-8")
    print("GYP_UACH_OK Navigator.h")
    return True


def patch_cpp(root):
    p = pathlib.Path(root) / "dom/base/Navigator.cpp"
    if not p.exists():
        return fail("Navigator.cpp")
    s = p.read_text(encoding="utf-8")
    if MARK in s:
        print("GYP_UACH_ALREADY Navigator.cpp")
        return True
    anchor = '#include "Navigator.h"\n'
    if anchor not in s:
        return fail("Navigator.cpp include anchor")
    s = s.replace(anchor, anchor + "\n" + CPP_INCLUDES, 1)
    if not s.endswith("\n"):
        s += "\n"
    s += CPP_IMPL
    p.write_text(s, encoding="utf-8")
    print("GYP_UACH_OK Navigator.cpp")
    return True


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    ok = patch_webidl(root) and patch_header(root) and patch_cpp(root)
    print("GYP_UACH_RESULT", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
