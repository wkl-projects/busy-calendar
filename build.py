import os, sys, json, datetime as dt
import urllib.request
from icalendar import Calendar
import recurring_ical_events

URL = os.environ.get("OUTLOOK_ICS_URL", "").strip()
DAYS_AHEAD = 90

def fail(msg):
    print("CHECK FAILED:", msg)
    sys.exit(1)

if not URL:
    fail("No feed link set. Add the OUTLOOK_ICS_URL secret.")

try:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    data = urllib.request.urlopen(req, timeout=30).read()
except Exception as e:
    fail(f"Could not download the feed. Your company may be blocking it, or the link is wrong. Details: {e}")

if b"BEGIN:VCALENDAR" not in data:
    fail("The link did not return a calendar. It may be a login page, meaning publishing is blocked.")

cal = Calendar.from_ical(data)
now = dt.datetime.now(dt.timezone.utc)
today = now.replace(hour=0, minute=0, second=0, microsecond=0)
back = today - dt.timedelta(days=14)
start = back - dt.timedelta(days=(back.weekday() + 1) % 7)  # back up to the Sunday so whole weeks are covered
end = today + dt.timedelta(days=DAYS_AHEAD)
events = recurring_ical_events.of(cal).between(start, end)

# TEMPORARY DIAGNOSTIC: delete this block once the missing meetings are explained. It prints times and flags only, never titles.
print("DEBUG raw feed mentions of drop-off:", data.lower().count(b"drop-off"))
shown = 0
for ev in events:
    if "drop-off" in str(ev.get("SUMMARY", "")).lower() and shown < 8:
        shown += 1
        print("DEBUG", ev.get("DTSTART").dt, "to", ev.get("DTEND").dt, "TRANSP=", ev.get("TRANSP"), "STATUS=", ev.get("STATUS"))

blocks = []
free_counted = 0
for ev in events:
    s, e = ev.get("DTSTART").dt, ev.get("DTEND").dt
    all_day = not isinstance(s, dt.datetime)
    if all_day:
        s = dt.datetime.combine(s, dt.time.min, tzinfo=dt.timezone.utc)
        e = dt.datetime.combine(e, dt.time.min, tzinfo=dt.timezone.utc)
    if str(ev.get("STATUS", "")).upper() == "CANCELLED":
        continue
    if str(ev.get("TRANSP", "OPAQUE")) == "TRANSPARENT":
        if all_day:
            continue
        free_counted += 1
    blocks.append((s.astimezone(dt.timezone.utc), e.astimezone(dt.timezone.utc)))

blocks.sort()
merged = []
for s, e in blocks:
    if merged and s <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], e))
    else:
        merged.append((s, e))

print(f"Check passed: {len(events)} events read, {len(merged)} busy blocks, {free_counted} timed events marked free were counted as busy.")

busy_json = json.dumps([[s.isoformat(), e.isoformat()] for s, e in merged])
updated = dt.datetime.now(dt.timezone.utc).isoformat()
data_range = json.dumps([start.isoformat(), end.isoformat()])

PAGE = """<!doctype html>
<html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<title>My Availability</title>
<link rel='preconnect' href='https://fonts.googleapis.com'>
<link href='https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap' rel='stylesheet'>
<style>
 *{box-sizing:border-box}
 body{margin:0;min-height:100vh;font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;color:#1c2333;
  background:linear-gradient(135deg,#dbe7ff 0%,#efe3ff 45%,#ffe6ef 100%) fixed;padding:28px 14px}
 .wrap{max-width:1040px;margin:0 auto}
 .glass{background:rgba(255,255,255,.55);backdrop-filter:blur(18px) saturate(160%);-webkit-backdrop-filter:blur(18px) saturate(160%);
  border:1px solid rgba(255,255,255,.7);border-radius:20px;box-shadow:0 10px 40px rgba(60,70,120,.15)}
 header{padding:22px 26px;margin-bottom:16px}
 h1{margin:0;font-size:28px;font-weight:700;letter-spacing:-.02em}
 .sub{margin:6px 0 0;color:#4a5470;font-size:15px;line-height:1.5}
 .sub b{color:#1c2333}
 .bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:12px 16px;margin-bottom:16px}
 .seg{display:inline-flex;background:rgba(255,255,255,.6);border:1px solid rgba(120,130,170,.25);border-radius:12px;padding:3px}
 button{font:inherit;font-size:14px;font-weight:500;border:0;background:transparent;color:#3a4565;padding:8px 16px;border-radius:9px;cursor:pointer;transition:all .15s}
 button:hover{background:rgba(255,255,255,.8)}
 button.on{background:#2f5bea;color:#fff;box-shadow:0 2px 8px rgba(47,91,234,.4)}
 .nav button{border:1px solid rgba(120,130,170,.25);background:rgba(255,255,255,.6)}
 #label{font-size:18px;font-weight:600;margin-left:6px;letter-spacing:-.01em}
 .grow{flex:1}
 .legend{display:flex;gap:14px;font-size:13px;color:#4a5470;align-items:center}
 .sw{display:inline-block;width:14px;height:14px;border-radius:4px;vertical-align:-2px;margin-right:6px}
 .sw.b{background:linear-gradient(180deg,#ff6b6b,#e03a52)}
 .sw.f{background:#fff;border:1px solid #b8c0dc}
 #view{padding:14px;overflow-x:auto}
 .week{display:grid;grid-template-columns:54px repeat(7,minmax(96px,1fr));min-width:760px}
 .week .hd{text-align:center;padding:8px 2px 12px;font-size:13px;color:#4a5470}
 .week .hd b{display:block;font-size:20px;color:#1c2333;font-weight:700;margin-top:2px}
 .week .hd.today b{background:#2f5bea;color:#fff;border-radius:999px;width:34px;height:34px;line-height:34px;margin:2px auto 0}
 .tl{position:relative}
 .tl .t{height:48px;font-size:11px;color:#6b7596;text-align:right;padding-right:8px;transform:translateY(-7px)}
 .col{position:relative;border-left:1px solid rgba(120,130,170,.22)}
 .col .slot{height:48px;border-top:1px solid rgba(120,130,170,.18)}
 .col.we{background:rgba(120,130,170,.06)}
 .busy{position:absolute;left:4px;right:4px;border-radius:10px;padding:5px 8px;font-size:12px;font-weight:600;color:#fff;overflow:hidden;
  background:linear-gradient(180deg,rgba(255,107,107,.92),rgba(224,58,82,.92));box-shadow:0 4px 12px rgba(224,58,82,.3),inset 0 1px 0 rgba(255,255,255,.35);border:1px solid rgba(255,255,255,.4)}
 .busy small{display:block;font-weight:500;opacity:.9}
 .month{display:grid;grid-template-columns:repeat(7,minmax(90px,1fr));gap:6px;min-width:700px}
 .month .hd{text-align:center;font-size:12px;font-weight:600;color:#6b7596;padding:4px 0;text-transform:uppercase;letter-spacing:.06em}
 .cell{min-height:104px;border-radius:12px;padding:8px;background:rgba(255,255,255,.5);border:1px solid rgba(255,255,255,.7)}
 .cell.out{opacity:.45}
 .cell.today{outline:2px solid #2f5bea}
 .cell .n{font-weight:700;font-size:14px;margin-bottom:4px}
 .pill{background:linear-gradient(180deg,#ff6b6b,#e03a52);color:#fff;border-radius:7px;padding:2px 7px;margin-top:4px;font-size:11.5px;font-weight:600}
 .free{color:#1b8a4b;font-size:12px;font-weight:600;margin-top:2px}
 button:disabled{opacity:.35;cursor:default}
 button:disabled:hover{background:transparent}
 .hint{font-size:13px;color:#4a5470;margin:0 0 10px 4px}
 .cell[data-t]{cursor:pointer;transition:all .15s}
 .cell[data-t]:hover,.cell[data-t]:focus{background:rgba(255,255,255,.95);outline:2px solid #2f5bea}
 .cell.nodata{opacity:.35}
 .nd{font-size:11px;color:#6b7596}
 footer{text-align:center;font-size:12px;color:#6b7596;margin-top:14px}
</style></head><body><div class='wrap'>
<header class='glass'><h1>My Availability</h1>
<p class='sub'><b>Red</b> is busy. Anything else is <b>free</b>. Times are shown in your local time zone. To book time, please <b>email me</b> with a day and time.</p></header>
<div class='bar glass'>
 <div class='seg'><button id='bw' class='on'>Weekly</button><button id='bm'>Monthly</button></div>
 <div class='nav seg'><button id='prev' aria-label='Previous'>&#8249;</button><button id='today'>Today</button><button id='next' aria-label='Next'>&#8250;</button></div>
 <span id='label'></span><span class='grow'></span>
 <div class='legend'><span><i class='sw b'></i>Busy</span><span><i class='sw f'></i>Free</span></div>
</div>
<div id='view' class='glass'></div>
<footer>Last updated __UPDATED__</footer>
</div>
<script>
const BUSY = __BUSY__.map(function(b){return [new Date(b[0]), new Date(b[1])];});
const RANGE = __RANGE__.map(function(x){return new Date(x);});
let mode = 'week', anchor = new Date();
anchor.setHours(0,0,0,0);
const HR = 48; let START_H = 6, END_H = 21;
function startOfWeek(d){var x=new Date(d);x.setDate(x.getDate()-x.getDay());x.setHours(0,0,0,0);return x;}
function sameDay(a,b){return a.toDateString()===b.toDateString();}
function fmt(d){return d.toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});}
function clip(day){
  var a=new Date(day), b=new Date(day); b.setDate(b.getDate()+1);
  var out=[];
  BUSY.forEach(function(r){
    var s=r[0]>a?r[0]:a, e=r[1]<b?r[1]:b;
    if(s<e) out.push([s,e]);
  });
  return out;
}
function drawWeek(){
  var ws=startOfWeek(anchor), we=new Date(ws); we.setDate(we.getDate()+6);
  START_H = 6; END_H = 21;
  for(var k=0;k<7;k++){var dk=new Date(ws);dk.setDate(dk.getDate()+k);clip(dk).forEach(function(r){START_H=Math.min(START_H,r[0].getHours());END_H=Math.max(END_H,Math.min(24,(r[1].getHours()+(r[1].getMinutes()?1:0))||24));});}
  document.getElementById('label').textContent = ws.toLocaleDateString([], {month:'short',day:'numeric'}) + ' to ' + we.toLocaleDateString([], {month:'short',day:'numeric',year:'numeric'});
  var now=new Date();
  var h="<div class='week'><div></div>";
  for(var i=0;i<7;i++){var d=new Date(ws);d.setDate(d.getDate()+i);
    h+="<div class='hd"+(sameDay(d,now)?" today":"")+"'>"+d.toLocaleDateString([], {weekday:'short'})+"<b>"+d.getDate()+"</b></div>";}
  h+="<div class='tl'>";
  for(var hr=START_H;hr<END_H;hr++){h+="<div class='t'>"+new Date(2000,0,1,hr).toLocaleTimeString([], {hour:'numeric'})+"</div>";}
  h+="</div>";
  for(var i=0;i<7;i++){
    var d=new Date(ws);d.setDate(d.getDate()+i);
    var inner="";
    for(var hr=START_H;hr<END_H;hr++) inner+="<div class='slot'></div>";
    clip(d).forEach(function(r){
      var topMin=(r[0]-d)/60000-START_H*60, durMin=(r[1]-r[0])/60000;
      var top=Math.max(0,topMin)*HR/60;
      var ht=Math.min(durMin+Math.min(0,topMin),(END_H-START_H)*60-Math.max(0,topMin))*HR/60;
      if(ht>0) inner+="<div class='busy' style='top:"+top+"px;height:"+Math.max(ht,24)+"px'>"+(ht<34?fmt(r[0])+" - "+fmt(r[1]):"Busy<small>"+fmt(r[0])+" - "+fmt(r[1])+"</small>")+"</div>";
    });
    h+="<div class='col"+((d.getDay()===0||d.getDay()===6)?" we":"")+"'>"+inner+"</div>";
  }
  h+="</div>";
  document.getElementById('view').innerHTML=h;
}
function drawMonth(){
  var first=new Date(anchor.getFullYear(),anchor.getMonth(),1);
  document.getElementById('label').textContent=first.toLocaleDateString([], {month:'long',year:'numeric'});
  var now=new Date();
  var h="<div class='hint'>Click any day to open that week.</div><div class='month'>";
  ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].forEach(function(n){h+="<div class='hd'>"+n+"</div>";});
  var d=startOfWeek(first);
  for(var i=0;i<42;i++){
    var out=d.getMonth()!==first.getMonth();
    var spans=clip(d);
    var dEnd=new Date(d); dEnd.setDate(dEnd.getDate()+1);
    var nodata=(dEnd<=RANGE[0]||d>=RANGE[1]);
    h+="<div class='cell"+(out?" out":"")+(nodata?" nodata":"")+(sameDay(d,now)?" today":"")+"'"+(nodata?"":" data-t='"+d.getTime()+"' tabindex='0' role='button'")+"><div class='n'>"+d.getDate()+"</div>";
    if(nodata) h+="<div class='nd'>No data</div>";
    else if(spans.length===0) h+="<div class='free'>Free</div>";
    if(!nodata) spans.forEach(function(r){h+="<div class='pill'>"+fmt(r[0])+" - "+fmt(r[1])+"</div>";});
    h+="</div>";
    d=new Date(d); d.setDate(d.getDate()+1);
  }
  h+="</div>";
  document.getElementById('view').innerHTML=h;
}
function draw(){
  document.getElementById('bw').className = mode==='week'?'on':'';
  document.getElementById('bm').className = mode==='month'?'on':'';
  if(mode==='week') drawWeek(); else drawMonth();
  var minWeek=startOfWeek(new Date(RANGE[0].getTime()+43200000)), maxD=new Date(RANGE[1].getTime()-43200000);
  var atStart = mode==='week' ? startOfWeek(anchor)<=minWeek : (anchor.getFullYear()*12+anchor.getMonth() <= minWeek.getFullYear()*12+minWeek.getMonth());
  var atEnd = mode==='week' ? startOfWeek(anchor)>=startOfWeek(maxD) : (anchor.getFullYear()*12+anchor.getMonth() >= maxD.getFullYear()*12+maxD.getMonth());
  document.getElementById('prev').disabled=atStart;
  document.getElementById('next').disabled=atEnd;
}
document.getElementById('bw').onclick=function(){mode='week';draw();};
document.getElementById('bm').onclick=function(){mode='month';draw();};
document.getElementById('today').onclick=function(){anchor=new Date();anchor.setHours(0,0,0,0);draw();};
document.getElementById('prev').onclick=function(){if(mode==='week')anchor.setDate(anchor.getDate()-7);else {anchor.setDate(1);anchor.setMonth(anchor.getMonth()-1);}draw();};
document.getElementById('next').onclick=function(){if(mode==='week')anchor.setDate(anchor.getDate()+7);else {anchor.setDate(1);anchor.setMonth(anchor.getMonth()+1);}draw();};
document.getElementById('view').addEventListener('click',function(ev){var c=ev.target.closest('.cell[data-t]');if(c){anchor=new Date(parseInt(c.getAttribute('data-t'),10));anchor.setHours(0,0,0,0);mode='week';draw();}});
document.getElementById('view').addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){var c=ev.target.closest('.cell[data-t]');if(c){ev.preventDefault();c.click();}}});
draw();
</script></body></html>"""

html = PAGE.replace("__BUSY__", busy_json).replace("__RANGE__", data_range).replace("__UPDATED__", updated[:16].replace("T", " ") + " UTC")
open("index.html", "w").write(html)
