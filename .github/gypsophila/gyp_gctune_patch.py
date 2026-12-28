#!/usr/bin/env python3
# 满天星引擎：JSON 解析 GC 门槛调整补丁
# 背景：JSON 解析从叶子往上建树，AutoSelectGCHeap 原本允许 1 次 nursery 回收就整体转老年代。
#      对分级构建的大 JSON，这会让大量中间对象过早晋升、抬升 tenuring/finalize 开销
#      （perf 里 GC 相关合计约 18%）。这里把允许次数放宽到 4，观察同机 A/B 变化。
# 注意：必须配合 gyp_json_keycache_patch.py（键缓存）之后再打，两者互不冲突。
import sys, pathlib

C = pathlib.Path("js/src/vm/JSONParser.cpp")
OLD = "gcHeap(cx, 1)"
NEW = "gcHeap(cx, 4)"

def fail(msg):
    print("GYP_GCTUNE_RESULT FAIL " + msg)
    sys.exit(1)

s = C.read_text()
if "gcHeap(cx, 4)" in s and OLD not in s:
    print("  已打过，跳过")
else:
    n = s.count(OLD)
    if n < 2:
        fail("锚点不足：找到 %d 处 gcHeap(cx, 1)" % n)
    s = s.replace(OLD, NEW)
    C.write_text(s)
    print("  替换 %d 处 gcHeap(cx, 1) -> gcHeap(cx, 4)" % n)

s = C.read_text()
ok = True
for name, cond in [
    ("构造与移动构造均为 4", s.count("gcHeap(cx, 4)") >= 2),
    ("无残留 1", OLD not in s),
    ("JSON 解析入口仍在", "parseJSON" in s or "JSONParser<" in s),
]:
    print(("  OK   " if cond else "  MISS ") + name)
    ok = ok and cond
if not ok:
    fail("校验未通过")
print("GYP_GCTUNE_RESULT OK")
