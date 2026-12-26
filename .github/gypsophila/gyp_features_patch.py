#!/usr/bin/env python3
"""满天星引擎：release 构建的 Web 特性门控补丁。
1) PaymentRequest：上游用 #if defined(NIGHTLY_BUILD) 硬门控，release 永远拿不到该接口。
   改为按 pref dom.payments.request.enabled 控制，并去掉区域/语言限制。
"""
import sys, re, pathlib

SIG = "bool PaymentRequest::PrefEnabled(JSContext* aCx, JSObject* aObj) {"
NEW = '''bool PaymentRequest::PrefEnabled(JSContext* aCx, JSObject* aObj) {
  // Gypsophila: 上游把 Web Payments 整体硬门控在 NIGHTLY_BUILD 内，
  // release 构建无论 pref 如何都拿不到 PaymentRequest 接口。
  // 这里改为纯 pref 控制，并去掉区域/语言的额外限制，让标准接口可被站点正常探测与构造。
  if (!XRE_IsContentProcess()) {
    return false;
  }
  return StaticPrefs::dom_payments_request_enabled();
}'''


def patch_payment_request(root):
    p = pathlib.Path(root) / "dom/payments/PaymentRequest.cpp"
    if not p.exists():
        print("GYP_MISS %s" % p, file=sys.stderr)
        return False
    s = p.read_text(encoding="utf-8")
    if "Gypsophila: 上游把 Web Payments" in s:
        print("GYP_ALREADY patched PaymentRequest.cpp")
        return True
    i = s.find(SIG)
    if i < 0:
        print("GYP_MISS signature in PaymentRequest.cpp", file=sys.stderr)
        return False
    tail_marker = "#else\n  return false;\n#endif\n}"
    j = s.find(tail_marker, i)
    if j < 0:
        print("GYP_MISS tail marker in PrefEnabled", file=sys.stderr)
        return False
    end = j + len(tail_marker)
    s = s[:i] + NEW + s[end:]
    p.write_text(s, encoding="utf-8")
    print("GYP_PATCH_OK PaymentRequest.cpp")
    return True


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    ok = patch_payment_request(root)
    print("GYP_FEATURES_RESULT", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
