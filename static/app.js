const $ = id => document.getElementById(id);
let me, trains, selectedDay, timer;
const stations = ['Patna', 'New Delhi', 'Kolkata'];
const datePlus = n => new Date(Date.parse(me.today) + n * 86400000).toISOString().slice(0,10);
const pretty = d => new Date(d+'T00:00').toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'});
function message(s) {
  if ($('modal').open) { $('issue').textContent=s; return; }
  $('toast').textContent=s;
  $('toast').hidden=false;
  clearTimeout(timer);
  timer=setTimeout(()=>$('toast').hidden=true,4000);
}
window.addEventListener('unhandledrejection', e=>message(e.reason.message));
async function api(path, method='GET', body={}) {
  const options = method==='GET' ? {} : {method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  const res=await fetch('/api/'+path,options);
  const result=await res.json().catch(()=>null);
  if (!res.ok) throw Error(result?.error || (res.status===401?'Please sign in again':'Request failed. Try again.'));
  return result;
}
function modal(html) {
  $('content').innerHTML=html;
  $('issue').textContent='';
  $('modal').showModal();
}
$('close').onclick=()=>$('modal').close();
function account() {
  $('account').textContent=me.username ? me.username+' · Sign out' : 'Sign in';
  $('adminTab').hidden=!me.admin;
}
function auth(next, register=false) {
  if ($('sandbox') || document.querySelector('script[src="pages.js"]')) {
    modal(`<h2>Choose a demo profile</h2><p>Try the one-seat Moonlight Mail with two travellers. Sign out to switch profiles. Operator shows booking totals.</p>
      <form id="profiles">${['Asha','Ravi','Neha','Operator'].map((name,i)=>`<button type="button" class="primary" data-user="${i+1}">${name}</button>`).join('')}</form>`);
    $('profiles').onclick=async e=>{
      if(!e.target.dataset.user)return;
      me=await api('auth/profile','POST',{user:e.target.dataset.user});
      account();
      $('modal').close();
      await next();
    };
    return;
  }
  modal(`<h2>${register?'Create demo account':'Sign in'}</h2>
    <p>Use a fictional username and a unique demo password. Demo data may reset.</p>
    <form id="credentials"><label>Username<input required name="username" pattern="[a-zA-Z0-9_]{3,24}" autocomplete="username"></label>
    <label>Password<input required type="password" name="password" minlength="8" maxlength="100" placeholder="At least 8 characters" autocomplete="${register?'new':'current'}-password"></label>
    <button class="primary">${register?'Create account':'Sign in'}</button>
    <button type="button" id="toggle">${register?'Already registered? Sign in':'Create demo account'}</button></form>`);
  $('toggle').onclick=()=>auth(next,!register);
  $('credentials').onsubmit=async e=>{
    e.preventDefault();
    me=await api('auth/'+(register?'register':'login'),'POST',Object.fromEntries(new FormData(e.target)));
    account();
    $('modal').close();
    await next();
  };
}
$('account').onclick=async ()=>{
  if (!me.username) return auth(search);
  me=await api('auth/logout','POST');
  $('tickets').replaceChildren();
  $('stats').replaceChildren();
  account();
  await search();
};
function show(tab) {
  for(const id of ['trips','admin','search']){
    $(id).hidden=id!==tab;
    $(id+'Tab').classList.toggle('active',id===tab);
  }
}
function timing(t) {
  const [h,m]=t.departure.split(':').map(Number);
  const end=h*60+m+t.duration;
  const arrival=new Date(end*60000).toISOString().slice(11,16);
  return `<div class="time"><div><b>${t.departure}</b><em>${t.origin}</em></div>
  <div class="line">${Math.floor(t.duration/60)}h ${t.duration%60}m</div>
  <div><b>${arrival}</b>${end>=1440?'<sup> +1</sup>':''}<em>${t.destination}</em></div></div>`;
}
function render() {
  const key=$('sort').value;
  trains.sort((a,b)=>key==='departure'?a.departure.localeCompare(b.departure):a[key]-b[key]);
  $('results').innerHTML=trains.map((t,i)=>`<article>
   <div><em>#${t.id}</em><h3>${t.name}</h3></div>${timing(t)}
   <div class="price">₹${t.fare}<span class="${t.available?'good':'wait'}">${t.available?t.available+' available':'Waiting · '+t.waiting}</span></div>
   <button class="primary" data-index="${i}">${t.available?'Book seat':'Join queue'}</button></article>`).join('') || '<p>No more departures today. Try tomorrow.</p>';
}
$('results').onclick=e=>{
  const t=trains[e.target.dataset.index];
  if(t) confirmBooking(t,selectedDay);
};
function confirmBooking(t,d){
  if(!me.username) return auth(()=>confirmBooking(t,d),true);
  modal(`<h2>${t.name}</h2><p>${t.origin} → ${t.destination}<br>${pretty(d)} · ${t.departure} IST</p>
    <p>1 traveller · ₹${t.fare} simulated fare</p><p>Seats are assigned at confirmation. If full, you'll join the waitlist.</p>
    <button class="primary" id="confirm">Confirm reservation</button>`);
  $('confirm').onclick=async e=>{
    e.target.disabled=true;
    try{
      const ticket=await api('tickets','POST',{train:t.id,day:d});
      $('modal').close();
      await trips();
      message(ticket.status+' · PNR '+ticket.pnr);
    } finally {e.target.disabled=false;}
  };
}
async function search(){
  const origin=$('origin').value,destination=$('destination').value,day=$('day').value;
  if(origin===destination) return message('Choose two different stations');
  show('search');
  const rows=await api('trains?'+new URLSearchParams({origin,destination,day}));
  selectedDay=day;
  trains=rows.filter(t=>day!==me.today||t.departure>me.current);
  $('heading').textContent=trains.length+' trains · '+pretty(day);
  render();
}
async function trips(pnr=''){
  if(!me.username) return auth(()=>trips());
  const rows=pnr?[await api('tickets/'+pnr)]:await api('tickets');
  show('trips');
  $('tickets').innerHTML=rows.map(t=>`<article><div><em>PNR ${t.pnr}</em><h3>${t.name}</h3>${pretty(t.day)}</div>
    ${timing(t)}<div>₹${t.fare}<span class="${t.seat?'good':'wait'}">${t.status} ${t.seat?'· Seat '+t.seat:t.position?'#'+t.position:''}</span></div>
    ${t.status!=='Cancelled'?`<button data-pnr="${t.pnr}">Cancel trip</button>`:''}</article>`).join('')||'<p>No bookings yet. Find a train to reserve a seat.</p>';
}
$('tickets').onclick=e=>{
  const pnr=e.target.dataset.pnr;
  if(!pnr)return;
  modal(`<h2>Cancel this trip?</h2><p>PNR ${pnr} will be cancelled. This cannot be undone.</p><button class="primary" id="cancel">Yes, cancel trip</button>`);
  $('cancel').onclick=async ()=>{
    await api('tickets/'+pnr,'DELETE');
    $('modal').close();
    await trips();
  };
};
$('adminTab').onclick=async ()=>{
  const rows=await api('admin');
  show('admin');
  $('stats').innerHTML='<table><tr><th>Date</th><th>Train</th><th>Booked</th><th>Waiting</th><th>Cancelled</th><th>Value (₹)</th></tr>'+
    rows.map(t=>`<tr><td>${t.day}</td><td>${t.train}</td><td>${t.booked}</td><td>${t.waiting}</td><td>${t.cancelled}</td><td>${t.value}</td></tr>`).join('')+'</table>';
};
$('sort').onchange=render;
$('searchTab').onclick=search;
$('tripsTab').onclick=$('reset').onclick=()=>{$('lookup').reset();return trips();};
$('lookup').onsubmit=e=>{e.preventDefault();trips(e.target.elements[0].value);};
$('query').onsubmit=e=>{e.preventDefault();search();};
$('swap').onclick=()=>{[$('origin').value,$('destination').value]=[$('destination').value,$('origin').value];search();};
async function start(){
  me=await api('me');
  account();
  for(const id of ['origin','destination']) stations.forEach(s=>$(id).add(new Option(s,s)));
  $('destination').selectedIndex=1;
  $('day').min=me.today;
  $('day').max=datePlus(60);
  $('day').value=datePlus(1);
  await search();
}
start();
