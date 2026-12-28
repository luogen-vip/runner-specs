import functools, http.server, json, os, tempfile, threading, time
from selenium import webdriver
from selenium.webdriver.firefox.options import Options as FxO
from selenium.webdriver.firefox.service import Service as FxS
from selenium.webdriver.chrome.options import Options as CrO

FEATURES = [
    "!!window.chrome",
    "typeof CSS.supports==='function' && CSS.supports('display','grid')",
    "CSS.supports('grid-template-rows','subgrid')",
    "CSS.supports('selector(:has(div))')",
    "CSS.supports('container-type','inline-size')",
    "CSS.supports('color','oklch(0.5 0.1 200)')",
    "CSS.supports('color','color-mix(in oklab, red, blue)')",
    "CSS.supports('backdrop-filter','blur(4px)')",
    "CSS.supports('height','100dvh')",
    "CSS.supports('aspect-ratio','1/1')",
    "CSS.supports('content-visibility','auto')",
    "CSS.supports('text-wrap','balance')",
    "CSS.supports('animation-timeline','scroll()')",
    "CSS.supports('anchor-name','--a')",
    "CSS.supports('view-transition-name','x')",
    "typeof HTMLDialogElement!=='undefined'",
    "typeof HTMLElement.prototype.showPopover==='function'",
    "typeof WebAssembly==='object'",
    "typeof SharedArrayBuffer!=='undefined'",
    "typeof OffscreenCanvas!=='undefined'",
    "typeof WebGL2RenderingContext!=='undefined'",
    "!!navigator.gpu",
    "typeof WebTransport!=='undefined'",
    "typeof VideoDecoder!=='undefined'",
    "typeof MediaSource!=='undefined'",
    "!!document.createElement('video').canPlayType('application/vnd.apple.mpegurl')",
    "!!navigator.requestMediaKeySystemAccess",
    "typeof PublicKeyCredential!=='undefined'",
    "typeof PaymentRequest!=='undefined'",
    "!!(navigator.credentials&&navigator.credentials.get)",
    "!!navigator.serviceWorker",
    "typeof PushManager!=='undefined'",
    "!!(navigator.clipboard&&navigator.clipboard.readText)",
    "typeof Notification!=='undefined'",
    "typeof Intl.Segmenter!=='undefined'",
    "typeof structuredClone==='function'",
    "typeof Array.prototype.at==='function'",
    "typeof Promise.withResolvers==='function'",
    "typeof Object.groupBy==='function'",
    "(function(){try{new RegExp('a','v');return true}catch(e){return false}})()",
    "typeof reportError==='function'",
    "!!navigator.sendBeacon",
    "typeof ResizeObserver!=='undefined'",
    "typeof IntersectionObserver!=='undefined'",
    "typeof CSSStyleSheet!=='undefined'&&!!CSSStyleSheet.prototype.replaceSync",
    "typeof HTMLTemplateElement!=='undefined'",
    "!!document.createElement('canvas').getContext",
    "!!(navigator.mediaDevices&&navigator.mediaDevices.getUserMedia)",
    "!!navigator.geolocation",
    "Array.isArray(navigator.userAgentData.brands)&&navigator.userAgentData.brands.length>=2",
    "typeof navigator.userAgentData.getHighEntropyValues==='function'",
    "!!(navigator.userAgentData&&navigator.userAgentData.brands&&navigator.userAgentData.brands.length)",
]

BENCH = r"""
function t(f){var a=[];for(var w=0;w<2;w++){f();}for(var i=0;i<5;i++){var s=performance.now();f();a.push(performance.now()-s);}a.sort(function(x,y){return x-y});return a[2];}
var r={};
r.sort=t(function(){var a=[];for(var i=0;i<800000;i++)a.push((i*2654435761)%1000003);a.sort(function(x,y){return x-y});});
r.json=t(function(){var o=[];for(var i=0;i<60000;i++)o.push({i:i,s:'x'+i,a:[1,2,3]});var s=JSON.stringify(o);JSON.parse(s);});
r.strcat=t(function(){var s='';for(var i=0;i<600000;i++)s+='ab'+i;});
r.dom=t(function(){var f=document.createDocumentFragment();for(var i=0;i<60000;i++){var e=document.createElement('div');e.className='c';e.textContent='n'+i;f.appendChild(e);}var st=document.getElementById('stage');st.appendChild(f);st.offsetHeight;st.textContent='';});
r.layout=t(function(){document.body.offsetHeight;});
r.restyle=t(function(){document.body.className='x';document.body.offsetHeight;document.body.className='';});
r.canvas=t(function(){var c=document.createElement('canvas');c.width=400;c.height=400;var g=c.getContext('2d');for(var i=0;i<120000;i++){g.fillStyle=i%2?'#f00':'#00f';g.fillRect(i%400,(i*7)%400,4,4);}});
r.math=t(function(){var s=0;for(var i=0;i<2000000;i++)s+=Math.sqrt(i)*Math.sin((i%360)*0.017);});
r.regex=t(function(){var s='';for(var i=0;i<10000;i++)s='a1b2c3d4-efgh'.replace(/([a-z])(\d)/g,'$2$1');return s;});
r.dom20k=t(function(){var f=document.createDocumentFragment();for(var i=0;i<20000;i++){var e=document.createElement('div');e.textContent='x'+i;f.appendChild(e);}return f.childNodes.length;});
r.canvas5k=t(function(){var c=document.createElement('canvas');c.width=400;c.height=400;var g=c.getContext('2d');for(var i=0;i<5000;i++){g.beginPath();g.arc((i*37)%400,(i*53)%400,6,0,6.2832);g.fill();}});
r.json3w=t(function(){var o=[];for(var i=0;i<30000;i++)o.push({id:i,name:'user_'+i,score:i*0.5,active:i%3===0,tags:['a','b','c']});var t=JSON.stringify(o);JSON.parse(t);});
JSON.stringify(r);
"""

PAGE_TPL = """<!doctype html><meta charset=utf-8><title>bench</title>
<style>.c{color:red;padding:1px}#g{display:grid;grid-template-columns:repeat(3,1fr);gap:4px}</style>
<div id=stage></div><div id=g><div class=c>1</div><div class=c>2</div><div class=c>3</div></div>
<script>
var FEATURES = __FEATURES__;
var BENCH = __BENCH__;
window.__feat = FEATURES.map(function(e){try{return [e, !!eval(e)]}catch(err){return [e,false]}});
window.__bench = function(){ return eval(BENCH); };
window.__deep = {ua: null, hev: null};
(function(){
  try{
    var u = navigator.userAgentData;
    window.__deep.ua = {
      isArray: Array.isArray(u && u.brands),
      brands: (u && u.brands) ? u.brands.map(function(b){ return b.brand + ':' + b.version; }) : null,
      mobile: u ? u.mobile : null,
      platform: u ? u.platform : null,
      hasFn: typeof (u && u.getHighEntropyValues) === 'function'
    };
    if (u && typeof u.getHighEntropyValues === 'function') {
      u.getHighEntropyValues(['platform','architecture','uaFullVersion']).then(function(v){
        window.__deep.hev = {ok:true, platform:v.platform, arch:v.architecture, full:v.uaFullVersion, thenable:!!(v && typeof v.then === 'function')};
      }, function(e){ window.__deep.hev = {ok:false, err:String(e)}; });
    }
  }catch(e){ window.__deep.ua = {err:String(e)}; }
})();
</script>"""

SITES = [
    "https://www.baidu.com",
    "https://www.bing.com",
    "https://github.com",
    "https://www.zhihu.com",
    "https://weibo.com",
    "https://www.bilibili.com",
    "https://www.taobao.com",
    "https://www.douyin.com",
]


def page_url():
    """用 127.0.0.1 提供页面：localhost 属安全上下文，AI 特性才不会被一律禁用。"""
    html = PAGE_TPL.replace("__FEATURES__", json.dumps(FEATURES)).replace("__BENCH__", json.dumps(BENCH))
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "index.html"), "w") as f:
        f.write(html)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=d)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    PORT = srv.server_address[1]
    return "http://127.0.0.1:%d/index.html" % PORT


def run_site(d, url, timeout=30):
    out = {}
    t0 = time.time()
    try:
        d.set_page_load_timeout(timeout)
        d.get(url)
        out["load_ms"] = round((time.time() - t0) * 1000)
        out["ready"] = d.execute_script("return document.readyState")
        out["nodes"] = d.execute_script("return document.getElementsByTagName('*').length")
        out["scripts"] = d.execute_script("return document.scripts.length")
        out["title"] = (d.title or "")[:40]
    except Exception as e:
        out["error"] = str(e).split("\n")[0][:120]
        out["load_ms"] = round((time.time() - t0) * 1000)
    return out


def suite(name, driver):
    res = {"name": name}
    try:
        res["ua"] = driver.execute_script("return navigator.userAgent")[:110]
        driver.get(page_url())
        feats = driver.execute_script("return window.__feat")
        res["features_pass"] = sum(1 for _, v in feats if v)
        res["features_total"] = len(feats)
        res["missing"] = [k for k, v in feats if not v]
        res["bench"] = {k: round(v, 1) for k, v in json.loads(driver.execute_script("return window.__bench()")).items()}
        time.sleep(0.6)
        res["ua_deep"] = driver.execute_script("return window.__deep")
    except Exception as e:
        res["page_error"] = str(e).split("\n")[0][:160]
    sites = {}
    for u in SITES:
        # 第一次导航含冷启动（DNS/连接池/JIT/磁盘缓存全空），单列为 cold_ms，
        # 不计入热态中位数，否则一次 5-8 秒的冷启动会污染整站结论。
        cold = run_site(driver, u)
        reps = [run_site(driver, u) for _ in range(3)]
        best = sorted(reps, key=lambda r: r.get("load_ms", 1 << 30))
        med = best[1]
        med["cold_ms"] = cold.get("load_ms")
        med["reps"] = [r.get("load_ms") for r in reps]
        med["errors"] = [r["error"] for r in reps if "error" in r][:1]
        sites[u] = med
    res["sites"] = sites
    return res


def pref_variants():
    """bench/prefs/*.json 里的每份参数都会在同一个 job、同一台机器上单独跑一遍。"""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prefs")
    out = []
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(d, f)) as fh:
                        out.append((f[:-5], json.load(fh)))
                except Exception:
                    pass
    return out


def make_fx(prefs=None, binary=None):
    fx = FxO()
    fx.add_argument("-headless")
    fx.add_argument("--width=1280")
    fx.add_argument("--height=900")
    fx.binary_location = binary or os.environ["FX"]
    if prefs:
        for k, v in prefs.items():
            fx.set_preference(k, v)
    return fx


def main():
    results = []
    fx = make_fx()
    try:
        d1 = webdriver.Firefox(options=fx, service=FxS("/usr/local/bin/geckodriver"))
        results.append(suite("GYPSOPHILA_Gecko162", d1))
        d1.quit()
    except Exception as e:
        results.append({"name": "GYPSOPHILA_Gecko162", "fatal": str(e)[:220]})
    if os.environ.get("FX2"):
        # 两个引擎的 libxul.so 同名，必须把库搜索路径切到第二个引擎自己的目录
        os.environ["LD_LIBRARY_PATH"] = os.path.dirname(os.path.abspath(os.environ["FX2"]))
        try:
            d2 = webdriver.Firefox(options=make_fx(binary=os.environ["FX2"]), service=FxS("/usr/local/bin/geckodriver"))
            results.append(suite("GYPSOPHILA_PGO", d2))
            d2.quit()
            os.environ["LD_LIBRARY_PATH"] = os.path.dirname(os.path.abspath(os.environ["FX"]))
        except Exception as e:
            results.append({"name": "GYPSOPHILA_PGO", "fatal": str(e)[:220]})
    variants = [] if os.environ.get("NO_VARIANTS") == "1" else pref_variants()
    for name, prefs in variants:
        label = "GEO__" + name
        try:
            d = webdriver.Firefox(options=make_fx(prefs), service=FxS("/usr/local/bin/geckodriver"))
            results.append(suite(label, d))
            d.quit()
        except Exception as e:
            results.append({"name": label, "fatal": str(e)[:220]})
    try:
        co = CrO()
        co.add_argument("--headless=new")
        co.add_argument("--no-sandbox")
        co.add_argument("--disable-dev-shm-usage")
        d2 = webdriver.Chrome(options=co)
        results.append(suite("CHROME", d2))
        d2.quit()
    except Exception as e:
        results.append({"name": "CHROME", "fatal": str(e)[:220]})
    print("RESULT_JSON_START")
    print(json.dumps(results, ensure_ascii=False))
    print("RESULT_JSON_END")


if __name__ == "__main__":
    main()
