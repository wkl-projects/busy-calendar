import os, sys, json, datetime as dt
import urllib.request
from zoneinfo import ZoneInfo
from icalendar import Calendar
import recurring_ical_events

URL = os.environ.get('OUTLOOK_ICS_URL', '').strip()
DAYS_AHEAD = 90
PT = ZoneInfo('America/Los_Angeles')

def fail(msg):
    print('CHECK FAILED:', msg)
    sys.exit(1)

if not URL:
    fail('No feed link set. Add the OUTLOOK_ICS_URL secret.')

try:
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
    data = urllib.request.urlopen(req, timeout=30).read()
except Exception as e:
    fail(f'Could not download the feed. Your company may be blocking it, or the link is wrong. Details: {e}')

if b'BEGIN:VCALENDAR' not in data:
    fail('The link did not return a calendar. It may be a login page, meaning publishing is blocked.')

def to_utc(x):
    # all-day dates and floating times are treated as Pacific Time
    if not isinstance(x, dt.datetime):
        x = dt.datetime.combine(x, dt.time.min)
    if x.tzinfo is None:
        x = x.replace(tzinfo=PT)
    return x.astimezone(dt.timezone.utc)

cal = Calendar.from_ical(data)
now = dt.datetime.now(dt.timezone.utc)
today = now.replace(hour=0, minute=0, second=0, microsecond=0)
back = today - dt.timedelta(days=14)
start = back - dt.timedelta(days=(back.weekday() + 1) % 7)  # back up to the Sunday so whole weeks are covered
end = today + dt.timedelta(days=DAYS_AHEAD)
events = recurring_ical_events.of(cal).between(start, end)

blocks = []
free_counted = 0
for ev in events:
    if ev.get('DTSTART') is None or ev.get('DTEND') is None:
        continue
    s, e = ev.get('DTSTART').dt, ev.get('DTEND').dt
    all_day = not isinstance(s, dt.datetime)
    if str(ev.get('STATUS', '')).upper() == 'CANCELLED':
        continue
    if str(ev.get('TRANSP', 'OPAQUE')) == 'TRANSPARENT':
        if all_day:
            continue
        free_counted += 1
    blocks.append((to_utc(s), to_utc(e)))

blocks.sort()
merged = []
for s, e in blocks:
    if merged and s <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], e))
    else:
        merged.append((s, e))

print(f'Check passed: {len(events)} events read, {len(merged)} busy blocks, {free_counted} timed events marked free were counted as busy.')

busy_json = json.dumps([[s.isoformat(), e.isoformat()] for s, e in merged])
data_range = json.dumps([start.isoformat(), end.isoformat()])
updated = now.isoformat()

PAGE = """<!doctype html>
<html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<title>Will Liao&rsquo;s Schedule</title>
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
 button:disabled{opacity:.35;cursor:default}
 button:disabled:hover{background:transparent}
 .nav button{border:1px solid rgba(120,130,170,.25);background:rgba(255,255,255,.6)}
 #label{font-size:18px;font-weight:600;margin-left:6px;letter-spacing:-.01em}
 .grow{flex:1}
 .legend{display:flex;gap:14px;font-size:13px;color:#4a5470;align-items:center;flex-wrap:wrap}
 .sw{display:inline-block;width:14px;height:14px;border-radius:4px;vertical-align:-2px;margin-right:6px}
 .sw.b{background:linear-gradient(180deg,#ff6b6b,#e03a52)}
 .sw.f{background:linear-gradient(180deg,#4cc77e,#2ea35f)}
 .sw.g{background:rgba(110,115,140,.4)}
 #view{padding:14px;overflow-x:auto}
 .week{display:grid;grid-template-columns:54px repeat(7,minmax(96px,1fr));min-width:760px}
 .week .hd{text-align:center;padding:8px 2px 12px;font-size:13px;color:#4a5470}
 .week .hd b{display:block;font-size:20px;color:#1c2333;font-weight:700;margin-top:2px}
 .week .hd.we{opacity:.5}
 .week .hd.today b{background:#2f5bea;color:#fff;border-radius:999px;width:34px;height:34px;line-height:34px;margin:2px auto 0}
 .tl{position:relative}
 .tl .t{height:48px;font-size:11px;color:#6b7596;text-align:right;padding-right:8px;transform:translateY(-7px)}
 .col{position:relative;border-left:1px solid rgba(120,130,170,.22)}
 .col .slot{height:48px;border-top:1px solid rgba(120,130,170,.18)}
 .wk{position:absolute;left:0;right:0;background:rgba(110,115,140,.30);pointer-events:none}
 .busy{position:absolute;left:4px;right:4px;border-radius:10px;padding:5px 8px;font-size:12px;font-weight:600;color:#fff;overflow:hidden;
  background:linear-gradient(180deg,rgba(255,107,107,.92),rgba(224,58,82,.92));box-shadow:0 4px 12px rgba(224,58,82,.3),inset 0 1px 0 rgba(255,255,255,.35);border:1px solid rgba(255,255,255,.4)}
 .busy small,.free-slot small{display:block;font-weight:500;opacity:.9}
 .free-slot{position:absolute;left:4px;right:4px;border-radius:10px;padding:5px 8px;font-size:12px;font-weight:600;color:#fff;overflow:hidden;
  background:linear-gradient(180deg,rgba(76,199,126,.95),rgba(46,163,95,.95));box-shadow:0 4px 12px rgba(46,163,95,.3),inset 0 1px 0 rgba(255,255,255,.35);border:1px solid rgba(255,255,255,.4)}
 .month{display:grid;grid-template-columns:repeat(7,minmax(90px,1fr));gap:6px;min-width:700px}
 .month .hd{text-align:center;font-size:12px;font-weight:600;color:#6b7596;padding:4px 0;text-transform:uppercase;letter-spacing:.06em}
 .cell{min-height:104px;border-radius:12px;padding:8px;background:rgba(255,255,255,.5);border:1px solid rgba(255,255,255,.7)}
 .cell.we{background:rgba(110,115,140,.28)}
 .cell.out{opacity:.45}
 .cell.today{outline:2px solid #2f5bea}
 .cell .n{font-weight:700;font-size:14px;margin-bottom:4px}
 .pill,.fpill{color:#fff;border-radius:7px;padding:2px 7px;margin-top:4px;font-size:11.5px;font-weight:600}
 .pill{background:linear-gradient(180deg,#ff6b6b,#e03a52)}
 .fpill{background:linear-gradient(180deg,#4cc77e,#2ea35f)}
 .hint{font-size:13px;color:#4a5470;margin:0 0 10px 4px}
 .cell[data-t]{cursor:pointer;transition:all .15s}
 .cell[data-t]:hover,.cell[data-t]:focus{background:rgba(255,255,255,.95);outline:2px solid #2f5bea}
 .cell.we[data-t]:hover,.cell.we[data-t]:focus{background:rgba(110,115,140,.4)}
 .cell.nodata{opacity:.35}
 .nd{font-size:11px;color:#6b7596}
 footer{text-align:center;font-size:12px;color:#6b7596;margin-top:14px}
</style></head><body><div class='wrap'>
<header class='glass'><h1>Will Liao&rsquo;s Schedule</h1>
<p class='sub'><b>Red</b> is busy and <b>green</b> is free. Free slots are offered Monday to Friday, 6 AM to 3 PM Pacific Time (<b id='win'></b> in your time zone), and weekends are greyed out. All times are shown in your local time zone: <b id='tz'></b>.</p></header>
<div class='bar glass'>
 <div class='seg'><button id='bw' class='on'>Weekly</button><button id='bm'>Monthly</button></div>
 <div class='nav seg'><button id='prev' aria-label='Previous'>&#8249;</button><button id='today'>Today</button><button id='next' aria-label='Next'>&#8250;</button></div>
 <span id='label'></span><span class='grow'></span>
 <div class='legend'><span><i class='sw b'></i>Busy</span><span><i class='sw f'></i>Free</span><span><i class='sw g'></i>Weekend</span></div>
</div>
<div id='view' class='glass'></div>
<footer>Last updated <span id='upd'></span></footer>
</div>
<script>
const HOUR=3600000, DAY=86400000, OPEN_H=6, CLOSE_H=15, MIN_FREE=900000, HR=48;
const PTF=new Intl.DateTimeFormat('en-US',{timeZone:'America/Los_Angeles',year:'numeric',month:'numeric',day:'numeric',hour:'numeric',minute:'numeric',second:'numeric',hourCycle:'h23'});
/* wall() gives Pacific wall-clock time as a UTC-style number; ptInstant() turns a Pacific date and hour back into a real moment. */
function wall(ms){var p={};PTF.formatToParts(new Date(ms)).forEach(function(x){p[x.type]=x.value;});return Date.UTC(+p.year,+p.month-1,+p.day,(+p.hour)%24,+p.minute,+p.second);}
function ptInstant(y,m,d,h){var t=Date.UTC(y,m,d,h,0,0),off=wall(t)-t,r=t-off;off=wall(r)-r;return t-off;}
const BUSY=__BUSY__.map(function(b){return [Date.parse(b[0]),Date.parse(b[1])];});
const RANGE=__RANGE__.map(function(x){return Date.parse(x);});
const UPDATED=new Date('__UPDATED__');
const WEEKEND=[], FREE=[];
(function(){
  var a=new Date(wall(RANGE[0])),b=new Date(wall(RANGE[1]));
  var d=Date.UTC(a.getUTCFullYear(),a.getUTCMonth(),a.getUTCDate()-1),last=Date.UTC(b.getUTCFullYear(),b.getUTCMonth(),b.getUTCDate()+1);
  var from=Math.ceil(Date.now()/MIN_FREE)*MIN_FREE;
  function add(s,e){s=Math.max(s,from);if(e-s>=MIN_FREE)FREE.push([s,e]);}
  for(;d<=last;d+=DAY){
    var x=new Date(d),y=x.getUTCFullYear(),m=x.getUTCMonth(),dy=x.getUTCDate(),w=x.getUTCDay();
    if(w===0||w===6){WEEKEND.push([ptInstant(y,m,dy,0),ptInstant(y,m,dy+1,0)]);continue;}
    var ws=ptInstant(y,m,dy,OPEN_H),we=ptInstant(y,m,dy,CLOSE_H),cur=ws;
    BUSY.forEach(function(r){if(r[1]<=cur||r[0]>=we)return;if(r[0]>cur)add(cur,r[0]);cur=Math.max(cur,r[1]);});
    if(cur<we)add(cur,we);
  }
})();
function ld(ms){var d=new Date(ms);return new Date(d.getFullYear(),d.getMonth(),d.getDate()).getTime();}
function ladd(ms,n){var d=new Date(ms);return new Date(d.getFullYear(),d.getMonth(),d.getDate()+n).getTime();}
function lweek(ms){var d=new Date(ms);return new Date(d.getFullYear(),d.getMonth(),d.getDate()-d.getDay()).getTime();}
function lmin(ms,day){if(ms>=ladd(day,1))return 1440;var d=new Date(ms);return d.getHours()*60+d.getMinutes();}
function fmt(ms){return new Date(ms).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'});}
function dl(ms,o){return new Date(ms).toLocaleDateString([],o);}
function mi(ms){var x=new Date(ms);return x.getFullYear()*12+x.getMonth();}
function clipTo(list,day){var b=ladd(day,1),out=[];list.forEach(function(r){var s=Math.max(r[0],day),e=Math.min(r[1],b);if(s<e)out.push([s,e]);});return out;}
function isWk(day){var t=0;clipTo(WEEKEND,day).forEach(function(r){t+=r[1]-r[0];});return t>=(ladd(day,1)-day)/2;}
let mode='week', anchor=ld(Date.now()), START_H=6, END_H=18;
function box(cls,r,day,name){
  var s=lmin(r[0],day),e=lmin(r[1],day),top=(s-START_H*60)*HR/60,ht=(e-s)*HR/60,t=fmt(r[0])+' - '+fmt(r[1]);
  return `<div class='${cls}' style='top:${top}px;height:${Math.max(ht,24)}px'>${ht<34?t:name+'<small>'+t+'</small>'}</div>`;
}
function drawWeek(){
  var ws=lweek(anchor),td=ld(Date.now());
  document.getElementById('label').textContent=dl(ws,{month:'short',day:'numeric'})+' to '+dl(ladd(ws,6),{month:'short',day:'numeric',year:'numeric'});
  START_H=6;END_H=18;
  for(var k=0;k<7;k++){var dk=ladd(ws,k);clipTo(BUSY,dk).concat(clipTo(FREE,dk)).forEach(function(r){START_H=Math.min(START_H,Math.floor(lmin(r[0],dk)/60));END_H=Math.max(END_H,Math.ceil(lmin(r[1],dk)/60));});}
  var h=`<div class='week'><div></div>`;
  for(var i=0;i<7;i++){var d=ladd(ws,i);
    h+=`<div class='hd${isWk(d)?' we':''}${d===td?' today':''}'>${dl(d,{weekday:'short'})}<b>${new Date(d).getDate()}</b></div>`;}
  h+=`<div class='tl'>`;
  for(var hr=START_H;hr<END_H;hr++){h+=`<div class='t'>${new Date(2000,0,1,hr).toLocaleTimeString([],{hour:'numeric'})}</div>`;}
  h+=`</div>`;
  for(var j=0;j<7;j++){
    var dd=ladd(ws,j),inner='';
    for(var q=START_H;q<END_H;q++)inner+=`<div class='slot'></div>`;
    clipTo(WEEKEND,dd).forEach(function(r){var s=Math.max(lmin(r[0],dd),START_H*60),e=Math.min(lmin(r[1],dd),END_H*60);if(e>s)inner+=`<div class='wk' style='top:${(s-START_H*60)*HR/60}px;height:${(e-s)*HR/60}px'></div>`;});
    clipTo(FREE,dd).forEach(function(r){inner+=box('free-slot',r,dd,'Free');});
    clipTo(BUSY,dd).forEach(function(r){inner+=box('busy',r,dd,'Busy');});
    h+=`<div class='col'>${inner}</div>`;
  }
  h+=`</div>`;
  document.getElementById('view').innerHTML=h;
}
function drawMonth(){
  var a=new Date(anchor),first=new Date(a.getFullYear(),a.getMonth(),1).getTime(),td=ld(Date.now());
  document.getElementById('label').textContent=dl(first,{month:'long',year:'numeric'});
  var h=`<div class='hint'>Click any day to open that week.</div><div class='month'>`;
  for(var n=0;n<7;n++){h+=`<div class='hd'>${dl(ladd(lweek(first),n),{weekday:'short'})}</div>`;}
  var d=lweek(first),fm=new Date(first).getMonth();
  for(var i=0;i<42;i++){
    var wk=isWk(d),out=new Date(d).getMonth()!==fm,nodata=(ladd(d,1)<=RANGE[0]||d>=RANGE[1]);
    h+=`<div class='cell${out?' out':''}${wk?' we':''}${nodata?' nodata':''}${d===td?' today':''}'${nodata?'':` data-t='${d}' tabindex='0' role='button'`}><div class='n'>${new Date(d).getDate()}</div>`;
    if(nodata){h+=`<div class='nd'>No data</div>`;}
    else{
      var items=clipTo(BUSY,d).map(function(r){return {s:r[0],e:r[1],c:'pill'};}).concat(clipTo(FREE,d).map(function(r){return {s:r[0],e:r[1],c:'fpill'};}));
      items.sort(function(x,y){return x.s-y.s;});
      items.forEach(function(x){h+=`<div class='${x.c}'>${fmt(x.s)} - ${fmt(x.e)}</div>`;});
    }
    h+=`</div>`;d=ladd(d,1);
  }
  h+=`</div>`;
  document.getElementById('view').innerHTML=h;
}
function draw(){
  document.getElementById('bw').className=mode==='week'?'on':'';
  document.getElementById('bm').className=mode==='month'?'on':'';
  if(mode==='week')drawWeek();else drawMonth();
  var minW=lweek(RANGE[0]+12*HOUR),maxD=RANGE[1]-12*HOUR;
  document.getElementById('prev').disabled=mode==='week'?lweek(anchor)<=minW:mi(anchor)<=mi(minW);
  document.getElementById('next').disabled=mode==='week'?lweek(anchor)>=lweek(maxD):mi(anchor)>=mi(maxD);
}
document.getElementById('bw').onclick=function(){mode='week';draw();};
document.getElementById('bm').onclick=function(){mode='month';draw();};
document.getElementById('today').onclick=function(){anchor=ld(Date.now());draw();};
document.getElementById('prev').onclick=function(){if(mode==='week')anchor=ladd(anchor,-7);else{var a=new Date(anchor);anchor=new Date(a.getFullYear(),a.getMonth()-1,1).getTime();}draw();};
document.getElementById('next').onclick=function(){if(mode==='week')anchor=ladd(anchor,7);else{var a=new Date(anchor);anchor=new Date(a.getFullYear(),a.getMonth()+1,1).getTime();}draw();};
document.getElementById('view').addEventListener('click',function(ev){var c=ev.target.closest('.cell[data-t]');if(c){anchor=parseInt(c.getAttribute('data-t'),10);mode='week';draw();}});
document.getElementById('view').addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){var c=ev.target.closest('.cell[data-t]');if(c){ev.preventDefault();c.click();}}});
(function(){
  var name='';
  try{name=new Intl.DateTimeFormat([],{timeZoneName:'long'}).formatToParts(new Date()).filter(function(p){return p.type==='timeZoneName';})[0].value;}catch(e){}
  document.getElementById('tz').textContent=name||Intl.DateTimeFormat().resolvedOptions().timeZone;
  var t=new Date(wall(Date.now()));
  var y=t.getUTCFullYear(),m=t.getUTCMonth(),dy=t.getUTCDate();
  document.getElementById('win').textContent=fmt(ptInstant(y,m,dy,OPEN_H))+' to '+fmt(ptInstant(y,m,dy,CLOSE_H));
  document.getElementById('upd').textContent=UPDATED.toLocaleString([],{dateStyle:'medium',timeStyle:'short'});
})();
draw();
</script></body></html>"""

html = PAGE.replace('__BUSY__', busy_json).replace('__RANGE__', data_range).replace('__UPDATED__', updated)
open('index.html', 'w', encoding='utf-8').write(html)
