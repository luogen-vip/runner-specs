#!/usr/bin/env python3
# 满天星引擎：JSON 属性名缓存补丁
# 目标：消除 JSONFullParseHandler::setStringValue<PropertyName> 里每个属性名都走
#      AtomizeChars（哈希 + atom 表查找）的重复开销。
# 做法：基类里挂一张 16 槽直接映射缓存（键长 ≤16 才入缓存），命中直接复用 atom；
#      atom 以 JS::Value 存放，并在 trace() 里 TraceRoot，保证 GC 安全。
# 出处依据：perf 采样显示 json 负载中 AtomizeChars 占 7.4%、readString 相关合计 11.9%。
import sys, pathlib

H = pathlib.Path("js/src/vm/JSONParser.h")
C = pathlib.Path("js/src/vm/JSONParser.cpp")
MARK = "GYP_JSON_KEYCACHE"

def fail(msg):
    print("GYP_JSONKC_RESULT FAIL " + msg)
    sys.exit(1)

def patch_header():
    s = H.read_text()
    if MARK in s:
        print("  header 已打过，跳过")
        return
    anchor = "  ParseType parseType = ParseType::JSONParse;\n"
    if anchor not in s:
        fail("header 锚点缺失: parseType")
    add = anchor + """
  // %s：JSON 属性名缓存（满天星引擎）
  // 真实 JSON 里同一批键会在每个对象上重复出现，原先每出现一次都要
  // AtomizeChars 做哈希 + atom 表查找。命中缓存可直接复用已有 atom。
  static constexpr size_t GypKeyCacheSize = 16;   // 必须是 2 的幂
  static constexpr size_t GypKeyCacheMaxKey = 16; // 超过 16 字符的键不入缓存
  struct GypKeyCacheEntry {
    JS::Value atomVal;  // isString() 为真表示有效
    uint32_t length = 0;
    char16_t chars[GypKeyCacheMaxKey] = {};
  };
  GypKeyCacheEntry gypKeyCache[GypKeyCacheSize] = {};
  uint64_t gypKeyCacheHits = 0;
  uint64_t gypKeyCacheMisses = 0;
""" % MARK
    s = s.replace(anchor, add, 1)
    H.write_text(s)
    print("  header 插入完成")

def patch_trace():
    s = C.read_text()
    if "GYP_JSON_KEYCACHE_TRACE" in s:
        print("  trace 已打过，跳过")
        return
    old = '''void JSONFullParseHandlerAnyChar::trace(JSTracer* trc) {
  JS::TraceRoot(trc, &v, "JSONFullParseHandlerAnyChar current value");
}'''
    if old not in s:
        fail("trace 锚点缺失")
    new = '''void JSONFullParseHandlerAnyChar::trace(JSTracer* trc) {
  JS::TraceRoot(trc, &v, "JSONFullParseHandlerAnyChar current value");
  // GYP_JSON_KEYCACHE_TRACE
  for (size_t gypI = 0; gypI < GypKeyCacheSize; gypI++) {
    if (gypKeyCache[gypI].atomVal.isString()) {
      JS::TraceRoot(trc, &gypKeyCache[gypI].atomVal,
                    "Gypsophila JSON key cache entry");
    }
  }
}'''
    s = s.replace(old, new, 1)
    C.write_text(s)
    print("  trace 插入完成")

def patch_setstring():
    s = C.read_text()
    if "GYP_JSON_KEYCACHE_LOOKUP" in s:
        print("  setStringValue 已打过，跳过")
        return
    old = """  if constexpr (ST == JSONStringType::PropertyName) {
    str = AtomizeChars(cx, start.get(), length);
  } else {"""
    if old not in s:
        fail("setStringValue 锚点缺失")
    new = """  if constexpr (ST == JSONStringType::PropertyName) {
    // GYP_JSON_KEYCACHE_LOOKUP
    const CharT* gypChars = start.get();
    if (length <= GypKeyCacheMaxKey) {
      uint32_t gypIdx = (((uint32_t)(uint16_t)gypChars[0] * 31u) ^
                         ((uint32_t)(uint16_t)gypChars[length - 1] * 7u) ^
                         ((uint32_t)length * 131u)) &
                        (GypKeyCacheSize - 1);
      GypKeyCacheEntry& gypE = gypKeyCache[gypIdx];
      if (gypE.length == length && gypE.atomVal.isString()) {
        bool gypSame = true;
        for (size_t gypI = 0; gypI < length; gypI++) {
          if (gypE.chars[gypI] != (char16_t)gypChars[gypI]) {
            gypSame = false;
            break;
          }
        }
        if (gypSame) {
          gypKeyCacheHits++;
          v = gypE.atomVal;
          return true;
        }
      }
      gypKeyCacheMisses++;
      JSAtom* gypAtom = AtomizeChars(cx, gypChars, length);
      if (!gypAtom) {
        return false;
      }
      gypE.length = length;
      gypE.atomVal = JS::StringValue(gypAtom);
      for (size_t gypI = 0; gypI < length; gypI++) {
        gypE.chars[gypI] = (char16_t)gypChars[gypI];
      }
      v = JS::StringValue(gypAtom);
      return true;
    }
    str = AtomizeChars(cx, gypChars, length);
  } else {"""
    s = s.replace(old, new, 1)
    C.write_text(s)
    print("  setStringValue 插入完成")

def verify():
    h = H.read_text(); c = C.read_text()
    ok = True
    for name, cond in [
        ("header 有缓存字段", "GypKeyCacheSize = 16" in h),
        ("header 有 entry 结构", "struct GypKeyCacheEntry" in h),
        ("cpp 有 trace 循环", "GYP_JSON_KEYCACHE_TRACE" in c),
        ("cpp 有查缓存逻辑", "GYP_JSON_KEYCACHE_LOOKUP" in c),
        ("cpp 命中后直接 return", "gypKeyCacheHits++" in c),
    ]:
        print(("  OK   " if cond else "  MISS ") + name)
        ok = ok and cond
    if not ok:
        fail("校验未通过")

patch_header()
patch_trace()
patch_setstring()
verify()
print("GYP_JSONKC_RESULT OK")
