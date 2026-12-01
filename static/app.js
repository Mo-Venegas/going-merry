
// ---- in-place updates: live panels refresh themselves; things you read or click wait for you ----
async function swap(name){try{const r=await fetch('/api/panel?name='+name);if(!r.ok)return;const h=await r.text();
 const el=document.querySelector('[data-panel="'+name+'"]');if(!el)return;const was=el.classList.contains('max');el.outerHTML=h;
 if(was){const n=document.querySelector('[data-panel="'+name+'"]');n.classList.add('max');n.querySelector('.xp').textContent='⤡'}}catch(e){}}
async function live(){for(const n of ['today','wx','ship','stat'])await swap(n);applyLayout();tick();
 try{const links=await (await fetch('/api/feedlinks')).json();const have=new Set([...document.querySelectorAll('.fc[href]')].map(a=>a.getAttribute('href')));
  const fresh=links.filter(l=>!have.has(l)).length;const b=document.getElementById('fnew');
  if(b){b.hidden=fresh<1;b.textContent=fresh+' new stor'+(fresh==1?'y':'ies')}}catch(e){}}
setInterval(live,300000);
async function refeed(){await swap('feed');fapply()}
function copyText(t){if(window.isSecureContext&&navigator.clipboard)return navigator.clipboard.writeText(t);return new Promise((ok,no)=>{const a=document.createElement('textarea');a.value=t;a.setAttribute('readonly','');a.style.cssText='position:fixed;top:-1000px;opacity:0';document.body.append(a);a.select();const r=document.execCommand('copy');a.remove();r?ok():no()})}
function toast(m){let t=document.getElementById('toast');if(!t){t=document.createElement('div');t.id='toast';t.setAttribute('role','status');document.body.append(t)}t.textContent=m;t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),2200)}
function copyNeeds(b,q){fetch('/needs.txt?'+q).then(r=>r.text()).then(t=>copyText(t).then(()=>toast('Copied '+(t.match(/^- /gm)||[]).length+' items as text'),()=>{window.open('/needs.txt?'+q,'_blank');toast('Opened as text: copy from there')}))}
function tg(id){fetch('/api/toggle?id='+encodeURIComponent(id),{method:'POST'}).then(async r=>{if(r.ok){await swap('needs');applyLayout();swap('stat');swap('today')}})}
function tm(e){e.stopPropagation();document.getElementById('launch').classList.toggle('open')}
document.addEventListener('click',()=>document.getElementById('launch').classList.remove('open'));
function brief(b){b.disabled=true;b.textContent='Writing…';fetch('/api/brief',{method:'POST'}).then(r=>{if(r.status==429){b.textContent='Rewritten recently';return}
 const iv=setInterval(()=>fetch('/api/brief').then(r=>r.json()).then(s=>{if(!s.running){clearInterval(iv);swap('brief')}}),5000)})}
function tick(){const n=new Date(),m=n.getHours()*60+n.getMinutes();const el=document.getElementById('now');if(el)el.style.left=(m/14.4)+'%';
 const t=n.toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}).replace(/\s?[AP]M/,'');['clock','popclock'].forEach(i=>{const c=document.getElementById(i);if(c)c.textContent=t})}
setInterval(tick,30000);
function store(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
function load(k){try{return JSON.parse(localStorage.getItem(k)||'null')}catch(e){return null}}
// ---- full views: each section opens its own pop-up, sized for what it holds ----
async function openX(name){hidePop();try{const r=await fetch('/api/expand?name='+name);if(!r.ok)return;
 const box=document.getElementById('xbox');box.innerHTML=await r.text();box.hidden=false;document.getElementById('scrim').hidden=false;box._name=name}catch(e){}}
function closeX(){const box=document.getElementById('xbox');box.hidden=true;box.innerHTML='';document.getElementById('scrim').hidden=true}
function closeMax(){closeX()}
function addForm(f){const q=new URLSearchParams({group:f.group.value,title:f.title.value,source:'Merry'});
 fetch('/api/add?'+q,{method:'POST'}).then(r=>{if(r.ok){swap('needs');swap('stat');openX('needs')}else f.title.value=r.status==403?'Only from home/Tailscale':'Failed'});return false}
// ---- edit mode: ⇄ on one section, then on another, and they trade places (sizes stay put) ----
const SLOTS={brief:'a',needs:'b',wx:'c',ship:'d'};
let LAYOUT=Object.assign({},SLOTS,load('merryLayout')||{});let PICK=null;window.roomSlots=()=>LAYOUT;
if(!load('merryLayout')&&load('merryBN')){LAYOUT.brief='b';LAYOUT.needs='a'}  // carry over the old ⇅ choice
// Named slots only exist in the desktop grid; on a phone, setting them makes the browser invent columns and
// stack sections on top of each other (seen 2026-11-08). So phones get the order only.
const DESK=matchMedia('(min-width:1100px) and (min-height:600px)');
function applyLayout(){for(const [n,slot] of Object.entries(LAYOUT)){const el=document.querySelector('[data-panel="'+n+'"]');if(el){el.style.gridArea=DESK.matches?slot:'';el.style.order='abcd'.indexOf(slot)+1}}}
DESK.addEventListener('change',applyLayout);
function editToggle(force){const on=force===undefined?!document.body.classList.contains('editing'):force;document.body.classList.toggle('editing',on);
 const b=document.getElementById('editbtn');b.classList.toggle('on',on);b.textContent=on?'Done':'Edit';
 if(PICK){PICK.classList.remove('picked');PICK=null}let bar=document.getElementById('editbar');
 if(on&&!bar){bar=document.createElement('div');bar.id='editbar';
  // labels, not sentences: the explanation shows when you hover a label (the owner, 2026-11-29). Swaps and Resizing each get their own buttons.
  bar.innerHTML='<div class=eb-sec><span class=eb-lab tabindex=0 title="Press ⇄ Swap on one section, then on another, to trade their places.">Swaps</span>'
   +'<button class="btn sm" data-room=save data-kind=swap aria-expanded=false>Save</button><button class="btn sm" data-room=saved data-kind=swap aria-expanded=false>Saved</button>'
   +'<button class="btn sm" data-room=reset data-kind=swap title="Put every section back in its own place">Reset</button></div>'
   +'<div class=eb-sec><span class=eb-lab tabindex=0 title="Drag the small handles between sections to resize them; – on a section shows just its header. Save keeps the current sizes under a name; Saved brings one back.">Resizing</span>'
   +'<button class="btn sm" data-room=save aria-expanded=false>Save</button><button class="btn sm" data-room=saved aria-expanded=false>Saved</button>'
   +'<button class="btn sm" data-room=reset title="Back to the starting sizes, nothing minimized">Reset</button></div>'
   +'<button class="btn sm gold" onclick="editToggle(false)">Done</button>';
  document.body.appendChild(bar)}
 if(!on&&bar)bar.remove()}
function mv(b){const p=b.closest('.panel');if(!PICK){PICK=p;p.classList.add('picked');return}
 if(PICK===p){p.classList.remove('picked');PICK=null;return}
 const a=PICK.dataset.panel,c=p.dataset.panel;[LAYOUT[a],LAYOUT[c]]=[LAYOUT[c],LAYOUT[a]];PICK.classList.remove('picked');PICK=null;store('merryLayout',LAYOUT);applyLayout()}
window.setSlots=o=>{if(!o)return;LAYOUT=Object.assign({},SLOTS,o);store('merryLayout',LAYOUT);applyLayout()};
function resetLayout(){LAYOUT=Object.assign({},SLOTS);store('merryLayout',LAYOUT);applyLayout()}
applyLayout();
// ---- feed: News / Both / Fun, a category per side, swap sides ----
let FS={mode:innerWidth>=1100?'both':((new Date().getHours()>=5&&new Date().getHours()<17)?'news':'fun'),sub:{news:'*',fun:'*'},swap:false};
const saved=load('merryFeed2');if(saved&&saved.mode)FS=Object.assign(FS,saved);
function fapply(){const p=document.querySelector('.p-feed');if(!p)return;const sp=p.querySelector('.fsplit');const both=FS.mode=='both';
 p.classList.toggle('both',both);sp.classList.toggle('both',both);sp.classList.toggle('swap',both&&FS.swap);
 p.querySelectorAll('.seg button').forEach(b=>b.setAttribute('aria-selected',b.dataset.mode==FS.mode));
 p.querySelectorAll('.fcol').forEach(col=>{const m=col.dataset.m;col.hidden=!(both||FS.mode==m);const g=FS.sub[m]||'*';
  col.querySelectorAll('.chip').forEach(c=>{c.classList.add('show');c.classList.toggle('on',c.dataset.g==g)});
  let lead=false;col.querySelectorAll('.fc').forEach(c=>{const on=g=='*'||c.dataset.g==g||c.classList.contains('fempty');c.classList.toggle('show',on);c.classList.remove('lead');
   if(on&&!lead&&!c.classList.contains('spoil')&&c.querySelector('.ph > img[alt=""]')){c.classList.add('lead');lead=true}})});
 store('merryFeed2',FS)}
function fmode(m){FS.mode=m;fapply()}
function fsub(b){FS.sub[b.dataset.m]=b.dataset.g;fapply()}
function fswap(){FS.swap=!FS.swap;fapply()}
function frestore(){fapply()}
fapply();
// ---- details on demand: click (or Enter on) anything marked data-info ----
const pop=document.getElementById('pop');
function hidePop(){pop.hidden=true;pop._t=null}
function showPop(t){pop.innerHTML='<button class="ib x" aria-label="Close" onclick="hidePop()">×</button>'+t.dataset.info;pop.hidden=false;
 const r=t.getBoundingClientRect(),w=pop.offsetWidth,h=pop.offsetHeight;let x=Math.min(Math.max(12,r.left),innerWidth-w-12),y=r.bottom+8;
 if(y+h>innerHeight-12)y=Math.max(12,r.top-h-8);pop.style.left=x+'px';pop.style.top=y+'px';pop._t=t}
document.addEventListener('click',e=>{
 const add=e.target.closest('[data-add-title]');if(add){e.preventDefault();addNeed(add);return}
 const act=e.target.closest('[data-act=recheck]');if(act){recheck(act);return}
 const t=e.target.closest('[data-info]');
 if(t&&(t.id==='clockbtn'||!e.target.closest('a,button,#pop'))){if(pop._t===t)hidePop();else showPop(t);return}
 if(!e.target.closest('#pop'))hidePop()});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){if(!pop.hidden)hidePop();else if(!document.getElementById('xbox').hidden)closeX();else if(document.body.classList.contains('editing'))editToggle(false);document.getElementById('launch').classList.remove('open');return}
 if(e.key==='Enter'&&e.target.matches&&e.target.matches('[data-info]')){showPop(e.target);return}
 if(e.target.closest&&e.target.closest('input,select,textarea')||e.ctrlKey||e.metaKey||e.altKey)return;
 const k=e.key.toLowerCase();
 if(k==='e')editToggle();else if(k==='l')location.href='/links';else if(k==='p'){const a=document.getElementById('plannerbtn');if(a)window.open(a.href,'_blank','noopener')}else if(k==='1')fmode('news');else if(k==='2')fmode('both');else if(k==='3')fmode('fun');
 else if(k==='b')openX('brief');else if(k==='n')openX('needs');else if(k==='f')openX('feed');else if(k==='w')openX('wx');else if(k==='s')openX('ship');else if(k==='g')openX('today');
 else if(k==='?'){const h=document.createElement('div');h.dataset.info='<h5>Keyboard</h5><dl><dt><span class=kbd>G</span></dt><dd>At a Glance, in full</dd><dt><span class=kbd>B</span> <span class=kbd>N</span></dt><dd>Briefing · Needs You</dd><dt><span class=kbd>F</span></dt><dd>Feed, the full edition</dd><dt><span class=kbd>W</span> <span class=kbd>S</span></dt><dd>Weather · Server</dd><dt><span class=kbd>1</span> <span class=kbd>2</span> <span class=kbd>3</span></dt><dd>Feed: News · Both · Fun</dd><dt><span class=kbd>E</span></dt><dd>Edit layout</dd><dt><span class=kbd>P</span></dt><dd>Planner (Project Map, new tab)</dd><dt><span class=kbd>L</span></dt><dd>Links, all your apps</dd><dt><span class=kbd>Esc</span></dt><dd>Close whatever is open</dd></dl>';
  h.getBoundingClientRect=()=>({left:innerWidth-380,bottom:60,top:60});showPop(h)}});
function addNeed(b){const q=new URLSearchParams({group:b.dataset.addGroup,title:b.dataset.addTitle,detail:b.dataset.addDetail||'',source:'Briefing'});
 fetch('/api/add?'+q,{method:'POST'}).then(r=>{b.disabled=true;b.textContent=r.ok?'Added ✓':(r.status==403?'Only from home/Tailscale':'Failed');if(r.ok){swap('needs').then(applyLayout);swap('stat')}})}
function recheck(b){fetch('/api/recheck',{method:'POST'}).then(r=>{b.disabled=true;b.textContent=r.ok?'Rechecking… (a few minutes)':(r.status==403?'Only from home/Tailscale':'Failed')})}

// ---- header search (the owner, 2026-11-20): the same box as /links, in the same place. Type to find an app (a dropdown of
// matches), Enter opens the top one, ? or Shift+Enter searches the web, Esc clears. Links come from #tqdata.
(function(){
 const q=document.getElementById('tq'),src=document.getElementById('tqdata');if(!q||!src)return;
 let D;try{D=JSON.parse(src.textContent)}catch(e){return}
 const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const drop=document.createElement('div');drop.className='lk-drop';drop.id='tqdrop';drop.hidden=true;document.body.append(drop);
 const tgt=D.tab?' target=_blank rel=noopener':'';let sel=-1,rows=[];
 const score=(l,s)=>{const n=l.n.toLowerCase();if(n.startsWith(s))return 4;if(n.split(/[\s.-]+/).some(w=>w.startsWith(s)))return 3;if(n.includes(s))return 2;return (l.t+' '+l.h).toLowerCase().includes(s)?1:0};
 const icon=l=>l.i?`<span class=lk-ic style="--c:${esc(l.c)}${l.s?';--is:'+l.s:''}"><img src="/icons/${esc(l.i)}" alt=""></span>`:`<span class="lk-ic letter" style="--c:${esc(l.c)}">${esc(l.n[0].toUpperCase())}</span>`;
 function place(){const r=q.closest('label').getBoundingClientRect(),w=Math.min(Math.max(r.width,360),innerWidth-16);
  drop.style.top=Math.round(r.bottom+6)+'px';drop.style.left=Math.round(Math.max(8,Math.min(r.left,innerWidth-8-w)))+'px';drop.style.width=Math.round(w)+'px'}
 function mark(i){rows=[...drop.querySelectorAll('.lk-hit,.lk-web')];sel=Math.max(-1,Math.min(i,rows.length-1));rows.forEach((r,j)=>r.classList.toggle('sel',j===sel));if(rows[sel])rows[sel].scrollIntoView({block:'nearest'})}
 function upd(){const raw=q.value.trim(),force=raw.startsWith('?'),term=force?raw.slice(1).trim():raw,s=term.toLowerCase();
  if(!raw||document.activeElement!==q){drop.hidden=true;return}
  const hits=s&&!force?D.links.map(l=>[score(l,s),l]).filter(h=>h[0]).sort((a,b)=>b[0]-a[0]||a[1].n.localeCompare(b[1].n)):[];
  drop.innerHTML=(hits.length?'<div class=lk-drop-list>'+hits.map(([,l])=>`<a class=lk-hit href="${esc(l.u)}"${tgt}>${icon(l)}<span class=lk-hit-tx><b>${esc(l.n)}</b><small>${esc(l.h)}</small></span></a>`).join('')+'</div>':'')
   +(s&&!hits.length&&!force?'<p class=lk-none>No app matches. Enter searches the web.</p>':'')
   +(s?`<a class=lk-web href="${esc(D.search+encodeURIComponent(term))}"${tgt}>Search ${esc(D.name)} for “<b>${esc(term)}</b>”<span class=kbd>Shift ↵</span></a>`:'');
  drop.hidden=!drop.innerHTML;if(!drop.hidden){place();mark(0)}}
 const go=a=>{if(!a)return;a.click();setTimeout(()=>{q.value='';upd()},0)};
 if(matchMedia('(max-width:720px)').matches)q.placeholder='Find an app, or ? to search '+D.name;q.addEventListener('input',upd);q.addEventListener('focus',upd);q.addEventListener('blur',()=>setTimeout(()=>{drop.hidden=true},150));
 drop.addEventListener('mousedown',e=>e.preventDefault());drop.addEventListener('click',e=>{if(e.target.closest('a'))setTimeout(()=>{q.value='';upd()},0)});
 addEventListener('resize',()=>{if(!drop.hidden)place()});
 q.addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!drop.hidden)mark(sel+(e.key==='ArrowDown'?1:-1))}
  else if(e.key==='Enter'){e.preventDefault();if(drop.hidden)return;go(e.shiftKey?drop.querySelector('.lk-web'):rows[sel]||drop.querySelector('.lk-web'))}
  else if(e.key==='Escape'){e.stopPropagation();if(q.value){q.value='';upd()}else q.blur()}});
})();

// ---- Needs You: expand an item in place (the ▸ button or its title); which ones are open survives live updates and reloads
(function(){
 const K='merryNeedsOpen';let open;try{open=new Set(JSON.parse(sessionStorage.getItem(K)||'[]'))}catch(e){open=new Set()}
 const save=()=>{try{sessionStorage.setItem(K,JSON.stringify([...open]))}catch(e){}};
 const set=(it,on)=>{it.classList.toggle('open',on);const b=it.querySelector('.nexp');if(b){b.setAttribute('aria-expanded',on);const l=on?'Show less':'Show more';b.title=l;b.setAttribute('aria-label',l)}};
 const apply=()=>document.querySelectorAll('.p-needs .item[data-id], #xbox .item[data-id]').forEach(it=>set(it,open.has(it.dataset.id)));
 document.addEventListener('click',e=>{const t=e.target.closest('[data-nx]');if(!t)return;const it=t.closest('.item[data-id]');if(!it)return;
  const on=!it.classList.contains('open');set(it,on);on?open.add(it.dataset.id):open.delete(it.dataset.id);save()});
 apply();new MutationObserver(apply).observe(document.querySelector('.grid')||document.body,{childList:true});const xb=document.getElementById('xbox');if(xb)new MutationObserver(apply).observe(xb,{childList:true});
})();
