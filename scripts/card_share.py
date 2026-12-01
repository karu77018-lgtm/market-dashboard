"""Full-screen view of any card for SNS screenshots (display only).

At load, a small "⛶ 全画面" button is put just above each card: every `.card` that is a direct child of a tab
section (the Publish tab keeps its own share cards and buttons) and the cards above the tabs (`#...-card` outside
the sections).  Tapping it moves that card into a full-screen layer (the node itself, so charts and toggles keep
working), with the section heading above it.  The card is zoomed down to fit one screen when it is taller than the
screen (a very tall card is shown at full width and scrolls instead).  Closed "説明" folds and other closed
<details> are hidden there, and the ✕ fades after a few seconds like the Publish tab's full-screen view (tap to show
it again).  Closing puts the card back where it was.  Nothing else on the page changes.
"""
from __future__ import annotations

import re

STYLE_ID = "card-share-style"
SCRIPT_ID = "card-share-script"

STYLE = (
    f'<style id="{STYLE_ID}">'
    '.cfs-bar{display:flex;justify-content:flex-end;margin:2px 0 -4px}'
    '.cfs-btn{font-size:10.5px;font-weight:700;color:#5d6155;background:transparent;border:1px solid rgba(0,0,0,.14);'
    'border-radius:999px;padding:2px 9px;line-height:1.5;cursor:pointer}.cfs-btn:active{opacity:.6}'
    '.cfs-ov{position:fixed;inset:0;z-index:99990;background:#eceae3;display:flex;align-items:center;justify-content:center;'
    'overflow:hidden;padding:calc(env(safe-area-inset-top,0px) + 12px) 12px calc(env(safe-area-inset-bottom,0px) + 12px)}'
    '.cfs-ov.cfs-scroll{align-items:flex-start;overflow-y:auto;-webkit-overflow-scrolling:touch}'
    '.cfs-stage{width:min(100%,560px)}'
    '.cfs-stage>.card,.cfs-stage>[id$="-card"]{margin:0!important}'
    '.cfs-title .msec{margin:0 0 8px}'
    '.cfs-ov details:not([open]){display:none!important}'
    '.cfs-close{position:fixed;top:calc(env(safe-area-inset-top,0px) + 10px);right:10px;z-index:99991;width:34px;height:34px;'
    'display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:700;color:#fff;background:rgba(0,0,0,.45);'
    'border:1px solid rgba(255,255,255,.3);border-radius:50%;cursor:pointer;transition:opacity .3s}'
    '.cfs-ov.cfs-hide .cfs-close{opacity:0;pointer-events:none}'
    'body.cfs-lock{overflow:hidden}'
    '</style>'
)

SCRIPT = (
    f'<script id="{SCRIPT_ID}">(function(){{'
    'var ov=null,slot=null,title=null,cur=null,mark=null,timer=null;'
    'function targets(){var out=[];'
    'document.querySelectorAll(\'section[id^="t-"]:not(#t-post1)>.card\').forEach(function(c){out.push(c);});'
    'document.querySelectorAll(\'div[id$="-card"]\').forEach(function(c){if(!c.closest("section")&&!c.parentNode.closest(\'[id$="-card"]\'))out.push(c);});'
    'return out;}'
    'function heading(c){var p=c.previousElementSibling;while(p){if(p.classList&&p.classList.contains("msec"))return p;p=p.previousElementSibling;}return null;}'
    'function showUi(){if(!ov)return;ov.classList.remove("cfs-hide");clearTimeout(timer);timer=setTimeout(function(){ov.classList.add("cfs-hide");},2800);}'
    'function build(){ov=document.createElement("div");ov.className="cfs-ov";ov.style.display="none";'
    'var st=document.createElement("div");st.className="cfs-stage";title=document.createElement("div");title.className="cfs-title";'
    'slot=document.createElement("div");st.appendChild(title);st.appendChild(slot);ov.appendChild(st);'
    'var x=document.createElement("button");x.className="cfs-close";x.type="button";x.textContent="\\u2715";'
    'x.addEventListener("click",function(e){e.stopPropagation();close();});ov.appendChild(x);'
    'ov.addEventListener("click",showUi);document.body.appendChild(ov);}'
    'function fit(){var st=ov.firstChild;st.style.zoom="";ov.classList.remove("cfs-scroll");'
    'var cs=getComputedStyle(ov),avail=ov.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom);'
    'var h=st.getBoundingClientRect().height;if(h<=avail)return;var s=avail/h;'
    'if(s<0.5){ov.classList.add("cfs-scroll");return;}st.style.zoom=s;}'
    'function open(c){if(!ov)build();close();cur=c;mark=document.createComment("cfs");c.parentNode.insertBefore(mark,c);'
    'title.innerHTML="";var h=heading(c);if(h)title.appendChild(h.cloneNode(true));'
    'slot.appendChild(c);ov.style.display="flex";ov.scrollTop=0;document.body.classList.add("cfs-lock");'
    'try{window.dispatchEvent(new Event("resize"));}catch(e){}fit();showUi();}'
    'function close(){if(!cur)return;mark.parentNode.insertBefore(cur,mark);mark.remove();cur=null;mark=null;'
    'ov.style.display="none";document.body.classList.remove("cfs-lock");clearTimeout(timer);'
    'try{window.dispatchEvent(new Event("resize"));}catch(e){}}'
    'function run(){targets().forEach(function(c){var p=c.previousElementSibling;if(p&&p.classList.contains("cfs-bar"))return;'
    'var bar=document.createElement("div");bar.className="cfs-bar";var b=document.createElement("button");b.type="button";'
    'b.className="cfs-btn";b.textContent="\\u26F6 \\u5168\\u753b\\u9762";b.addEventListener("click",function(){open(c);});'
    'bar.appendChild(b);c.parentNode.insertBefore(bar,c);});'
    'document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});'
    'window.addEventListener("resize",function(){if(cur)fit();});}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){setTimeout(run,0);});else setTimeout(run,0);'
    '})();</script>'
)

STYLE_RE = re.compile(rf'<style id="{STYLE_ID}">.*?</style>', re.S)
SCRIPT_RE = re.compile(rf'<script id="{SCRIPT_ID}">.*?</script>', re.S)


def apply(text: str) -> str:
    out = SCRIPT_RE.sub("", STYLE_RE.sub("", text))
    if "</head>" not in out or "</body>" not in out:
        return text
    out = out.replace("</head>", STYLE + "</head>", 1)
    i = out.rfind("</body>")
    return out[:i] + SCRIPT + out[i:]
