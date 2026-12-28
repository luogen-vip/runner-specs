// 满天星引擎：SpiderMonkey 独立 shell 微基准
// 口径：每个基准 1 次热身 + 9 次采样，报中位数/最小/最大（中位数抗 runner 抖动）
var _p = (typeof print === 'function') ? print : function (x) { console.log(x); };
var items = [];
for (var i = 0; i < 60000; i++) {
  items.push({id: i, name: "user_" + i, score: i * 0.5, active: (i % 3 === 0), tags: ["a", "b", "c"]});
}
var txt = JSON.stringify(items);
_p("JSON_LEN " + txt.length);

var parts = [];
for (var i = 0; i < 60000; i++) parts.push("chunk" + i + "-value");

// 变序键文档：每 200 个对象换一次键序，用来检验缓存被"冲刷"时的表现
var shuffled = [];
for (var i = 0; i < 20000; i++) {
  var g = Math.floor(i / 200) % 4;
  if (g === 0) shuffled.push({aa: i, bb: i, cc: i, dd: i});
  else if (g === 1) shuffled.push({dd: i, cc: i, bb: i, aa: i});
  else if (g === 2) shuffled.push({bb: i, dd: i, aa: i, cc: i});
  else shuffled.push({cc: i, aa: i, dd: i, bb: i});
}
var stxt = JSON.stringify(shuffled);

var sink;

function bench(name, fn, reps) {
  reps = reps || 9;
  var t = [];
  for (var r = 0; r <= reps; r++) {
    var t0 = performance.now();
    fn();
    var d = performance.now() - t0;
    if (r > 0) t.push(d);
  }
  t.sort(function (a, b) { return a - b; });
  var med = t[Math.floor(t.length / 2)];
  _p("BENCH " + name + " median=" + med.toFixed(2) + " min=" + t[0].toFixed(2) + " max=" + t[t.length - 1].toFixed(2));
  return med;
}

bench("json_parse_6w", function () { sink = JSON.parse(txt); });
bench("json_parse_shuffled_2w", function () { sink = JSON.parse(stxt); });
bench("json_stringify_6w", function () { sink = JSON.stringify(items); });
bench("strcat_60w", function () {
  var s = "";
  for (var k = 0; k < 10; k++) for (var i = 0; i < parts.length; i++) s += parts[i];
  return s.length;
}, 5);
bench("obj_prop_10k20", function () {
  var out = [];
  for (var i = 0; i < 10000; i++) {
    var o = {};
    for (var k = 0; k < 20; k++) o["k" + k] = k;
    out.push(o);
  }
  return out.length;
}, 5);
bench("regex_replace_1w", function () {
  var s2 = "";
  for (var r = 0; r < 10000; r++) s2 = "a1b2c3d4-efgh".replace(/([a-z])(\d)/g, "$2$1");
  sink = s2;
}, 9);
bench("regex_replace_fn_1w", function () {
  var s3 = "";
  for (var r = 0; r < 10000; r++) s3 = "a1b2c3d4-efgh".replace(/([a-z])(\d)/g, function (m, a, b) { return b + a; });
  sink = s3;
}, 9);
bench("sort_200k", function () {
  var arr = [];
  for (var i = 0; i < 200000; i++) arr.push((i * 7919) % 200000);
  arr.sort(function (a, b) { return a - b; });
  sink = arr[0];
}, 5);
_p("DONE");
