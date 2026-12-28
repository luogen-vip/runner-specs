#!/usr/bin/env python3
# 满天星引擎：UA 品牌标识补丁
# 目的：让 navigator.userAgent 带上 "Gypsophila/162.0"，一是页面/站点能识别内核，
#      二是自家基准页的「内核标记」不再显示"其他浏览器"。
# 位置：netwerk/protocol/http/nsHttpHandler.cpp 的 BuildUserAgent() 末尾。
import sys, pathlib

P = pathlib.Path("netwerk/protocol/http/nsHttpHandler.cpp")
MARK = "GYP_UA_TOKEN"

def fail(m):
    print("GYP_UATOKEN_RESULT FAIL " + m)
    sys.exit(1)

s = P.read_text()
if MARK in s:
    print("  已打过，跳过")
else:
    anchor = """  if (!isFirefox) {
    // App portion
    mUserAgent += ' ';
    mUserAgent += mAppName;
    mUserAgent += '/';
    mUserAgent += mAppVersion;
  }
}"""
    if anchor not in s:
        fail("BuildUserAgent 末尾锚点缺失")
    new = anchor[:-1] + """
  // 满天星引擎标识：紧跟在 Firefox 兼容 token 之后，不改变既有兼容语义
  // %s
  mUserAgent.AppendLiteral(" Gypsophila/" MOZILLA_UAVERSION);
}""" % MARK
    s = s.replace(anchor, new, 1)
    P.write_text(s)
    print("  BuildUserAgent 已插入品牌 token")

s = P.read_text()
ok = True
for name, cond in [
    ("包含 Gypsophila 字面量", 'AppendLiteral(" Gypsophila/"' in s),
    ("使用 MOZILLA_UAVERSION", 'Gypsophila/" MOZILLA_UAVERSION' in s),
    ("Firefox 兼容 token 仍在", "mCompatFirefox" in s),
]:
    print(("  OK   " if cond else "  MISS ") + name)
    ok = ok and cond
if not ok:
    fail("校验未通过")
print("GYP_UATOKEN_RESULT OK")
