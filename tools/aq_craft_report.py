# -*- coding: utf-8 -*-
"""制造台配方 / 研究成果 → 科技树式离线单文件 HTML（两个 Tab）

- Tab「制造台配方」：按 弹药/装备/药品/战术道具 四棵树，每棵树横排配方节点（带图）
- Tab「研究成果」：选一个配方，展开它的研究树（成果类型 → 各档位，带参考研究分）

数据：https://aqtwwx.qq.com/cp/a20260909ca/js/data.js
图片：https://game.gtimg.cn/images/aqwx/cp/a20260909ca/img_<formula_id>.png

用法：
    python tools\\aq_craft_report.py              下载缺图 → 生成 → 打开
    python tools\\aq_craft_report.py --no-open    只生成
    python tools\\aq_craft_report.py --refetch    强制重下全部图片
"""
import base64
import io
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRAFT = os.path.join(ROOT, "assets", "craft")
DATA = os.path.join(CRAFT, "recipes.json")
IMGDIR = os.path.join(CRAFT, "img")
OUT = os.path.join(CRAFT, "制造台配方总表.html")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

IMG_URL = "https://game.gtimg.cn/images/aqwx/cp/a20260909ca/img_%s.png"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120",
      "Referer": "https://aqtwwx.qq.com/cp/a20260909ca/index.html"}


def fetch_imgs(fids, refetch=False):
    os.makedirs(IMGDIR, exist_ok=True)
    got = 0
    for fid in fids:
        p = os.path.join(IMGDIR, "img_%s.png" % fid)
        if not refetch and os.path.exists(p) and os.path.getsize(p) > 500:
            continue
        try:
            req = urllib.request.Request(IMG_URL % fid, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                io.open(p, "wb").write(r.read())
            got += 1
            time.sleep(0.12)
        except Exception as e:
            print("  ! img_%s 失败 %s" % (fid, e))
    if got:
        print("  新下载 %d 张图" % got)


def img_b64(fid):
    p = os.path.join(IMGDIR, "img_%s.png" % fid)
    if not os.path.exists(p):
        return ""
    return "data:image/png;base64," + base64.b64encode(io.open(p, "rb").read()).decode()


TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>暗区突围 · 制造台</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}
body{margin:0;background:#0a0e14;color:#c9d1d9;
 font:14px/1.65 "Microsoft YaHei",system-ui,sans-serif;
 background-image:radial-gradient(circle at 20% 0%,#161d29 0%,#0a0e14 55%)}
header{position:sticky;top:0;z-index:20;background:#0d131c;border-bottom:1px solid #232b36;
 padding:13px 22px 0}
.tline{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
h1{margin:0;font-size:16px;color:#e6edf3;font-weight:700;letter-spacing:.4px}
h1 span{color:#e8722a}
.hint{font-size:11.5px;color:#6b7787}
.tabs{display:flex;gap:6px;margin-top:11px}
.tab{background:#131a24;border:1px solid #232b36;border-bottom:none;
 color:#8b98a8;padding:9px 20px;border-radius:9px 9px 0 0;font-size:13.5px;
 cursor:pointer;font-weight:600;position:relative;top:1px}
.tab:hover{color:#c9d1d9;background:#182130}
.tab.on{background:#0a0e14;color:#e8722a;border-color:#2d3a4a;
 box-shadow:inset 0 2px 0 #e8722a}
main{padding:20px 22px 80px;max-width:1560px;margin:0 auto}
.hide{display:none!important}
.bar{display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin-bottom:18px}
input{flex:1;min-width:220px;background:#111823;border:1px solid #232b36;color:#c9d1d9;
 padding:8px 13px;border-radius:7px;font-size:13px;outline:none}
input:focus{border-color:#e8722a;box-shadow:0 0 0 3px #e8722a20}
.chip{background:#131a24;border:1px solid #232b36;color:#8b98a8;padding:5px 13px;
 border-radius:14px;font-size:12px;cursor:pointer;white-space:nowrap}
.chip:hover{border-color:#e8722a;color:#c9d1d9}
.chip.on{background:#e8722a;border-color:#e8722a;color:#fff;font-weight:600}
.cnt{font-size:12px;color:#6b7787;margin-left:auto}

/* ============ 树通用 ============ */
.treebox{background:#0d131c;border:1px solid #1d2632;border-radius:12px;
 padding:16px 18px;margin-bottom:16px}
.groot{display:inline-flex;align-items:center;gap:9px;background:#131a24;
 border:1px solid #2d3a4a;border-left:3px solid #e8722a;border-radius:8px;
 padding:7px 15px;font-weight:700;color:#e6edf3;font-size:13.5px}
.groot em{font-style:normal;font-size:11px;color:#6b7787;font-weight:400}
.groot .dot{width:8px;height:8px;border-radius:50%;background:#e8722a;
 box-shadow:0 0 8px #e8722a90}
.gline{display:flex;gap:16px;padding:20px 0 4px 8px;overflow-x:auto;
 position:relative;scrollbar-width:thin}
.gline::-webkit-scrollbar{height:7px}
.gline::-webkit-scrollbar-thumb{background:#232b36;border-radius:4px}
.gline::before{content:"";position:absolute;left:8px;right:8px;top:10px;height:2px;
 background:#2d3a4a;border-radius:1px}
.rnode{flex:0 0 auto;width:126px;position:relative;background:#111823;
 border:1px solid #232b36;border-radius:10px;padding:10px 10px 11px;text-align:center;
 cursor:pointer;transition:.16s}
.rnode::before{content:"";position:absolute;left:50%;top:-12px;width:2px;height:12px;
 background:#2d3a4a}
.rnode:hover{border-color:#e8722a;transform:translateY(-3px);
 box-shadow:0 8px 22px #0006,0 0 0 1px #e8722a40}
.rnode .pic{width:64px;height:64px;margin:0 auto 7px;display:flex;
 align-items:center;justify-content:center}
.rnode .pic img{max-width:100%;max-height:100%;filter:drop-shadow(0 3px 6px #0008)}
.rnode b{display:block;font-size:11.8px;color:#dfe7ef;font-weight:600;
 line-height:1.35;word-break:break-all}
.rnode small{display:block;font-size:10.5px;color:#6b7787;margin-top:3px}
.tip{font-size:11.5px;color:#4d5866;margin:6px 0 0}

/* ============ 研究树 ============ */
.picker{display:flex;gap:8px;overflow-x:auto;padding:4px 0 12px;scrollbar-width:thin}
.picker::-webkit-scrollbar{height:7px}
.picker::-webkit-scrollbar-thumb{background:#232b36;border-radius:4px}
.pchip{flex:0 0 auto;display:flex;align-items:center;gap:8px;background:#111823;
 border:1px solid #232b36;border-radius:9px;padding:6px 12px 6px 7px;
 cursor:pointer;font-size:12px;color:#8b98a8;white-space:nowrap;transition:.15s}
.pchip img{width:30px;height:30px;object-fit:contain}
.pchip:hover{border-color:#e8722a;color:#c9d1d9}
.pchip.on{background:#1a1207;border-color:#e8722a;color:#ffb877;font-weight:600}

.rtree{display:flex;align-items:flex-start;gap:0}
.rroot{flex:0 0 auto;width:150px;background:#131a24;border:1px solid #2d3a4a;
 border-radius:11px;padding:12px;text-align:center;position:relative;
 border-top:3px solid #e8722a}
.rroot img{width:70px;height:70px;object-fit:contain;
 filter:drop-shadow(0 4px 8px #0009);margin-bottom:6px}
.rroot b{display:block;font-size:13px;color:#fff;line-height:1.35}
.rroot small{display:block;font-size:11px;color:#6b7787;margin-top:4px}
.rroot::after{content:"";position:absolute;right:-30px;top:50%;width:30px;height:2px;
 background:#2d3a4a}

.branches{flex:1;display:flex;flex-direction:column;gap:11px;
 position:relative;padding-left:30px;min-width:0}
.branch{position:relative}
.branch::before{content:"";position:absolute;left:-18px;top:0;width:2px;
 height:100%;background:#2d3a4a}
.branch:first-child::before{top:24px;height:calc(100% - 24px)}
.branch:last-child::before{height:24px}
.branch:only-child::before{display:none}
.branch::after{content:"";position:absolute;left:-18px;top:24px;width:16px;
 height:2px;background:#2d3a4a}

.bnode{display:inline-flex;align-items:center;gap:9px;background:#131a24;
 border:1px solid #2d3a4a;border-radius:8px;padding:6px 14px;font-size:12.8px;
 font-weight:600;color:#e6edf3;position:relative;z-index:1}
.bnode .q{font-size:10.5px;letter-spacing:1px}
.bnode .eff{font-size:11px;color:#6b7787;font-weight:400}

.leaves{display:flex;flex-wrap:wrap;gap:8px;padding:8px 0 3px 26px;position:relative}
.leaves::before{content:"";position:absolute;left:10px;top:0;bottom:14px;width:2px;
 background:#2d3a4a}
.leaves::after{content:"";position:absolute;left:10px;top:calc(50% - 4px);width:8px;
 height:2px;background:#2d3a4a}
.leaf{position:relative;background:#0f1620;border:1px solid #232b36;
 border-left:3px solid #4a5868;border-radius:7px;padding:7px 12px;
 max-width:340px;transition:.15s}
.leaf::before{content:"";position:absolute;left:-16px;top:50%;width:16px;height:2px;
 background:#2d3a4a}
.leaf:hover{border-color:#3d4d61;background:#111d2a}
.leaf .lt{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.leaf .ln{font-size:12.3px;color:#9fc3ff;font-weight:600}
.leaf .sc{font-size:11px;color:#e8722a;background:#e8722a1a;border:1px solid #e8722a35;
 padding:1px 8px;border-radius:9px;white-space:nowrap}
.leaf .ld{font-size:11.8px;color:#93a3b5;margin-top:3px}
.q1{border-left-color:#9aa4b2}.q2{border-left-color:#5ac8fa}
.q3{border-left-color:#4cd964}.q4{border-left-color:#ffcc00}
.q5{border-left-color:#b06bff}.q6{border-left-color:#ff3b30}
footer{text-align:center;font-size:11.5px;color:#3d4855;padding:24px}
footer a{color:#58a6ff;text-decoration:none}
.empty{color:#4d5866;font-size:13px;padding:40px 0;text-align:center}
</style></head><body>
<header>
  <div class="tline">
    <h1>暗区突围无限小助手 · <span>制造台</span></h1>
    <span class="hint">@@NREC@@ 个配方 · @@NAFFIX@@ 条研究成果 · 数据源 aqtwwx.qq.com</span>
  </div>
  <div class="tabs">
    <button class="tab on" data-tab="recipe">🌳 制造台配方</button>
    <button class="tab" data-tab="research">🔬 研究成果</button>
  </div>
</header>
<main>
  <section id="tab-recipe">
    <div class="bar">
      <input id="q1" placeholder="搜索配方名 / 研究成果 / 效果说明…">
      <span class="cnt" id="c1"></span>
    </div>
    <div id="rforest"></div>
  </section>

  <section id="tab-research" class="hide">
    <div class="bar">
      <div class="pchip-wrap picker" id="picker"></div>
    </div>
    <div class="bar" style="margin:-4px 0 14px">
      <input id="q2" placeholder="搜索这个配方的研究成果…">
      <span class="cnt" id="c2"></span>
    </div>
    <div id="rtree-box"></div>
  </section>
</main>
<footer>作者 B站：<a href="https://space.bilibili.com/3494374512004011"
 target="_blank">爱玩游戏的鱼干</a>　·　UID 3494374512004011</footer>

<script id="payload" type="application/json">@@DATA@@</script>
<script id="imgs" type="application/json">@@IMGS@@</script>
<script>
var DATA = JSON.parse(document.getElementById('payload').textContent);
var IMGS = JSON.parse(document.getElementById('imgs').textContent);
var QC = {1:'#9aa4b2',2:'#4cd964',3:'#4a9eff',4:'#b06bff',5:'#ffb400',6:'#ff3b30'};

function stars(qs){
  if(!qs||!qs.length) return '<i style="color:#4b5563">—</i>';
  return qs.map(function(v){return '<i style="color:'+(QC[v]||'#8fb4e8')+'">◆</i>'}).join('');
}
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}

/* ---------- Tab 切换 ---------- */
document.querySelectorAll('.tab').forEach(function(b){
  b.addEventListener('click',function(){
    document.querySelectorAll('.tab').forEach(function(x){x.classList.remove('on')});
    b.classList.add('on');
    document.getElementById('tab-recipe').classList.toggle('hide', b.dataset.tab!=='recipe');
    document.getElementById('tab-research').classList.toggle('hide', b.dataset.tab!=='research');
  });
});

/* ---------- Tab1：配方森林 ---------- */
var ORDER = ['装备','弹药','药品','战术道具'];
var TYPES = ORDER.filter(function(t){return DATA.some(function(r){return r.type===t})})
  .concat(Array.from(new Set(DATA.map(function(r){return r.type}))).filter(function(t){
    return ORDER.indexOf(t)<0}));

function renderForest(kw){
  kw = (kw||'').trim().toLowerCase();
  var html = '', shown = 0;
  TYPES.forEach(function(t){
    var grp = DATA.filter(function(r){return r.type===t});
    var vis = grp.filter(function(r){
      return !kw || (r.Name+' '+r.ShortName+' '+JSON.stringify(r.affixList)).toLowerCase().indexOf(kw)>=0;
    });
    if(!vis.length) return;
    shown += vis.length;
    html += '<div class="treebox"><div class="groot"><span class="dot"></span>'
      + esc(t) + ' <em>' + vis.length + ' / ' + grp.length + '</em></div>'
      + '<div class="gline">'
      + vis.map(function(r){
          var src = IMGS[r.formula_id] || '';
          return '<div class="rnode" data-fid="'+r.formula_id+'">'
            + '<div class="pic">' + (src?'<img src="'+src+'">':'') + '</div>'
            + '<b>'+esc(r.ShortName||r.Name)+'</b>'
            + '<small>'+r.affixList.length+' 种研究成果</small></div>';
        }).join('')
      + '</div></div>';
  });
  document.getElementById('rforest').innerHTML = html || '<div class="empty">没有匹配的配方</div>';
  document.getElementById('c1').textContent = '显示 ' + shown + ' / ' + DATA.length;
  document.querySelectorAll('.rnode').forEach(function(n){
    n.addEventListener('click',function(){
      var fid = +n.dataset.fid;
      document.querySelector('.tab[data-tab="research"]').click();
      selectRecipe(fid);
    });
  });
}

/* ---------- Tab2：研究树 ---------- */
var CUR = DATA[0] ? DATA[0].formula_id : null;

function renderPicker(){
  document.getElementById('picker').innerHTML = DATA.map(function(r){
    var src = IMGS[r.formula_id] || '';
    return '<div class="pchip'+(r.formula_id===CUR?' on':'')+'" data-fid="'+r.formula_id+'">'
      + (src?'<img src="'+src+'">':'') + esc(r.ShortName||r.Name) + '</div>';
  }).join('');
  document.querySelectorAll('.pchip').forEach(function(c){
    c.addEventListener('click',function(){ selectRecipe(+c.dataset.fid) });
  });
}

function selectRecipe(fid){
  CUR = fid;
  document.querySelectorAll('.pchip').forEach(function(c){
    c.classList.toggle('on', +c.dataset.fid===fid);
  });
  renderTree(document.getElementById('q2').value);
}

function renderTree(kw){
  var r = DATA.find(function(x){return x.formula_id===CUR});
  if(!r){document.getElementById('rtree-box').innerHTML='<div class="empty">没有数据</div>';return}
  kw = (kw||'').trim().toLowerCase();
  var src = IMGS[r.formula_id] || '';
  var types = r.affixList || [];
  var total = 0, html = '<div class="treebox"><div class="rtree">'
    + '<div class="rroot">' + (src?'<img src="'+src+'">':'')
    + '<b>'+esc(r.Name)+'</b>'
    + '<small>'+esc(r.type)+' · '+types.length+' 类研究成果</small></div>'
    + '<div class="branches">';

  types.forEach(function(a){
    var kids = a.childrens || [];
    var vk = kids.filter(function(c){
      return !kw || (c.note+' '+(c.effect_text||'')).toLowerCase().indexOf(kw)>=0
             || (a.note||'').toLowerCase().indexOf(kw)>=0;
    });
    if(kw && !vk.length) return;
    total += vk.length;
    html += '<div class="branch">'
      + '<div class="bnode"><span class="q">'+stars(a.qualitys)+'</span>'
      + esc(a.note) + '<span class="eff">'+esc(a.effect_name||'')+'</span></div>';
    if(vk.length){
      html += '<div class="leaves">' + vk.map(function(c){
        return '<div class="leaf q'+(c.quality||0)+'">'
          + '<div class="lt"><span class="ln">'+stars(c.quality?[c.quality]:[])+' '
          + esc(c.note)+'</span>'
          + '<span class="sc">参考研究分 '+esc(c.score)+'</span></div>'
          + '<div class="ld">'+esc(c.effect_text)+'</div></div>';
      }).join('') + '</div>';
    }
    html += '</div>';
  });

  html += '</div></div></div>';
  document.getElementById('rtree-box').innerHTML = html;
  document.getElementById('c2').textContent = '显示 ' + total + ' 条';
}

/* ---------- 绑定 ---------- */
document.getElementById('q1').addEventListener('input',function(){
  renderForest(this.value);
});
document.getElementById('q2').addEventListener('input',function(){
  renderTree(this.value);
});
renderForest('');
renderPicker();
renderTree('');
</script></body></html>"""


def build(refetch=False):
    d = json.load(io.open(DATA, encoding="utf-8"))
    recs = d.get("recipes") or []
    recs.sort(key=lambda r: (r.get("type") or "", r.get("Name") or ""))

    fids = sorted({r.get("formula_id") for r in recs if r.get("formula_id") is not None})
    print("检查 %d 张配方图片…" % len(fids))
    fetch_imgs(fids, refetch)

    imgs = {}
    for r in recs:
        fid = r.get("formula_id")
        if fid is not None:
            b = img_b64(fid)
            if b:
                imgs[str(fid)] = b

    payload = json.dumps(recs, ensure_ascii=False)
    imgjson = json.dumps(imgs, ensure_ascii=False)
    # 防止数据里出现 </script> 打断 HTML
    payload = payload.replace("</", "<\\/")
    imgjson = imgjson.replace("</", "<\\/")

    total_affix = sum(len(r.get("affixList") or []) for r in recs)
    doc = TEMPLATE
    doc = doc.replace("@@NREC@@", str(len(recs)))
    doc = doc.replace("@@NAFFIX@@", str(total_affix))
    doc = doc.replace("@@IMGS@@", imgjson)
    doc = doc.replace("@@DATA@@", payload)

    io.open(OUT, "w", encoding="utf-8").write(doc)
    print("已生成 %s（%.1f KB，内嵌 %d 张图）"
          % (OUT, len(doc.encode("utf-8")) / 1024.0, len(imgs)))
    return OUT


if __name__ == "__main__":
    p = build(refetch="--refetch" in sys.argv)
    if "--no-open" not in sys.argv and os.path.exists(EDGE):
        subprocess.Popen([EDGE, p])
        print("已用 Edge 打开")
