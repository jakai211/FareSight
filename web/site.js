const $ = selector => document.querySelector(selector)
const main=$('main'), modal=$('dialog'), aside=$('aside')
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const cash=n=>Number(n).toLocaleString(navigator.language||'en-US',{style:'currency',currency:'USD',maximumFractionDigits:2})
const date=s=>esc(s?.slice(0,16).replace('T',' '))+' UTC'
const paths={
  sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
  moon:'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
  arrow:'M4 12h16m-7-7 7 7-7 7',up:'M12 20V4M5 11l7-7 7 7',
  heart:'M12 21 3 12C-2 4 8 1 12 7c4-6 14-3 9 5Z',
  user:'M20 21a8 7 0 0 0-16 0M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  chat:'M20 15a9 9 0 1 0-15 2l-2 5 6-2q7 2 11-5ZM8 10h8m-8 4h4',
  sparkle:'M10 3Q10 13 1 13q9 0 9 10 0-10 9-10-9 0-9-10ZM19 1v7m-3.5-3.5h7',
  clip:'M20 11 11 20A6 6 0 0 1 3 12L13 2a4 4 0 0 1 6 6L9 18a2 2 0 0 1-3-3l9-9',
  close:'M6 6l12 12M6 18 18 6', expand:'M4 10V4h6m4 16h6v-6M4 4l6 6m4 4 6 6',
  phone:'M5 3h4l1 5-2 2q2 4 6 6l2-2 5 1v4q0 4-7 1Q4 15 3 6q0-3 2-3Z',
  menu:'M3 6h18M3 12h18M3 18h18', minus:'M5 12h14'
}
const icon=k=>`<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`
const btn=(label,act='close',cls='',value='')=>`<button type="button" class="${cls}" data-act="${act}" data-value="${esc(value)}">${label}</button>`
const sym=(name,action,label)=>btn(icon(name)+`<span class="sr">${label}</span>`,action,'round')
const field=(k,label,type='text',v='',req=false)=>`<label>${label}<input name="${k}" type="${type}" ${type==='number'?'min="0" step="0.01"':''} value="${esc(v)}" ${req?'required':''}></label>`
const area=(k,label,v='',req=false)=>`<label class="wide">${label}<textarea name="${k}" ${req?'required':''}>${esc(v)}</textarea></label>`
const select=(k,label,opts,v)=>`<label>${label}<select name="${k}">${opts.map(o=>`<option ${o===v?'selected':''}>${esc(o)}</option>`).join('')}</select></label>`
const tick=(k,label,v=false)=>`<label class="check"><input type="checkbox" name="${k}" ${v?'checked':''}>${label}</label>`
const form=(op,html,submit)=>`<form data-op="${op}" class="fields">${html}<button class="primary wide">${submit}</button></form>`
const panel=(title,body)=>`<section class="panel"><h2>${title}</h2>${body}</section>`
const empty=t=>`<p class="muted">${t}</p>`
const styles=['Flexible','Resort','Cruise','Hotel','Adventure']
const photo=s=>`<div class="photo p${Math.max(0,['hotel','cruise','resort','adventure'].indexOf(s.toLowerCase()))}"></div>`
const source=s=>/^https:\/\//i.test(s)?`<a target="_blank" rel="noopener noreferrer" href="${esc(s)}">Source ↗</a>`:esc(s)
let minimized=false
let state, openChat=false, page='', active='', timer
let draft=JSON.parse(sessionStorage.getItem('draft')||'{"brief":{},"history":[],"choices":[]}')
let ref=new URLSearchParams(location.search).get('ref')||''
const save=()=>sessionStorage.setItem('draft',JSON.stringify(draft))
const trip=()=>state.trips.find(t=>t.id===active)
function notify(msg){
  $('#toast').textContent=msg
  clearTimeout(timer)
  timer=setTimeout(()=>$('#toast').textContent='',4200)
}
async function api(path,data){
  const file=data instanceof FormData
  const r=await fetch('/api/'+path,data?{method:'POST',headers:{'X-FareSight':'1',...(!file&&{'Content-Type':'application/json'})},body:file?data:JSON.stringify(data)}:{})
  if(r.status===429&&path==='ask'){
    cooldown=Date.now()+1000*(Number(r.headers.get('Retry-After'))||60)
    showCooldown()
    return {fields:{},reply:'I’ve kept your changes. You can use the form while chat pauses.'}
  }
  if(!r.ok)throw Error((await r.json().catch(()=>({}))).detail||(r.status===429?'Too many requests. Try again in a minute.':'Request failed. Please retry.'))
  return r.json()
}
async function change(op,data={}){
  state=await api('do',{...data,id:active,op})
}
function dialog(title,html){
  modal.innerHTML=`<div class="row"><h2 id="dialogTitle">${title}</h2>${sym('close','close','Close')}</div>${html}`
  if(!modal.open)modal.showModal()
}
const nav=(p,label)=>btn(label,'go',p===page?'selected':'',p)
function header(){
  const links=btn('Discover','jump','','discover')+nav('plan','Plan a trip')+nav('trips','My trips')+btn('How it works','jump','','advice')
  const account=btn(icon('user')+(state.email?(state.agent?'Advisor':'Account'):'Sign in'),'account','primary account')
  $('header').innerHTML=`<div class="wrap row">${btn('<img src="/icon.svg" alt="">'+esc(state.settings.brand),'go','logo','home')}<nav>${links}</nav><div class="tools">${sym(document.body.classList.contains('dark')?'sun':'moon','theme','Switch theme')}${account}${sym('menu','menu','Menu')}</div></div>`
}
function account(){
  dialog(state.email?'Your account':'Welcome to '+esc(state.settings.brand),
    (state.demo?'<p>Practice session. Use fictional information only. Switch roles to test both sides of a quote.</p>'+btn('Open traveler demo','login','primary','client')+btn('Open advisor demo','login','soft','agent'):
    state.email?esc(state.email):'<p>Sign in to save favorites, view proposals and message your advisor.</p><a class="primary" href="/api/google">Continue with Google</a>'+btn('Email sign-in','emailLogin','soft'))+
    (state.push?btn('Enable notifications','enablePush','soft')+btn('Disable notifications','disablePush','soft'):'')+
    (state.canConnect?btn(state.ai?'Manage AI':'Connect AI','connectAI','soft'):'')+
    (state.preview?btn('Reset demo','wipe','soft'):'')+
    (state.email?btn('My trips','go','soft','trips')+btn('Sign out','login','soft','logout'):''))
}
const ideas=[
 ['Island escapes','hotel','Plan a trip to Greece for two'],
 ['Cruise getaways','cruise','I want a Bahamas cruise for four'],
 ['Family resorts','resort','Find a resort in the Bahamas for a family of four'],
 ['Mountain retreats','adventure','Plan an adventure in Switzerland for two']]
function composer(home=false){
  return `<form class="composer" data-op="ask">
    <textarea aria-label="Tell us about your trip" rows="${home?2:1}" name="text" maxlength="2000" required placeholder="${home?'A week in the Bahamas with my family of four…':'Ask about your trip…'}"></textarea>
    <div class="row"><div class="tools">${state.settings.uploads?sym('clip','attach','Attach a file'):''}<small>${esc(draft.filename||'')}</small></div><button aria-label="Send" class="send">${home?'Start planning '+icon('arrow'):icon('up')}</button></div></form>`
}

const getSetting=(k,fallback)=>state.settings[k]||fallback
let slide=0
const places=[
 ['Bahamas','Sandbars & turquoise water','Resort','Winter','b0'],
 ['Greece','Sunset by the Aegean','Hotel','Summer','p0'],
 ['Jamaica','Waterfalls & slow mornings','Resort','Spring','b1'],
 ['Switzerland','Lakeside trails in the Alps','Adventure','Fall','p3'],
 ['Mexico','A quiet stretch of coast','Resort','Winter','b2'],
 ['Bahamas','Island hopping by sea','Cruise','Summer','p1']]
const propertyPics=['The Cove at Atlantis','The Royal at Atlantis','Grand Hyatt Baha Mar','The Ocean Club, A Four Seasons Resort','New York Hilton Midtown','Palmer House, a Hilton Hotel','Parc 55 San Francisco','Hilton Paris Opera','Hilton San Diego Bayfront','Disney’s Pop Century Resort','Caribe Hilton','Hilton Hawaiian Village']
const credits='<a href="/credits.html" target="_blank" rel="noopener">Photo credits ↗</a>'
function photoLabel(title){
 const i=propertyPics.indexOf(title)
 return i<0?(Object.hasOwn(galleryMap,title)?'Property photo':'Travel inspiration'):i===10?'Historical photo':i===2?'Baha Mar complex':'Property photo'
}
function cardReason(o,b){
 const wanted=/water ?park|slides|lazy river/i.test(b.preferences)||b.priority==='Water park'
 const tags=o.tags||[]
 const context=wanted?(tags.includes('waterpark')||/\bwater ?park\b/i.test(o.notes||'')&&tags.includes('water')?'Water park':tags.includes('water')?'Water activities · park unconfirmed':'Water park unconfirmed'):
   b.purpose==='Romance'&&tags.includes('romance')?'Couples’ pick':
   b.purpose==='Family'&&tags.includes('family')?'Family pick':o.why
 return [context,b.preferInclusive?(tags.includes('inclusive')?'All-inclusive':'Meal plan unconfirmed'):'',o.notes?.split(/(?<=[.!?])\s/)[0]].filter(Boolean).join(' · ')
}
// Airport timestamps are already local. Keep them in the supplier's time zone.
function travelDay(iso,year=true){
 const match=/^(\d{4})-(\d{2})-(\d{2})$/.exec(iso)
 const month=match&&'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[+match[2]-1]
 return month?month+' '+Number(match[3])+(year?', '+match[1]:''):iso
}
function scheduleLine(label,value,home=false){
 return `<small class="scheduleLine"><b>${esc(label)}</b><span${home?' data-home="'+esc(value)+'"':''}>${esc(value)}</span></small>`
}
function travelDates(b){
 if(!b.start||!b.end)return scheduleLine('Dates','Open')
 return scheduleLine('Departure',travelDay(b.start))+scheduleLine('Return',travelDay(b.end))
}
function outboundSchedule(r,end){
 const start=r.depart.slice(0,10)
 const times=travelDay(start,false)+' · '+r.depart.slice(11,16)+' → '+r.land.slice(11,16)
 const duration=r.minutes?Math.floor(r.minutes/60)+'h '+r.minutes%60+'m':''
 const stops=r.stops===0?'Nonstop':r.stops===1?'1 stop':r.stops+' stops'
 return scheduleLine('Departure',times)+
   (nextDay(r)?'<em>Arrives '+esc(travelDay(r.land.slice(0,10)))+' · overnight</em>':'')+
   scheduleLine('Return',travelDay(end,end.slice(0,4)!==start.slice(0,4))+' · time pending',true)+
   scheduleLine('Flight',[duration,stops].filter(Boolean).join(' · '))
}
function flightSummary(r){
 return [r.route,r.stops?r.stops+' stop'+(r.stops===1?'':'s'):'Nonstop',r.minutes?Math.floor(r.minutes/60)+'h '+r.minutes%60+'m':'',r.overnight?'Arrives later than check-in day':''].filter(Boolean).join(' · ')
}
function planOverview(t){
 if(state.preview)return ''
 const p=t.report?.plan
 if(!p)return panel('Research status',empty(esc(t.research))+btn('Refresh report','refresh','soft'))
 const first=p.comparisons[0]?.pick
 const cards=p.comparisons.map(({start,end,pick:r,error,offset})=>{
   const same=first&&r&&first.property===r.property
   const delta=same?first.subtotal-r.subtotal:0
   const stored=t.searches?.findIndex(s=>s.start===start&&s.end===end&&s.suggestion?.property===r?.property&&s.suggestion?.subtotal===r?.subtotal)
   return `<article><b>${offset?'Alternate dates':'Requested dates'}</b>${travelDates({start,end})}
    ${r?`<h3>${esc(r.property)}</h3><b>${r.matched?'Requested property':'Different hotel · verify fit'}</b>
     ${scheduleLine('Flight',flightSummary(r))}<p>${r.premium?cash(r.premium)+' above the cheapest flight. Check the trade-off in travel time.':'Lowest returned fare.'}</p>
     <p>Flights + stay <b>${cash(r.subtotal)}</b>${offset&&same?' · '+cash(Math.abs(delta))+(delta>=0?' less':' more')+' than requested dates':''}</p>
     ${r.total?`<p>Planning total <b>${cash(r.total)}</b> including ${cash(r.allowance)} in allowances. ${+t.brief.budget?cash(Math.abs(+t.brief.budget-r.total))+(+t.brief.budget<r.total?' over budget':' left') :''}</p>`:''}
     ${stored>=0?btn('Inspect rates','inspectRates','soft',stored):''}`:empty(esc(error||'No flight and hotel pair returned. Try a different airport or hotel.'))}
   </article>`
 }).join('')
 return panel('Private trip plan',empty(esc(t.report.checked?.slice(0,16))+' UTC · Review prices, room capacity and terms before quoting.')+
   (p.advice?'<div class="notice"><b>AI review</b><p>'+esc(p.advice)+'</p></div>':'')+
   p.matches.map(m=>'<p><b>'+esc(m.title)+'</b> · '+esc(m.reason)+'</p>').join('')+
   (cards?'<div class="sourceGrid">'+cards+'</div>':'')+empty(esc(p.note))+
   '<small>Fees, meals, transfers and activities use planning allowances where applicable. Verify all add-ons, insurance and cancellation terms separately.</small>')
}
function marketStamp(s){
 return JSON.stringify([s?.start,s?.end,s?.area,s?.origin,s?.arrival,s?.air?.checked,s?.stay?.checked])
}


const galleryMap={
 'Aruba Marriott Resort & Stellaris Casino':[1,0],
 'Loews Miami Beach Hotel':[2,3],
 'Disney’s Polynesian Village Resort':[5,4],
 'The Royal at Atlantis':[6],
 'Hilton Hawaiian Village':[7],
 'Imperial Hotel Tokyo':[9,8],
 'Las Vegas Hilton at Resorts World':[10],
 'Disney’s Pop Century Resort':[11]
}
const captions=['Hotel lobby','Tradewinds Lounge · check access','Hotel grounds','View from the boardwalk','Resort panorama','Waterfront view','Royal Towers','Rainbow Tower','Dining at the hotel','Hotel exterior','Resorts World complex','Resort panorama']
function hotelImage(o,url){
 return `<img data-property class="photo" loading="lazy" referrerpolicy="no-referrer" src="${esc(url)}" alt="${esc(o.title)} · Google Hotels">`
}
function cardArt(o){
 if(o.gateway!==undefined)return areaArt(o)
 if(o.photos?.length)return hotelImage(o,o.photos[0])
 if(['hotel','resort'].includes(o.style?.toLowerCase())&&!propertyPics.includes(o.title)&&!Object.hasOwn(galleryMap,o.title))
   return '<div class="noPropertyImage">Property photo unavailable</div>'
 return art(o.destination,o.style,o.title)
}
function gallery(o){
 if(o.photos?.length)return `<section class="gallery" aria-label="Property photos">${o.photos.map(url=>'<figure>'+hotelImage(o,url)+'<figcaption>Google Hotels</figcaption></figure>').join('')}</section>`
 const ids=Object.hasOwn(galleryMap,o.title)&&galleryMap[o.title]
 if(!ids)return cardArt(o)
 return `<section aria-label="Property photos" class="gallery">${ids.map(i=>`<figure><img src="/gallery${i}.webp" alt="${esc(o.title)} · ${captions[i]}"><figcaption>${captions[i]}</figcaption></figure>`).join('')}${propertyPics.includes(o.title)?art(o.destination,o.style,o.title):''}</section>`
}
document.addEventListener('error',e=>{
 const x=e.target
 if(!x.matches?.('img[data-property],.gallery img'))return
 const fallback=document.createElement('div')
 fallback.className='photo missingPhoto'
 fallback.textContent='Property photo unavailable'
 x.replaceWith(fallback)
},true)

function art(dest,style,title=''){
 if(Object.hasOwn(galleryMap,title)&&!propertyPics.includes(title))return `<img data-property class="photo" loading="lazy" src="/gallery${galleryMap[title][0]}.webp" alt="${esc(title)} · ${captions[galleryMap[title][0]]}">`
 const pos=propertyPics.indexOf(title)
 if(pos>=0)return `<div class="photo actual propertyPhoto" role="img" aria-label="${esc(photoLabel(title)+' · '+title)}" style="background-position:${pos%4*100/3}% ${Math.floor(pos/4)*50}%"></div>`

 const more={'Dominican Republic':0,Aruba:1,'Turks and Caicos':2,Italy:3,'Costa Rica':4,'United Kingdom':5,France:6,'Las Vegas':7,Spain:8,Bermuda:11,Japan:15}
 const extra=title.includes('Negril')?9:title.includes('Ka’anapali')?10:title.includes('Andermatt')?12:title.includes('Ikos')?14:more[dest]
 if(Number.isInteger(extra))return `<div class="photo actual more" role="img" aria-label="${esc(dest)} destination photo" style="background-position:${extra%4*100/3}% ${Math.floor(extra/4)*100/3}%"></div>`
 const indexes={Bahamas:0,Greece:3,Jamaica:4,Mexico:5,Switzerland:6,Japan:7,Hawaii:8,Orlando:9,Miami:10,'Myrtle Beach':11,'Puerto Rico':12}
 const matches=[['The Royal',16],['The Cove',16],['Margaritaville',1],['Baha Mar',17],['SLS',15],['Rosewood',18],['Sandals Bahamas',18],['Disney Cruise',2],['Royal Caribbean',14],['Ikos',13],['Ocean Club',15]]
 const i=matches.find(([key])=>title.startsWith(key))?.[1]??(style?.toLowerCase()==='cruise'?19:indexes[dest])
 if(i===undefined)return photo(style)
 return `<div class="photo actual" role="img" aria-label="${esc(dest)} destination photo" style="background-position:${(i%5)*25}% ${Math.floor(i/5)*100/3}%"></div>`
}
function browse(){
  const chosen=getSetting('featured','')
  const offset=Math.floor(Date.now()/86400000)%places.length
  const list=places.map((_,i)=>[...places[(i+offset)%places.length],(i+offset)%places.length]).sort((a,b)=>Number(b[0]===chosen)-Number(a[0]===chosen))
  return list.filter(p=>enabled(p[2])).map(([dest,copy,type,season,cls,i])=>{
    return `<article class="postcard" data-name="${dest}" data-type="${type}" data-season="${season}">
    ${btn(`${art(dest,type)}<span class="type">${type}</span><div class="caption"><span>${esc(dest)}<small>${copy}</small></span>${icon('arrow')}</div>`,'place','cover',i)}
    </article>`
  }).join('')
}
const enabled=k=>!(state.settings.disabled||[]).includes(k)
function dailyStays(items,day=Math.floor(Date.now()/86400000)){
 const groups=new Map()
 for(const o of items.filter(o=>['hotel','resort'].includes(o.style?.toLowerCase()))){
   if(!groups.has(o.destination))groups.set(o.destination,[])
   groups.get(o.destination).push(o)
 }
 const regions=[...groups.values()]
 return regions.slice(day%regions.length).concat(regions.slice(0,day%regions.length)).slice(0,6).map(group=>group[Math.floor(day/regions.length)%group.length])
}
function home(){
 const picks=state.trips.filter(t=>!['Completed','Canceled'].includes(t.status))
 const tour=state.email&&!state.agent
 const teaser=tour&&state.favorites.length?state.library.find(o=>state.favorites.includes(o.title)):null
 const picture=getSetting('cover','Sailboat')
 return `<section class="vista ${(picture==='Island bay')!==!!slide?'island':''}">
  <div class="wrap lead">
    <div class="eyebrow"><span></span>${esc(getSetting('kicker','Your personal travel advisor'))}</div>
    <h1>Where to <em>next?</em></h1>
    <p>${esc(getSetting('intro','Share your travel plans. Explore handpicked options and get a personal quote from your advisor.'))}</p>
    <form class="quick" data-op="ask">${icon('sparkle')}<input name="text" aria-label="Describe your vacation" placeholder="A week in the Bahamas for four…" maxlength="2000" required><button class="send" aria-label="Start planning"><span>Start planning</span>${icon('arrow')}</button></form>
    <div class="chips">${['A family beach trip','A Caribbean cruise','Surprise me'].map((v,i)=>btn(v,'idea','',i===2?'Plan a trip anywhere':ideas[2-i][2])).join('')}</div>
  </div>
  <div class="wrap horizon"><div>${btn('↓ &nbsp; Explore destinations','jump','', 'discover')}</div>
  <div class="tools"><span class="counter">0${slide+1} &nbsp; ━━━ &nbsp; 02</span>${btn(icon('arrow')+'<span class="sr">Previous photo</span>','slide','circle reverse')+btn(icon('arrow')+'<span class="sr">Next photo</span>','slide','circle')}</div></div></section>
  ${state.demo?`<section class="demoBar"><div class="wrap row"><span><b>Practice mode</b> · Real destinations · Practice requests only</span><div>${btn('Try a complete example '+icon('arrow'),'sample')}${btn('Show advisor workflow','walkthrough','soft')}</div></div></section>`:''}
  ${tour?`<section class="wrap welcome"><h2>Your travel desk</h2>${btn(state.favorites.length+' saved ideas','saved','soft')}
  ${picks.map(t=>btn(esc(t.brief.destination+' · '+t.brief.start+' · '+t.status),'openTrip','soft',t.id)).join('')}
  ${teaser?btn('Explore more in '+esc(teaser.destination),'idea','soft','Visit '+teaser.destination):''}</section>`:''}
  <section class="wrap discovery" id="discover"><div class="row"><div><div class="overline">THE DESTINATION EDIT</div><h2>Find your kind of <em>escape.</em></h2></div>
  ${btn('Filters &nbsp; +','filters','soft')}</div>
  <form id="filters" hidden>${select('name','Destination',['All',...new Set(places.map(x=>x[0]))])+select('type','Trip type',['All',...styles.slice(1)])+select('season','Season',['All','Spring','Summer','Fall','Winter'])+field('price','Your budget (optional)','number')}
  <small class="wide">Your advisor checks current rates and contacts you by email or phone.</small></form>
  <div class="atlas">${browse()}</div><p hidden id="noMatches">No matching ideas. Try a wider filter or describe the trip above.</p></section>
  <section class="wrap"><h2>What would you like to do?</h2><div class="chips">${['See the pyramids in Egypt','Go somewhere warm','See my team play this week','Explore the Caribbean','Plan a ski trip'].map(text=>btn(text,'idea','soft',text)).join('')}</div></section>
  ${getSetting('promo','')&&state.settings.until>=clockDay()?`<div class="wrap promo"><strong>${esc(state.settings.promo)}</strong> · Through ${esc(state.settings.until)} ${btn('Ask about this offer','idea','soft',state.settings.promo)}</div>`:''}
  <section class="wrap editorial" id="advice"><div class="photo b3"></div><div><div class="overline">THE PERSONAL TOUCH</div><h2>From a first idea<br>to a <em>real itinerary.</em></h2>
  ${[['01','Describe the trip','Tell us your dates, who’s coming and what matters to you.'],['02','Compare your favorites','Choose up to four options and request a quote for each.'],['03','Meet your advisor','Your advisor checks supplier rates, answers questions and confirms the details with you.']].map(x=>`<div class="step"><i>${x[0]}</i><div><b>${x[1]}</b><p>${x[2]}</p></div></div>`).join('')}
  ${btn('Plan a call '+icon('phone'),'call','primary')}</div></section>
  ${state.settings.reviews?state.testimonials.map(t=>`<blockquote class="wrap">“${esc(t)}”</blockquote>`).join(''):''}
  <footer><div class="wrap row">${credits} · © ${new Date().getFullYear()} ${esc(state.settings.brand)} ${btn('Display settings','access')} ${btn('Privacy & terms','privacy')} ${btn('Refer a friend ↗','refer')}</div></footer>`
}
function clockDay(){return new Date().toISOString().slice(0,10)}
function sampleBrief(){
 const start=new Date()
 start.setUTCDate(start.getUTCDate()+90)
 const end=new Date(start);end.setUTCDate(start.getUTCDate()+7)
 return {destination:'Bahamas',origin:'Newark',start:start.toISOString().slice(0,10),end:end.toISOString().slice(0,10),ages:'8, 12',party:'4',style:'Flexible',budget:'5000',preferences:'Family trip with a water park'}
}
function compare(){
 const picked=draft.results.filter(o=>draft.choices.includes(o.title))
 return `<section class="wrap dashboard">${btn('← Trip options','expand','soft')}<h1>Compare vacations</h1>
 <div class="compare">${picked.map(o=>`<article class="panel">${cardArt(o)}<h2>${esc(o.title)}</h2>${estimate(o)}<b>${esc(o.why||o.area)}</b><p>${esc(o.destination)} · ${esc(o.style)}</p>${story(o)}${btn('Details','detail','soft',draft.results.indexOf(o))}</article>`).join('')}</div>
 ${picked.length?btn(draft.early?'Add trip details':(draft.discovery?'Send preferences (':'Request quotes (')+picked.length+')',draft.early?'edit':'request','primary'):''}</section>`
}
const purposes=['Open','Romance','Family','Adventure','Relaxation','City break']
const tripThemes={
 romance:['Romance','Couples getaway'],family:['Family','Family activities'],water:['Family','Water attractions'],
 privacy:['Romance','Quieter setting'],beach:['Relaxation','Beach access'],spa:['Relaxation','Spa'],
 luxury:['','Luxury stay'],mountains:['Adventure','Mountain setting'],adventure:['Adventure','Outdoor activities'],
 city:['City break','City location'],inclusive:['','Inclusive plan'],views:['','Scenic views'],parks:['Family','Theme parks']
}
function sampleParts(x,b,air=null){
 const n=(Date.parse(b.end)-Date.parse(b.start))/86400000,p=+b.party
 if(!x.nightly||b.extras||p>6||n>21||air===null&&!/^(ewr|newark|jfk|new york|nyc|lga|philadelphia|phl|boston|bos)$/i.test(b.origin.trim()))return null
 const children=b.ages.split(/,|and/).filter(v=>/^\d+$/.test(v.trim())).length
 const stay=n*Math.max(Math.ceil(p/4),Math.ceil((p-children)/2))*x.nightly
 return {Airfare:p*(air??x.air),Lodging:stay,Meals:x.tags.includes('inclusive')?0:65*p*n,Transfers:65*p,Activities:35*p*n,'Tax and fee reserve':Math.round(stay*.15)}
}
function ranked(items,b){
 const goal=b.purpose||'Open',q=b.preferences?.toLowerCase()||''
 return items.filter(x=>fitsParty(x,b)).map(x=>{
   const tags=x.tags||[], reasons=[]
   let points=x.estimate?(x.estimate.above?-500:22):0
   if(matchPriority(x,b))points+=60
   if(/water ?park|slides|lazy river/.test(q)&&tags.includes('water'))points+=45
   if((b.preferInclusive||/all.inclusive/.test(q))&&tags.includes('inclusive'))points+=45
   if(/(?:no|skip|avoid) cruises?/i.test(q)&&x.style==='cruise')points-=200
   for(const tag of tags){
    const [theme,reason]=tripThemes[tag]||[]
    if(!reason)continue
    const wanted=tag==='water'?/water ?park|slides/.test(q):q.includes(tag)
    if(wanted||theme===goal){points+=wanted?9:4;reasons.push(reason)}
   }
   if(goal==='Romance'){
    if(tags.includes('romance'))points+=30
    if(tags.includes('couples'))points+=10
    if(x.style==='cruise')points-=20
   }
   if(goal==='Family'&&tags.includes('family'))points+=20
   if(x.total&&b.budget&&x.total<=+b.budget)points+=3
   if(q.includes(x.title.toLowerCase()))points+=60
   if(x.area&&q.includes(x.area.toLowerCase()))points+=15
   if(matchPriority(x,b)&&!reasons.includes(b.priority))reasons.unshift(b.priority)
   return {...x,points,why:reasons.slice(0,3).join(' · ')||[x.area||x.destination,x.style].join(' · ')}
 }).sort((a,b2)=>(b.ranking==='Lowest total'?0:b2.points-a.points)||((a.total||Infinity)-(b2.total||Infinity))||b2.points-a.points)
}
const shifted=(iso,n)=>new Date(Date.parse(iso)+n*86400000).toISOString().slice(0,10)
function retainDates(b,offers){
 const key=JSON.stringify([b.origin,b.destination,b.party,b.ages,b.rooms,b.seating,b.required,b.style,b.budget,b.strict,b.margin,b.extras])
 if(draft.dateKey!==key){draft.dateKey=key;draft.dates=[]}
 draft.dates=(draft.dates||[]).filter(r=>r.until>Date.now()&&(r.start!==b.start||r.end!==b.end))
 for(const o of offers)if(o.estimate)draft.dates.push({title:o.title,start:b.start,end:b.end,amount:o.estimate.amount,high:o.estimate.high,until:Date.now()+1800000})
}
function dateGraph(){
 const rows=(draft.dates||[]).filter(r=>r.until>Date.now())
 const name=rows.find(r=>rows.some(x=>x.title===r.title&&x.start!==r.start&&Date.parse(x.end)-Date.parse(x.start)===Date.parse(r.end)-Date.parse(r.start)))
 if(!name)return ''
 const options=rows.filter(r=>r.title===name.title&&Date.parse(r.end)-Date.parse(r.start)===Date.parse(name.end)-Date.parse(name.start)).sort((x,y)=>x.start.localeCompare(y.start))
 const low=Math.min(...options.map(o=>o.amount)),high=Math.max(...options.map(o=>o.amount))
 return `<section class="panel"><h3>${esc(name.title)} · flights + stay</h3><small>Bars compare the lowest estimates for each stay. Select dates to recheck.</small>${options.map(x=>`<div><meter min="0" max="${high}" value="${x.amount}" aria-label="Estimated party total"></meter>${btn(esc(x.start+' – '+x.end)+' · '+estimateLabel(x)+(x.amount===low?' · Lowest checked':''),'pickDates','soft',x.start+'|'+x.end)}</div>`).join('')}</section>`
}

function dateChoices(b){
 if(!b.start||!b.end||b.end<=b.start)return ''
 const months=b.dateMode==='Choose a month'||b.flexibility?.startsWith('Any week')||b.flexibility?.startsWith('Cheapest week')
 if(['Flexible departure','Flexible return'].includes(b.dateMode)){
  const depart=b.dateMode==='Flexible departure'
  return dateGraph()+group('Adjust one date',[-3,-1,1,3].map(n=>{
   const start=depart?shifted(b.start,n):b.start,end=depart?b.end:shifted(b.end,n)
   return start>=clockDay()&&start<end?btn(esc(start+' – '+end),'pickDates','soft',start+'|'+end):''
  }).join(''))
 }
 const offsets=months?[0,7,14,21,28]:[-3,-1,1,3]
 return dateGraph()+group('Try other dates',empty('Same length of stay. Your advisor will check which dates work best.')+
  offsets.map(n=>months?shifted(b.start.slice(0,8)+'01',n):shifted(b.start,n)).filter(d=>d>=clockDay()&&d!==b.start&&(!months||d.slice(0,7)===b.start.slice(0,7))).map(d=>btn(esc(d+' – '+shifted(d,(Date.parse(b.end)-Date.parse(b.start))/86400000)),'shift','soft',d)).join(''))
}
const kidsMentioned=text=>/\b(?:kids?|children|child|infants?|baby|babies)\b/i.test(text)
function dateAndParty(text,b){
 const result={}
 const num=v=>({one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10}[v?.toLowerCase()]||Number(v))
 const adjust=text.match(/\b(add|remove) (another|one|two|three|\d+) (adult|traveler|person|guest)/i)
 if(adjust&&+b.party)result.party=String(+b.party+(adjust[1].toLowerCase()==='add'?1:-1)*(num(adjust[2])||1))
 const count=text.match(/\b(?:make (?:that|it)|family of|group of|party of|for)\s+(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\b(?!\s*(?:days?|weeks?|nights?|months?))/i)
 if(count)result.party=String(num(count[1]))
 if(/honeymoon|romantic|anniversary|fianc[ée]|my (?:girl|boy)friend/i.test(text)){
   result.purpose='Romance'
   if(!b.party&&!result.party)result.party='2'
   if(!b.ages&&!/kids?|child/i.test(text))result.ages='Adults only'
 }else if(/family|kids?|child/i.test(text))result.purpose='Family'
 else if(/hiking|adventure/i.test(text))result.purpose='Adventure'
 if(/\b(?:two|2) adults?\b/i.test(text)&&!/kids?|child/i.test(text)&&!b.ages)result.ages='Adults only'
 if(/surprise me|no destination|anywhere/i.test(text)&&!state.library.some(o=>text.toLowerCase().includes(o.destination.toLowerCase())))result.destination='Anywhere'
 if(/all.inclusive/i.test(text)&&!/\bresort|hotel|cruise/i.test(text)&&!b.style)result.style='Flexible'
 if(result.purpose==='Romance'&&!/\bresort|hotel|cruise/i.test(text)&&!b.style)result.style='Flexible'
 const months='january february march april may june july august september october november december'.split(' ')
 const name=text.toLowerCase().match(new RegExp('\\b('+months.join('|')+')\\b'))?.[1]
 if(/\b(?:just |only )?(?:me and (?:a|my) friend|(?:a|my) friend and (?:me|i)|the two of us)\b/i.test(text)&&!kidsMentioned(text)){
   result.party='2';result.ages='Adults only'
 }
 if(/\b(?:just me|travel(?:l)?ing solo|by myself|solo trip)\b(?! and)/i.test(text)&&!kidsMentioned(text)){
   result.party='1';result.ages='Adults only'
 }
 if(!name)return result
 let year=text.match(/\b20\d\d\b/)?.[0]||b.start?.slice(0,4)
 const assumed=!year
 if(assumed){
   const today=clockDay(),day=Number(text.toLowerCase().split(name)[1]?.match(/^\s+(\d{1,2})(?!\d)/)?.[1]||31)
   year=String(+today.slice(0,4)+Number((months.indexOf(name)+1)*100+day<+today.slice(5,7)*100 + +today.slice(-2)))
 }
 const prefix=year+'-'+String(months.indexOf(name)+1).padStart(2,'0')+'-'
 const tail=text.toLowerCase().slice(text.toLowerCase().indexOf(name)+name.length).trim()
 const from=tail.match(/^(\d{1,2})\b(?!\d)|^(\d{1,2})(?:st|nd|rd|th)/)
 const after=tail.match(/(?:to|through|until|return(?:ing)?(?: on)?|[-–—])\s*(?:[A-Za-z]+ )?(\d{1,2})(?:st|nd|rd|th)?\b/i)
 const nights=+(text.match(/(\d+)\s*nights?/i)?.[1]||7)
 if(!from){
   const day=/second week/i.test(text)?8:/third week/i.test(text)?15:/fourth week/i.test(text)?22:1
   result.start=prefix+String(day).padStart(2,'0')
   if(result.start<clockDay()&&result.start.slice(0,7)===clockDay().slice(0,7))result.start=clockDay()
   result.end=shifted(result.start,nights)
   result.flexibility=(/cheapest/i.test(text)?'Cheapest week':/first|second|third|fourth/i.test(text)?'Preferred week':'Any week')+' · provisional dates, confirm before quoting'
 }else if(after&&text.toLowerCase().split(name).length<=3){
   result.start=prefix+String(from[1]||from[2]).padStart(2,'0')
   const endMonth=months.find(m=>m!==name&&tail.includes(m))
   result.end=(endMonth?String(+year+Number(months.indexOf(endMonth)<months.indexOf(name)))+'-'+String(months.indexOf(endMonth)+1).padStart(2,'0')+'-':prefix)+after[1].padStart(2,'0')
   result.flexibility=''
 }else if(/\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten) (?:weeks?|nights?)\b/i.test(text)){
   result.start=prefix+String(from[1]||from[2]).padStart(2,'0')
 }
 if(assumed&&result.start)result.assumedYear=year
 return result
}
function costCards(t){
 return (t.plans||[]).map(p=>{
  const matched=t.flights?.requested?.find(o=>o.title===p.title)||t.flights?.items?.find(o=>o.title===p.title&&o.origin===t.brief.origin)
  const rows=Object.entries(matched?.parts||p.parts)
  return group(esc(p.title)+' · planning costs',source(p.source)+(matched?empty(esc(matched.origin+' → '+matched.arrival)):'')+(rows.length?
    rows.map(([k,v])=>`<div class="line">${esc(k)}<b>${cash(v)}</b></div>`).join('')+
    `<h3>${cash(rows.reduce((sum,[,v])=>sum+v,0))} sample total</h3><small>Illustrative USD allowances for up to two adults and four guests per room. Confirm occupancy, fees, flights, tickets and optional protection before quoting.</small>`:
    empty('Request a current supplier price and check the inclusions.')))
 }).join('')
}
function matchedAlternatives(){
 const b=draft.brief, dest=b.destination.toLowerCase().replace(/^the /,'')
 const types=[...new Set(state.library.filter(o=>[o.destination.toLowerCase(),o.area?.toLowerCase()].includes(dest)).map(o=>o.style.toLowerCase()))]
 if(b.required||b.strict==='Strict'&&b.budget)return empty('No verified match for '+esc(b.required||'your strict budget')+'. Edit your requirements or request a custom search.')+(b.required?btn('Review must-haves','reviewMusts','soft'):'')
 return empty(types.length?'No match for this trip type and party. Check occupancy or try another type.':'I couldn’t confirm a match for these dates. Request a custom search or try different dates.')+
  types.filter(x=>x!==b.style.toLowerCase()).map(x=>btn('Try '+esc(x),'tryType','soft',x)).join('')
}
function alternateAirports(origin){
 const group=[['Newark','EWR','New York','NYC','JFK','LGA','Philadelphia','PHL'],['Miami','MIA','Fort Lauderdale','FLL'],['Boston','BOS','Providence','PVD']].find(g=>g.some(v=>v.toLowerCase()===origin?.toLowerCase()))
 if(!group)return ''
 const airports=group.filter(x=>/^[A-Z]{3}$/.test(x)&&x!=='NYC'&&x!==origin.toUpperCase())
 return empty('Other departures to check with your advisor')+airports.map(x=>btn(x,'airport','soft',x)).join('')
}

function clarified(text,b,reply){
 const changes={...reply,...parseTrip(text),...dateAndParty(text,b)}
 if(/\bsant[oa] dom(?:ingo|imgo)\b/i.test(text)&&!/\bfrom sant[oa] dom/i.test(text))changes.destination='Santo Domingo'
 if(/\b(?:baseball|ballgame|ball game)\b/i.test(text)&&!b.preferences?.toLowerCase().includes('baseball'))
   changes.preferences=[b.preferences,'Baseball game'].filter(Boolean).join('\n')
 if(!b.origin&&!changes.origin&&/^[a-z]{3}[.!]?$/i.test(text.trim())&&!/^(yes|no|the|and|for|two|one|ten)$/i.test(text.trim())){
   const code=text.trim().slice(0,3).toUpperCase()
   if(state.locations?.some(place=>place.codes?.includes(code)))changes.origin=code
 }
 const clean=text.toLowerCase().replace(/(?:depart(?:ing)?|flying|fly|leave|leaving)?\s*(?:from|out of)\s+([a-z\s]+?)(?=\s+(?:to|in|on|with|for|this|next|during|january|february|march|april|may|june|july|august|september|october|november|december)\b|[,.;]|$)/gi,(_,origin)=>{
   changes.origin=origin.trim().split(/\s+/).map(w=>w.length===3?w.toUpperCase():w[0]?.toUpperCase()+w.slice(1)).join(' ')
   return ' '
 })
 const words=clean.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll('&','and')
 let best=-1
 for(const item of state.library){
  for(const name of [item.area,item.destination,item.title]){
   if(!name)continue
   const key=name.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll('&','and')
   const pos=words.lastIndexOf(key)
   if(pos<0||pos<best||/[a-z]/.test(words[pos-1]||'')||/[a-z]/.test(words[pos+key.length]||''))continue
   best=pos
   changes.destination=item.destination
  }
 }
 if(best<0){
   for(const place of state.locations||[]){
     const city=place.city.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
     if((' '+words.replace(/[.,!?]/g,' ')+' ').includes(' '+city+' ')){changes.destination=place.city;break}
   }
 }
 if(/\bhotels?\b/i.test(text)&&!/\bresorts?\b/i.test(text))changes.style='Hotel'
 else if(/\bresorts?\b/i.test(text)&&!/\bhotels?\b/i.test(text))changes.style='Resort'
 if(best<0&&changes.origin&&changes.destination?.toLowerCase()===changes.origin.toLowerCase())delete changes.destination
 if(best<0&&/surprise me|anywhere|no destination/i.test(text))changes.destination='Anywhere'
 if(best<0&&!changes.destination&&!b.destination){
   const unknown=text.match(/(?:to|visit|in) ([A-Z][a-z]+(?: [A-Z][a-z]+)?)(?:[.,]|$| from | for | in )/)
   if(unknown&&!/january|february|march|april|may|june|july|august|september|october|november|december/i.test(unknown[1]))changes.destination=unknown[1]
 }
 if(/(?:no|remove|without a) budget/i.test(text))changes.budget=''
 else{
   const money=[...text.matchAll(/(?:\$\s*|budget(?: is| of| to)?\s+|under\s+)([0-9][\d,]*(?:\.\d{1,2})?)\s*(k\b)?/gi)].at(-1)
   if(money)changes.budget=String(Math.round(+money[1].replaceAll(',','')*(money[2]?1000:1)*100)/100)
 }
 const count=x=>Number(x)||({one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10}[x?.toLowerCase()]||0)
 const adults=count(text.match(/(\d+|[a-z]+) adults?\b/i)?.[1])
 const kids=count(text.match(/(\d+|[a-z]+) (?:kids?|children|child)\b/i)?.[1])||changes.ages?.match(/\d+/g)?.length||0
 if(adults&&!/\b(?:add|remove)\b/i.test(text)){
  changes.party=String(adults+kids)
  if(!kids&&!/family|kids?|children|child\b/i.test(text))changes.ages='Adults only'
 }
 if(kids&&!changes.ages&&b.ages==='Adults only')changes.ages=''
 if(changes.purpose==='Family'&&!kids&&!adults&&+changes.party>2&&!kidsMentioned(text)&&!changes.ages){
   changes.ages='';changes.confirmParty=true
 }
 if(/(?:no|skip|avoid) cruises?/i.test(text))changes.style='Flexible'
 const requested=text.match(/(?:prefer|prioritize|must have|need|want)\s+(?:a |an )?(spa|beach|water park|all.inclusive|nightlife|privacy)/i)
 if(requested)changes.priority=priorityOptions.find(x=>x.toLowerCase()===requested[1].toLowerCase())||b.priority||'Balanced'
 const iso=text.match(/\b20\d\d-\d\d-\d\d\b/g)
 if(iso?.length===2)[changes.start,changes.end]=iso
 const length=text.match(/(?:for |make (?:it |that )?)?(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s*(nights?|weeks?)\b/i)
 const start=changes.start||b.start
 if(length&&start&&(!changes.end||changes.flexibility?.includes('provisional'))){
   changes.start=start
   changes.end=shifted(start,count(length[1])*(length[2].toLowerCase().includes('week')?7:1))
 }
 const newMonth=text.match(/\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d\d?)(?:st|nd|rd|th)?\b/i)
 if(newMonth&&!changes.start&&(length||/return/i.test(text))){
  const yr=text.match(/\b20\d\d\b/)?.[0]||b.start?.slice(0,4)
  if(yr){
   const m='janfebmaraprmayjunjulaugsepoctnovdec'.indexOf(newMonth[1].slice(0,3).toLowerCase())/3+1
   const dt=yr+'-'+String(m).padStart(2,'0')+'-'+newMonth[2].padStart(2,'0')
   if(length){changes.start=dt;changes.end=shifted(dt,count(length[1])*(/week/i.test(length[2])?7:1))}
   else changes.end=dt
  }
 }
 return changes
}
const priorityOptions=['Balanced','Beach','Water park','All-inclusive','Privacy','Spa','Nightlife','City','Adventure']
function matchPriority(x,b){
 const value=b.priority||'Balanced'
 const key=({'Water park':'water','All-inclusive':'inclusive'})[value]||value.toLowerCase()
 return value!=='Balanced'&&x.tags?.includes(key)
}
function fitsParty(o,b){
 if(!o)return false
 const adults=b.ages?.trim().toLowerCase()==='adults only'
 return (!o.tags?.includes('adult')||adults)&&(!o.tags?.includes('couples')||adults&&+b.party===2)&&(!o.title?.includes('Canaves')||adults)
}

function parseTrip(text){
 const out={}
 const match=text.match(/\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d\d?)\s*(?:-|–|to|through)\s*(\d\d?),?\s+(\d{4})/i)
 if(match){
  const month='JanFebMarAprMayJunJulAugSepOctNovDec'.toLowerCase().indexOf(match[1].slice(0,3).toLowerCase())/3+1
  const iso=n=>[match[4],String(month).padStart(2,'0'),n.padStart(2,'0')].join('-')
  out.start=iso(match[2]);out.end=iso(match[3])
 }
 const adults=text.match(/(\d+|two|one) adults?/i),kids=text.match(/(\d+|two|one) (?:kids?|children|child)\b/i)
 const count=x=>({two:2,one:1}[x?.[1].toLowerCase()]||Number(x?.[1]||0))
 if(adults&&kids)out.party=String(count(adults)+count(kids))
 if(/adults only/i.test(text))out.ages='Adults only'
 const ages=text.match(/(?:\bages?|\baged|\b(?:kids?|children|child|sons?|daughters?)\s+(?:are|is))\s+(\d{1,2}(?:(?:\s*,\s*|\s+and\s+)\d{1,2})*)/i)
 if(ages)out.ages=ages[1].split(/\s*(?:,|and)\s*/i).join(', ')
 const airport=text.match(/\bfrom ([A-Za-z ]{2,32}?)(?: to | for | on | in | with | (?:January|February|March|April|May|June|July|August|September|October|November|December)\b|[,.]|$)/i)
 if(airport)out.origin=airport[1]
 const money=text.match(/\$([\d,]+)/)
 if(money)out.budget=money[1].replaceAll(',','')
 return out
}
document.addEventListener('input',event=>{
 if(!event.target.closest('#filters'))return
 const f=Object.fromEntries(new FormData($('#filters')))
 for(const card of document.querySelectorAll('.postcard')){
  card.hidden=['name','type','season'].some(k=>f[k]!=='All'&&card.dataset[k]!==f[k])
 }
 $('#noMatches').hidden=!!$('.postcard:not([hidden])')
})

let cooldown=0, cooling
function showCooldown(){
 clearInterval(cooling)
 const tick=()=>{
  const seconds=Math.max(0,Math.ceil((cooldown-Date.now())/1000))
  document.querySelectorAll?.('[data-countdown]').forEach(el=>el.textContent=seconds?'Chat paused · '+seconds+'s':'')
  if(!seconds)clearInterval(cooling)
 }
 cooling=setInterval(tick,500)
 tick()
}
function conversation(){
  return `<div class="row"><b class="mia"><svg aria-hidden="true" viewBox="0 0 40 40" width="36" height="36"><circle cx="20" cy="20" r="20" fill="#b7eadb"/><path fill="#38242b" d="M5 31Q1 3 20 3T35 31Z"/><path fill="#08746b" d="M6 34Q20 17 34 34Q20 46 6 34"/><path fill="#edb58f" d="M10 15Q17 14 20 8Q24 14 30 15V20A10 10 0 0 1 10 20"/><path stroke="#422539" stroke-width="2" d="M16 18v2m8-2v2m-7 3q3 3 6 0" fill="none"/></svg>Mia</b><div class="tools">${page==='plan'?btn('Start over','reset'):sym('expand','expand','Expand chat')}${sym('minus','collapse','Minimize')}</div></div>
   <div class="history" aria-live="polite">${draft.history.length?draft.history.map(([who,msg])=>`<p class="${who}">${esc(msg)}</p>`).join(''):'<p>Where would you like to go? Tell me about your dates, travelers and must-haves.</p>'}</div>
   <small data-countdown role="status"></small><small>${state.ai?'AI trip planner · Leave out sensitive details':'Guided trip planner'}</small>${state.canConnect?btn(state.ai?'Manage AI':'Connect AI','connectAI','soft'):''}${composer()}`
}
const musts=['Adults only','Family friendly','Beachfront','All inclusive','Water park','Nonstop']
function partyState(b){
 const ages=b.ages&&/^\d|^,/.test(b.ages)?b.ages.split(/,| and /).map(v=>v.trim()):[]
 const count=Math.max(ages.length,+b.kids||0)
 return {kids:count,adults:Math.max(1,(+b.party||2)-count),rooms:+b.rooms||1,ages}
}
function travelers(b){
 const {adults,kids,rooms,ages}=partyState(b),group=b.group==='yes'||adults+kids>9
 const step=(key,label,n,min,max)=>`<div class="counter"><b>${label}</b><button type="button" aria-label="Remove ${label}" data-step="${key}" value="-1" ${n<=min?'disabled':''}>−</button><output aria-live="polite">${n}</output><button type="button" aria-label="Add ${label}" data-step="${key}" value="1" ${n>=max?'disabled':''}>+</button></div>`
 const limit=group?200:9
 return `${b.confirmParty?'<p class="notice">Add children from your family total and select their ages at check-in.</p><label class="check"><input type="checkbox" required data-confirm-adults> Everyone is an adult</label>':''}<input type="hidden" name="party"  value="${adults+kids}"><input type="hidden" name="kids" value="${kids}"><input type="hidden" name="rooms" value="${rooms}"><input type="hidden" name="ages" value="${kids?ages.join(', '):'Adults only'}">
 ${step('adults','Adults',adults,Math.max(1,rooms),limit-kids)}
 ${step('kids','Children',kids,0,limit-adults)}
 <div class="ageGrid">${Array.from({length:kids},(_,i)=>`<label>Child ${i+1} age<select required data-age="${i}"><option value="">Age</option>${Array.from({length:18},(_,n)=>`<option value="${n}" ${String(n)===ages[i]?'selected':''}>${n===0?'Under 1':n}</option>`).join('')}</select></label>`).join('')}</div>
 ${b.style==='Cruise'?'':'<details '+(draft.roomsChosen?'open':'')+'><summary>Room preferences (optional)</summary>'+step('rooms','Rooms',rooms,1,adults)+'</details>'}
 <label class="check"><input type="checkbox" data-group ${group?'checked':''} ${adults+kids>9?'disabled':''}> Group inquiry · up to 200 guests</label>
 <div data-infant ${ages.some(x=>x!==''&&+x<2)?'':'hidden'}>${select('seating','Infant seating',['Ask advisor','On lap','Own seat'],b.seating)}</div>
 ${group?'<small>Group pricing requires advisor confirmation.</small>':rooms>1?'<small>Adults are split evenly and children placed in the smallest room groups. Separate room searches cannot guarantee simultaneous availability.</small>':''}`
}
const areaFilters=[['domestic','Domestic only'],['shortFlight','Nearby flights (about 1,600 miles)'],['accessible','Step-free access required'],['dry','Low rainfall (≤ 2 mm/day)'],['lowHumidity','Humidity ≤ 70%']]
function details(){
 const b=draft.brief,ready=!b.confirmParty&&['destination','origin','start','end','party','ages'].every(k=>b[k])&&!b.flexibility?.includes('provisional')
 const mode=b.dateMode||(b.flexibility?'Flexible dates':'Exact dates')
 const detailsBlock=(title,body,open)=>`<details class="wide tripFold" ${open?'open':''}><summary>${esc(title)}</summary><div class="fields">${body}</div></details>`
 const place=(k,label,id)=>`<div class="locationField"><label for="${id}Input">${label}</label><input id="${id}Input" name="${k}" required value="${esc(b[k])}" role="combobox" aria-autocomplete="list" aria-controls="${id}" aria-expanded="false" autocomplete="off"><div role="listbox" aria-label="${label}" id="${id}" hidden></div></div>`
 const route=place('origin','Flying from','origins')+place('destination','Where to?','places')+
 (state.atlas?'<small>Place data from <a href="https://www.geonames.org/" rel="noopener" target="_blank">GeoNames</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY</a> and OurAirports</small>':'')+
 (state.geoEnabled?'<small><a href="https://www.geoapify.com/" target="_blank" rel="noopener">Powered by Geoapify</a></small>':'')+
 select('dateMode','Timing' ,['Exact dates','Flexible dates','Flexible departure','Flexible return','Choose a month','Undecided'],mode)+
 `<div class="wide fields" data-exact ${['Choose a month','Undecided'].includes(mode)?'hidden':''}>${field('start','Departure','date',b.start,true)+field('end','Return','date',b.end,true)}</div>
 <div data-month ${mode==='Choose a month'?'':'hidden'}>${field('month','Travel month','month',b.month||b.start?.slice(0,7))}</div>
 <div data-duration ${mode==='Exact dates'?'hidden':''}>${select('duration','Preferred nights',Array.from({length:30},(_,i)=>String(i+1)),b.duration||'7')}</div>`+
 (b.flexibility?.includes('provisional')?'<small>Suggested dates · please check</small>':'')
 const party=partyState(b)
 const prefs=select('style','Trip type',styles.filter(enabled),styles.find(x=>x.toLowerCase()===b.style?.toLowerCase()))+select('purpose','Occasion',purposes,b.purpose)+select('priority','Top priority',priorityOptions,b.priority)+
 `<div class="wide">Must-haves<div class="chips">${musts.map(v=>`<label class="check"><input data-must type="checkbox" value="${v}" ${b.required?.includes(v)?'checked':''}>${v}</label>`).join('')}</div></div>`+
 field('budget','Party budget · USD (optional)','number',b.budget)+select('strict','Budget limit',['Flexible','Strict'],b.strict)+field('margin','Extra flexibility · USD','number',b.margin||'500')
 return panel(ready?'Ready for takeoff?':'Let’s plan your getaway',
 (b.destination&&!ready&&!/^(Anywhere|Flexible|Open)$/i.test(b.destination)&&!b.event?btn('Explore areas first','early','soft'):'')+form('options',
 detailsBlock((b.origin||'From')+' → '+(b.destination||'Where to?')+' · '+(b.start?b.start+' – '+(b.end||'?'):'Choose dates'),route,!ready)+
 detailsBlock(party.adults+' adults · '+party.kids+' children · '+(draft.roomsChosen?party.rooms+' rooms':'Advisor arranges rooms'),'<div class="wide" data-party>'+travelers(b)+'</div>',!ready)+
 detailsBlock('Trip style & budget'+(b.budget?' · '+cash(+b.budget):''),prefs,!ready)+
 detailsBlock('Advanced preferences',area('preferences','Special requests',b.preferences)+field('loyalty','Rewards · no IDs','text',b.loyalty)+field('link','Inspiration','url',b.link)+field('extras','Add-ons','text',b.extras)+
 field('interests','Experiences','text',b.interests)+field('avoid','Places or activities to avoid','text',b.avoid)+
 field('event','Team or event','text',b.event)+field('minTemp','Minimum typical high · °F','number',b.minTemp)+
 areaFilters.map(([k,label])=>tick(k,label,b[k]==='yes')).join('')+
 (state.demo?tick('propertyMode','Practice property search',b.propertyMode):''),false),'Find options '+icon('arrow')))
}
function syncPlanner(f){
 const el=f.elements,mode=el.dateMode.value
 for(const [key,show] of Object.entries({exact:!['Undecided','Choose a month'].includes(mode),month:mode==='Choose a month',duration:mode!=='Exact dates'})){
  const box=f.querySelector('[data-'+key+']')
  box.hidden=!show
  box.querySelectorAll('input,select').forEach(x=>{x.disabled=!show;x.required=show})
 }
 const infant=f.querySelector('[data-infant]')
 infant.hidden=![...f.querySelectorAll('[data-age]')].some(x=>x.value!==''&&+x.value<2)
 el.seating.disabled=infant.hidden
 el.start.min=clockDay()
 el.end.min=el.start.value?shifted(el.start.value,1):clockDay()
 el.margin.closest('label').hidden=el.strict.value==='Strict'
 el.margin.disabled=el.strict.value==='Strict'
 for(const x of f.querySelectorAll('[data-must]')){
   x.disabled=x.value==='Adults only'&&+el.kids.value>0
   if(x.disabled)x.checked=false
 }
 draft.brief.required=[...f.querySelectorAll('[data-must]:checked')].map(x=>x.value).join(', ')
 draft.brief.flexibility=mode==='Exact dates'?'':mode
}
document.addEventListener('invalid',e=>{
 const fold=e.target.closest?.('.tripFold')
 if(fold)fold.open=true
},true)
document.addEventListener('click',e=>{
 const x=e.target.closest('[data-step],[data-group]')
 if(!x)return
 const f=x.form,b=draft.brief
 rememberForm()
 const p=partyState(b)
 if(x.dataset.step==='kids'&&b.confirmParty&&+x.value===1&&p.adults>p.rooms){
   p.adults--
   b.familyTotal=+b.party
 }else if(x.dataset.step==='kids'&&b.familyTotal===+b.party&&p.adults-Number(x.value)>=p.rooms){
   p.adults-=+x.value
 }else if(x.dataset.step==='adults')delete b.familyTotal
 if(['adults','kids'].includes(x.dataset.step)){b.confirmParty=false;draft.partyKnown=true}
 if(x.dataset.step==='rooms')draft.roomsChosen=true
 if(x.dataset.step)p[x.dataset.step]+=+x.value
 else b.group=x.checked?'yes':''
 if(b.unitBudget&&b.budgetBasis==='Per person'&&['adults','kids'].includes(x.dataset.step)){
   b.budget=String(Math.round((p.adults+p.kids)*+b.unitBudget*100)/100)
   f.elements.budget.value=b.budget
 }
 Object.assign(b,{party:String(p.adults+p.kids),kids:String(p.kids),rooms:String(p.rooms),ages:p.kids?p.ages.slice(0,p.kids).join(', '):'Adults only'})
 f.querySelector('[data-party]').innerHTML=travelers(b)
 syncPlanner(f);rememberForm()
 if(x.dataset.step)f.querySelector('[data-step="'+x.dataset.step+'"][value="'+x.value+'"]')?.focus()
})
function normalizeDates(b){
 if(b.dateMode==='Undecided')b.start=b.end=''
 if(b.dateMode==='Exact dates'){delete b.duration;delete b.month}
 if(+b.kids===0)delete b.seating
 if(b.dateMode==='Choose a month'){
  b.start=[clockDay(),b.month+'-01'].sort().pop()
  if(!b.start.startsWith(b.month))throw Error('Choose a current or future month.')
  b.end=shifted(b.start,+b.duration)
  b.flexibility='Any week · provisional'
 }
 if(b.destination.toLowerCase()==='palm beach')throw Error('Palm Beach, Aruba or Palm Beach, Florida? Select a location.')
}

function estimateLabel(r){
 const usd=n=>Number(n).toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:Number.isInteger(n)?0:2})
 return usd(r.amount)+(r.high>r.amount?' – '+usd(r.high):'')
}
function estimate(o,detail=false){
 const r=o.estimate
 if(!r)return '<small>Pricing on request</small>'
 const b=draft.brief
 const warning=r.above?'Above budget':+b.budget>0&&r.high>+b.budget?'Some options above budget':''
 const note=detail?`<small>${r.high>r.amount?'Lowest and highest matching combinations for your dates. ':''}Includes round-trip flights, lodging and reported hotel taxes. Meals, transfers, bags and activities may cost extra. ${+b.rooms>1?'Rooms priced separately. Confirm availability together. ':''}Your advisor confirms the final price.</small>`:''
 return `<div class="tripEstimate"><strong>${estimateLabel(r)}</strong>Estimated flights + stay for ${+b.party||'your group'}${warning?'<br>'+warning:''}</div>${note}`
}
function areaArt(o){
 const code=o.gateway
 if(['CAI','SPX','HRG','ASW','LXR','SSH','GGT','JFK'].includes(code))
    return `<img class="photo areaPhoto" src="/area-${code}.${code==='CAI'?'jpg':'png'}" alt="${esc(o.area)}" loading="lazy">`
 if(o.area==='Paradise Island')return art('Bahamas','resort','The Royal')
 if(o.area==='Cable Beach')return art('Bahamas','resort','Baha Mar')
 if(o.photo)return art(o.photo,'adventure')
 return `<div class="areaPlaceholder" aria-hidden="true">${icon('up')}${esc(o.destination)}</div>`
}
function areaStory(o){
 return `<p>${esc(o.notes)}</p>${o.landmarks?.length?'<b>Places to explore</b><p>'+esc(o.landmarks.join(' · '))+'</p>':''}
 ${o.seasonal?'<p>'+esc(o.seasonal)+' · NASA POWER climate averages</p>':''}
 <b>For your advisor to check</b><p>${esc([...(o.checks||[]),'Flights, room arrangements, local transport and current availability'].join(' · '))}</p>`
}
function areaResults(){
 const b=draft.brief
 const send=btn(draft.early?'Add trip details':draft.choices.length?'Send preferences ('+draft.choices.length+')':'Ask my advisor',draft.early?'edit':'request','primary')
 return `<div class="row"><h2>${draft.results.length?'Where to explore':'Let’s narrow it down'}</h2>${btn('Edit details','edit','soft')}</div>
 <div class="notice"><b>${esc(b.destination)}${b.party?' · '+esc(b.party)+' travelers':''}</b>
 ${b.start?travelDates(b):''}<p>${esc(draft.results.length?'Choose up to four areas. Your advisor will check flights, stays and pricing.':draft.discovery)}</p></div>
 ${draft.results.length?`<div class="tripGrid areas">${draft.results.map((o,i)=>`<article class="panel resultCard">
 ${areaArt(o)}<div class="tripBody"><div class="overline">${esc(o.destination)}</div>
 <h3>${esc(o.area)}</h3><small><b>Why it fits</b> · ${esc(o.notes)}</small>
 ${o.why!==o.notes?'<small>'+esc(o.why)+'</small>':''}
 ${o.checks?.length?'<small>'+esc(o.checks[0])+'</small>':''}
 <div class="tripButtons">${btn(draft.choices.includes(o.title)?'✓ Selected':'Select area','choose','primary',i)}
 ${btn('Details','detail','soft',i)}${btn(icon('heart')+(state.favorites.includes(o.title)?' Saved':' Save'),'favorite','soft',o.title)}
 </div></div></article>`).join('')}</div>`:''}
 <div class="chips">${draft.choices.length>1?btn('Compare selected','go','soft','compare'):''}${send}</div>
 <small class="photoNote">Area inspiration · Availability and budget fit require confirmation. ${credits}</small>`
}


function options(){
  if(draft.discovery)return areaResults()
  return `<div class="row"><h2>Trip options</h2>${btn('Edit details','edit','soft')}</div>
    <div class="notice"><b>${esc(draft.brief.destination)} · ${esc(draft.brief.party)} travelers</b>${travelDates(draft.brief)}
    <p>Pick up to four ideas. ${draft.results.some(o=>o.estimate)?'Estimates cover round-trip flights and lodging for your group. See Details for exclusions. ':''}Your advisor confirms pricing by phone or email.</p></div>
    ${draft.flights&&!draft.first?btn("Optional destinations ↓","showFlights","soft"):""}<small class="photoNote">Hotel photos appear when available. ${credits}</small>
    ${draft.first?btn('← Return to '+esc(draft.first.brief.destination),'firstChoice','soft'):''}
    ${draft.results.length?'':matchedAlternatives()}
    <div class="tripGrid">${draft.results.map((o,i)=>`<article class="panel resultCard">${cardArt(o)}<div class="tripBody">
      <div class="overline">${esc(o.area||o.destination)} · ${esc(o.style)}</div>
      <h3>${esc(o.title)}</h3>${estimate(o)}<small>${o.photos?.length?'Google Hotels · ':(propertyPics.includes(o.title)||Object.hasOwn(galleryMap,o.title))?photoLabel(o.title)+' · ':''}<b>Why it fits</b> · ${esc(cardReason(o,draft.brief))}</small><div class="tripButtons">
      ${btn(draft.choices.includes(o.title)?'✓ Selected':'Select for quote','choose','primary',i)}
      ${btn('Details','detail','soft',i)}${btn(icon('heart')+(state.favorites.includes(o.title)?' Saved':' Save'),'favorite','soft',o.title)}
    </div></div></article>`).join('')}</div>
    ${draft.choices.length>1?btn('Compare selected','go','soft','compare'):''}${btn(draft.choices.length?'Request quotes ('+draft.choices.length+')':'Request a custom quote','request','primary')}
    ${draft.first?'':flightIdeas()}${dateChoices(draft.brief)}${alternateAirports(draft.brief.origin)}`
}
function requestQuote(){
  dialog('Request a quote',`<p>${esc(draft.choices.join(' • ')||'Custom vacation')} · ${esc(draft.brief.destination)}</p>`+
    form('inquiry',field('name','Full name','text','',true)+field('email','Email','email',state.demo?'guest@example.test':state.agent?'':state.email,true)+
    select('contact','How to share pricing',['Email','Phone'])+field('phone','Phone for calls','tel')+(state.settings.appointments?select('slot','Optional call · UTC',['No call',...state.slots]):'')+
    tick('consent','I agree to share these details with the agency for this request.')+
    empty(state.demo?'Demo only. No email or booking will be sent.':'An advisor will confirm pricing. Do not include passport or payment details.'),'Submit request'))
}
let reportTimer
function pollReport(id){
 clearTimeout(reportTimer)
 reportTimer=setTimeout(async()=>{
   if(active!==id||page!=='trips'||!state.agent||document.hidden)return
   try{
     const fresh=await api('state')
     const t=fresh.trips.find(x=>x.id===id)
     if(!t||active!==id||!state.agent||page!=='trips')return
     if(['Queued','Checking sources'].includes(t.research))return pollReport(id)
     if(deskPage==='Brief'&&!modal.open&&!document.querySelector('form[data-edited]')){
       state=fresh;render()
     }else notify('Research updated. Refresh the report after saving edits.')
   }catch{notify('Refresh to check the research status.')}
 },4500)
}
let verifyTick,verifyDeadline=0
function verification(){
 main.innerHTML=`<div class="verifyStage"><section class="verifyCard" aria-labelledby="verifyTitle">
 <div class="verifyView" aria-hidden="true"></div>
 <div class="verifyBody"><div class="verifyTag"><img width="28" height="28" src="/icon.svg" alt=""> Advisor access</div>
 <h1 id="verifyTitle">Verify your sign-in</h1>
 <form data-op="verify">
 ${state.setup?'<p>Add FareSight to your authenticator with this private time-based setup key. Keep it to yourself.</p><code style="overflow-wrap:anywhere">'+esc(state.setup)+'</code>':''}
 <p id="otpHelp">Open your authenticator app and enter the six digits shown for FareSight.</p>
 <div class="row"><label for="otp">Authenticator code</label><span class="verifyTime" role="timer" aria-label="Sign-in time remaining"></span></div>
 <input id="otp" name="otp" type="text" inputmode="numeric" pattern="[0-9]{6}" autocomplete="one-time-code" aria-describedby="otpHelp otpError" placeholder="000000" required>
 <p id="otpError" role="alert"></p>
 <button class="primary">Verify &amp; continue ${icon('arrow')}</button>
 <small>The timer is for signing in. Your code refreshes separately.</small>
 </form>
 <div id="expired" role="status"></div>
 <a class="restartLogin" href="/api/google">Restart Google sign-in</a>
 </div></section></div>`
 const f=$('[data-op=verify]'),input=$('#otp')
 input.addEventListener('input',()=>{
   input.value=input.value.replace(/\D/g,'').slice(0,6)
   $('#otpError').textContent=''
   input.removeAttribute('aria-invalid')
 })
 function tick(){
   const seconds=Math.max(0,Math.ceil((verifyDeadline-Date.now())/1000))
   if(!seconds){
     clearInterval(verifyTick)
     const focused=f.contains(document.activeElement)
     f.remove()
     $('#verifyTitle').textContent='Sign-in expired'
     $('#expired').textContent='The three-minute window has closed. Sign in again to get a fresh timer.'
     $('.restartLogin').classList.add('primary')
     if(focused)$('.restartLogin').focus()
     return
   }
   const timer=$('.verifyTime')
   timer.textContent=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
   timer.classList.toggle('ending',seconds<=30)
 }
 verifyTick=setInterval(tick,250)
 tick()
}

function render(){
 clearInterval(verifyTick)
 clearTimeout(reportTimer)
  state.templates??=[]
  state.promotions??=[]
  state.slots??=[]
  state.favorites??=[]
  state.library??=[]
  page=location.hash.slice(1)||'home'
  document.body.dataset && (document.body.dataset.page=page)
  header()
  if(state.agent&&trip()?.searches?.length)queueMicrotask(updateRateTotal)
  aside.innerHTML=''
  if(page==='compare'&&draft.results)main.innerHTML=compare()
  else if(page==='plan'){
    main.innerHTML=`<div class="wrap plan ${minimized?'quietPlan':''} ${draft.results?'hasResults':''}"><section class="panel thread">${conversation()}</section><div>${draft.results?options():details()}</div></div>`
    const f=$('[data-op=options]');if(f)syncPlanner(f)
  }else if(page==='detail'&&draft.results?.[draft.index]){
    const item=draft.results[draft.index]
    if(draft.discovery)main.innerHTML=`<div class="wrap narrow areaPage">${btn(draft.previous==='compare'?'← Comparison':'← All areas','expand','soft')}
      ${areaArt(item)}<h1>${esc(item.title)}</h1>${areaStory(item)}
      <div class="chips">${btn(draft.choices.includes(item.title)?'Remove selection':'Select area','choose','primary',draft.index)}
      ${state.settings.sharing?btn('Share this idea','share','soft',item.title):''}</div></div>`
    else main.innerHTML=`<div class="wrap narrow">${btn(draft.previous==='compare'?'← Comparison':'← All options','expand','soft')}${gallery(item)}
      <small>${item.photos?.length?'Google Hotels':photoLabel(item.title)==='Travel inspiration'?'Trip idea':photoLabel(item.title)} · ${esc(item.destination)} · ${credits}</small><h1>${esc(item.title)}</h1>${estimate(item,true)}${story(item)}
      ${btn(draft.choices.includes(item.title)?'Remove selection':'Select for quote','choose','primary',draft.index)}
      ${form('extras',area('extras','Customize meals, activities and transfers',draft.brief.extras),'Update package')}
      ${state.settings.sharing?btn('Share this idea','share','soft',item.title):''}</div>`
  }else if(page==='trips')main.innerHTML=workspace()
  else if(page==='verify')verification()
  else main.innerHTML=home()
  if(page==='plan'&&(minimized||draft.results))aside.innerHTML=btn(icon('chat')+' Mia','float','primary '+(minimized?'':'mobileMia'))
  if(page!=='plan'&&page!=='verify'&&(!state.agent||page==='detail')&&(openChat||draft.history.length||page==='detail'||draft.results)){
    aside.innerHTML=openChat?`<section class="panel thread">${conversation()}</section>`:btn(icon('chat')+' Planner','float','primary')
  }
  if(state.agent&&trip()&&['Queued','Checking sources'].includes(trip().research)&&!state.preview)pollReport(active)
  if($('.history'))$('.history').scrollTop=$('.history').scrollHeight
}
function go(target){
  modal.close()
  if(target==='plan')openChat=false
  if(page===target)render()
  else location.hash=target
  window.scrollTo(0,0)
}


let tab='Overview'

const categoryList=['Hotel','Resort','Cruise','Adventure','Flights','Transfers','Cars','Rail','Activities','Packages','Insurance','Weather','Attractions','Safety','Entry requirements','Local costs']
function customize(){
 const s=state.settings
 return panel('Public homepage',form('settings',
  field('brand','Business name','text',s.brand,true)+field('kicker','Headline label','text',s.kicker)+
  area('intro','Welcome message',s.intro)+select('cover','Cover photograph',['Sailboat','Island bay'],s.cover)+
  select('featured','First destination',['Rotate daily',...new Set(places.map(p=>p[0]))],s.featured)+
  field('promo','Public promotion','text',s.promo)+field('until','Promotion ends','date',s.until)+
  (state.preview?'':tick('autoRates','Research live rates on inquiry and restart (one per flight search and room mix per date)',s.autoRates??state.demo)+tick('explain','Compare directory matches using AI',s.explain??true))+
  (state.preview?'':tick('propertyPhotos','Show property photos from Google Hotels. Images load directly from Google.',!!s.propertyPhotos))+
  ['appointments','reviews','sharing'].map(k=>tick(k,'Allow '+k,s[k])).join('')+
  (state.demo&&!state.preview?tick('uploads','Allow fictional attachments',s.uploads):'')+
  '<details class="wide"><summary>Research categories to exclude</summary>'+categoryList.map(k=>tick('hide'+k,k,!enabled(k))).join('')+'</details>',
  'Save preferences'))
}
const running=t=>!['Completed','Canceled'].includes(t.status)
function deadlines(t){
 return [[t.brief.start,'Departure'],[t.booking.cancel,'Cancellation cutoff'],[t.booking.refund,'Refund deadline'],...t.quotes.filter(q=>q.decision==='Pending').map(q=>[q.expires,'Proposal review']),[t.booking.deadline,'Payment due'],[t.slot?.slice(0,10),'Consultation'],...(t.tasks||[]).filter(o=>!o.done).map(o=>[o.date,o.title])]
 .filter(([d])=>d).sort(([a],[b])=>a.localeCompare(b))
}
function urgency(t){
 if(!running(t))return '9999'
 return deadlines(t)[0]?.[0]||'9998'
}
const canManage=()=>state.owner||state.demo||state.preview
function overview(queue){
 const trips=state.trips.filter(running),today=clockDay()
 const due=trips.flatMap(t=>deadlines(t).map(([d,title])=>({d,title,t}))).sort((a,b)=>a.d.localeCompare(b.d))
 const drops=state.alerts.filter(a=>a.event.includes('drop'))
 const urgent=due.filter(x=>x.d<=today)
 const cards={
  Briefing:panel('Daily briefing',`<small>${esc(today)} · UTC</small><p>${trips.filter(t=>t.status==='New inquiry').length} new inquiries · ${urgent.length} items due or past due · ${drops.length} price alerts</p>`+
   rows(due.slice(0,6),x=>btn(esc(x.d+' · '+x.title+' · '+x.t.name),'trip','line',x.t.id),'No pending deadlines.')),
  Watchlist:panel('Price watchlist',rows(trips.filter(t=>t.observations.length||t.booking.watch),t=>{
    const ref=t.booking.watch||t.observations.at(-1)?.basis
    const series=t.observations.filter(o=>o.basis===ref),last=series.at(-1)
    const delta=series.length>1?last.total-series.at(-2).total:0
    const summary=last?cash(last.total)+(delta?' · '+(delta<0?'↓ ':'↑ ')+cash(Math.abs(delta)):'')+' · Low '+cash(Math.min(...series.map(o=>o.total))):'Awaiting first price'
    return btn(esc(t.name+' · '+t.brief.destination+' · '+ref+' · '+summary),'trip','line',t.id)
  },'Record a price in an inquiry to start a watch.')),
  Updates:panel('Recent updates',rows(state.alerts.slice(0,10),a=>btn(esc(a.event)+' · '+date(a.time),'trip','line',a.trip))+(canManage()?btn('Dismiss updates','clear','soft'):'')),
  Inquiries:queue,
  Assistant:panel('Private assistant',form('assistant',area('prompt','Ask about trips or deadlines','',true),'Ask assistant')+empty('Answers are for review. No changes are made.'))
 }
 const keys=Object.keys(cards)
 const order=[...new Set([...(localStorage.layout||'').split(','),...keys])].filter(k=>keys.includes(k))
 return `<div class="metrics">${[['Active trips',trips.length],['Booked',trips.filter(t=>t.status==='Booked').length],['Due now',urgent.length]].map(([k,v])=>panel(k,'<strong>'+v+'</strong>')).join('')}</div><div class="widgets">${order.map((k,i)=>`<div class="widget"><div class="moves">${i?btn('↑','upWidget','soft',k):''}${i<order.length-1?btn('↓','downWidget','soft',k):''}</div>${cards[k]}</div>`).join('')}</div>`
}
function toolsPanel(){
 return panel('Reusable templates',removable('templates',x=>`<div><b>${esc(x.title)}</b> · ${esc(x.kind)}<p>${esc(x.text)}</p></div>`)+
  form('template',field('title','Template name','text','',true)+select('kind','Use for',['Message','Proposal','Itinerary'])+area('text','Template text','',true),'Save template'))+
  panel('Private supplier promotions',removable('promotions',o=>`<div><b>${esc(o.title)}</b> · ${o.until<clockDay()?'Expired':'Ends'} ${esc(o.until)}<p>${esc(o.eligibility)}</p></div>`)+form('promotion',field('title','Offer','text','',true)+field('until','Ends','date','',true)+area('eligibility','Who qualifies?','',true),'Save promotion'))
}
function diagnostics(){
 const h=state.health||{}
 const rows=[['Process uptime',h.uptime===undefined?'Browser preview':Math.floor(h.uptime/60)+' minutes'],['Primary AI',h.models?.[0]],['Backup AI',h.models?.[1]],['Flights and hotels',h.flights],['Search attempts this month',h.flightCalls??'Refresh for count'],['Monthly search cap',h.flightLimit??0],['Destination guides',h.guides],['Travel feed',h.research],['Watch feed',h.watch],['Email',h.mail],['Last backup',h.backup||'No snapshot recorded'],['AI calls today',h.daily??0],['Daily limit',h.limit??0],...Object.entries(h.metrics||{}),['Bundled airports',state.airportIndex],...Object.entries(state.atlasCounts||{}).map(([k,v])=>['Regional index · '+k,v])]
 return panel('Service status',empty('Configuration and process counters. Provider billing is tracked separately.')+rows.map(([k,v])=>`<div class="line">${esc(k)}<b>${typeof v==='boolean'||v===undefined?(v?'Configured':'Off'):esc(v)}</b></div>`).join(''))
}
function insertTemplates(kind){
 if(!state.agent)return ''
 return (state.templates||[]).map((x,i)=>x.kind===kind?btn('Use '+esc(x.title),'useTemplate','soft',i):'').join('')
}
function itinerary(t){
 const b=t.booking
 const days=(b.itinerary||'').split('\n').filter(Boolean)
 const payment=state.agent&&/^https:\/\//i.test(b.payment||'')?`<a class="primary" rel="noreferrer" target="_blank" href="${esc(b.payment)}">Pay supplier ↗</a>`:''
 const routes=days.map((line,i)=>{
   const [text,location]=line.split('|')
   const d=new Date(t.brief.start+'T12:00:00Z')
   d.setUTCDate(d.getUTCDate()+i)
   return `<details class="day"><summary>Day ${i+1} · ${esc(d.toISOString().slice(0,10))}</summary><p>${esc(text)}</p>${location?`<a target="_blank" rel="noreferrer" href="https://www.openstreetmap.org/search?query=${encodeURIComponent(location.trim())}">Map · ${esc(location)} ↗</a>`:''}</details>`
 }).join('')
 return payment+routes
}
function emailLogin(){
 dialog('Email sign-in',form('password',field('email','Email','email','',true)+field('password','Password · 12+ characters','password','',true)+
 '<details class="wide"><summary>Create account or reset password</summary><p>Enter your email above and request a verification code. Enter your new password and code, then continue.</p>'+btn('Email a code','sendCode','soft')+field('code','Code from your email')+'<p id="codeStatus"></p></details>','Continue'))
}
function story(o,b=draft.brief){
 if(o.gateway!==undefined)return areaStory(o)
 const tags=o.tags||[],has=t=>tags.includes(t),q=(b.preferences||'').toLowerCase()
 const family=b.purpose==='Family'||/\d/.test(b.ages||'')
 const ages=/^\d[\d, &and]*$/i.test(b.ages||'')?' for ages '+b.ages:''
 const wantedWater=b.priority==='Water park'||/water ?park|slides|lazy river/.test(q)
 const honeymoon=b.purpose==='Romance'||/honeymoon|anniversary|romantic/.test(q)
 const nights=(Date.parse(b.end)-Date.parse(b.start))/86400000
 const days=nights>0?nights+' nights':'your stay'
 let why=o.notes,advantage='',check='Your advisor will confirm availability, inclusions and cancellation terms.'
 if(o.title==='Margaritaville Beach Resort Nassau'){
   why=(family?'For your family, ':'For a beach break, ')+'Fins Up! pairs a lazy river with kids’ slides and larger slides. That gives your group both quieter and more active options'+ages+'.'
   advantage='Overnight guests with current wristbands have park access, so you can split a day between swimming and the slides without a separate excursion.'
   check='The resort lists a four-foot minimum for the large slides. Check each child’s height and confirm current access rules.'
 }else if(o.title==='The Royal at Atlantis'){
   why='Aquaventure and marine exhibits give you two different ways to spend a day on Paradise Island'+(family?'. That variety can help when the kids want different activities.':'.')
   advantage='With '+days+', you can spread the park and exhibits across different days instead of planning another transfer.'
   check='Confirm slide height rules, park maintenance dates and which activities require reservations.'
 }else if(o.title==='Grand Hyatt Baha Mar'){
   why='You can alternate between Cable Beach and Baha Bay. '+(wantedWater?'That covers both your beach and water park requests.':'This suits a group that wants a mix of active and quiet days.')
   advantage='Keeping both activities on the resort grounds makes it easier to return to the room between outings.'
   check='Ask about water park hours, dining arrangements and the room occupancy limit.'
 }else if(o.style==='cruise'){
   why=o.notes
   advantage='One cabin can be your base while the ship travels between stops.'
   check='A port visit is shorter than a resort stay. Confirm sailing dates and time ashore before choosing flights.'
 }else if(honeymoon&&has('couples')){
   why='For a trip for two, the couples-only setting keeps the focus on time together. '+o.notes
   advantage='An inclusive plan can simplify dinner arrangements during '+days+'.'
   check='Confirm operating dates, room location and which activities need a reservation.'
 }else if(honeymoon&&has('romance')){
   why='For time together in '+(o.area||o.destination)+', '+o.notes.charAt(0).toLowerCase()+o.notes.slice(1)
   advantage=has('spa')?'You can plan downtime at the spa without arranging another transfer.':has('privacy')?'A quieter base leaves room for unplanned afternoons together.':'This gives you a place to unwind between outings.'
   check='Verify how private the room is and whether the view you want requires a specific room category.'
 }else if(family&&has('family')){
   why='For your group of '+b.party+', '+o.notes.charAt(0).toLowerCase()+o.notes.slice(1)
   advantage=has('water')?'On-site water activities make it easier to plan a day without additional travel.':has('inclusive')?'An inclusive stay can simplify planning meals for everyone.':'A single base makes it easier to keep the group together.'
   check='Confirm sleeping arrangements, child policies and access'+ages+'.'
 }else if(has('mountains')){
   advantage='A mountain base suits outdoor days and slower evenings.'
   check='Verify seasonal operations and weather before planning outdoor activities.'
 }else if(has('city')){
   advantage='A central base can shorten travel between sightseeing stops.'
   check='Check airport transfers and travel time to the next city.'
 }else if(has('beach')){
   advantage='Staying near the beach makes it easier to fit swimming around day trips.'
   check='Confirm beach access, meal plans and any resort restrictions.'
 }
 if((b.preferInclusive||/all.inclusive/.test(q))&&!has('inclusive'))check+=' An all-inclusive plan has not been verified.'
 if(wantedWater&&!has('waterpark')&&!(has('water')&&/\bwater ?park\b/i.test(o.notes)))check+=' A water park has not been verified here.'
 return `<div class="rationale"><p><b>Why it fits</b> ${esc(why)}</p>${advantage?'<p><b>Planning advantage</b> '+esc(advantage)+'</p>':''}<p><b>What to check</b> ${esc(check)}</p></div>`
}
function recommendation(t){
 const rows=t.flights?.requested||[]
 const selected=t.choices||[]
 const byName=new Map()
 for(const row of rows)if(!byName.has(row.title))byName.set(row.title,row)
 const options=[...byName.values()].map(o=>({...o,notes:state.library.find(x=>x.title===o.title)?.notes||'',total:Object.values(o.parts).reduce((a,b)=>a+b,0)}))
 if(!options.length)return ''
 if(t.flights.mode==='indicative'||rows.some(o=>o.airOnly)){
   const byRoute=new Map()
   for(const row of rows){
     const key=row.origin+' → '+row.arrival
     if(Number.isFinite(row.parts.Airfare)&&(!byRoute.has(key)||byRoute.get(key)>row.parts.Airfare))byRoute.set(key,row.parts.Airfare)
   }
   return group('Departure comparison · '+esc(t.originalDestination||t.brief.destination),
     '<p>Indicative airfare only. One adult fare multiplied by the party size. Check seats, bags and child fares. Lodging has not been priced in this comparison.</p>'+
     [...byRoute].sort((a,b)=>a[1]-b[1]).map(([route,fare])=>{
       const left=Number(t.brief.budget)-fare
       return '<article><b>'+esc(route)+'</b>'+scheduleLine('Group flights',cash(fare))+(+t.brief.budget?scheduleLine(left<0?'Over budget':'Remaining',cash(Math.abs(left))):'')+'</article>'
     }).join(''),true)
 }
 const shortlist=ranked(options,t.brief).sort((a,b)=>Number(b.total<=+t.brief.budget)-Number(a.total<=+t.brief.budget))
 const top=shortlist[0]
 return group('Advisor comparison · '+esc(t.originalDestination||t.brief.destination),
 `<div class="notice"><b>First to check · ${esc(top.title)}</b><p>${esc(top.why)}. ${top.total>+t.brief.budget?'The model is over budget. Compare shorter stays or another route.':'The model leaves '+cash(t.brief.budget-top.total)+' for changes.'}</p>
 <small>${t.flights.mode==='sample'?'Practice figures only':'Indicative adult fares multiplied by party size, with estimated ground costs'}. Confirm every component before calling.</small></div>`+
 shortlist.map(o=>`<article><b>${esc(o.title)} ${selected.includes(o.title)?'· Selected':''}</b><p>${esc(o.origin)} → ${esc(o.arrival)} · Group airfare ${cash(o.parts.Airfare)}
After flights ${cash(+t.brief.budget-o.parts.Airfare)} · Stay and fees ${cash(o.parts.Lodging+o.parts['Tax and fee reserve'])}
Meals, activities and transfers ${cash(o.parts.Meals+o.parts.Activities+o.parts.Transfers)}
<b>Modeled trip ${cash(o.total)}</b> · ${cash(Math.abs(t.brief.budget-o.total))} ${o.total>+t.brief.budget?'over':'left'}</p>
${source(state.knowledge.find(x=>x.title===o.title)?.source)}</article>`).join(''),true)
}

function flightIdeas(){
 const b=draft.brief,r=draft.flights
 if(!(+b.budget>0)||!enabled('Flights')||!r||r.mode==='off')return ''
 const selected=r.airports.includes(draft.airport)?draft.airport:'All'
 const tabs=['All',...r.airports].map(k=>btn(esc(k),'routeTab',selected===k?'primary':'soft',k)).join('')
 const destinations=new Map()
 for(const item of r.items){
   if(selected!=='All'&&selected!==item.origin)continue
   if(!destinations.has(item.destination))destinations.set(item.destination,item)
 }
 const label=r.mode==='sample'?'Practice search · Example flights and stay costs. No live fares.':r.mode==='indicative'?'Based on recent flight searches. Open an idea to check flights and stays together.':'Flight search is unavailable. Ask your advisor to check routes.'
 const cards=[...destinations.values()].map(o=>`<article class="route">
   <div class="overline">${esc(o.origin)} → ${esc(o.arrival)} · Round trip</div>
   <h3>${esc(o.destination)}</h3><p>${esc(o.title)}</p><small>${esc((o.tags||[]).map(k=>tripThemes[k]?.[1]).filter(Boolean).slice(0,2).join(' · '))}</small>
   ${travelDates(b)}${Number.isInteger(o.stops)?scheduleLine('Flight',o.stops?o.stops+(o.stops===1?' stop':' stops'):'Nonstop'):''}
   ${btn('Explore '+esc(o.destination),'useRoute','soft',r.items.indexOf(o))}</article>`).join('')
 return group('Optional destinations · Flights first',`<p>From ${esc(b.origin)} for ${esc(b.party)} travelers. We start with lower airfares. Your advisor checks the full trip against your budget.</p>
   <div class="routeTabs">${tabs}</div><p><small>${label}${r.partial?' Some airport searches were unavailable.':''}</small></p>
   <div class="routeGrid">${cards||empty(!r.airports.length?'Enter a city or a three-letter departure airport.':b.extras?'Your custom add-ons need an advisor review.':'No complete matches for these dates and preferences. Try another airport, shorter stay or a flexible trip type.')}</div>`,true)
}
function routeCosts(t){
 const r=t.flights
 if(!r?.items?.length)return ''
 const seen=new Set()
 const rows=r.items.filter(o=>{
   const key=o.origin+o.arrival
   if(seen.has(key))return false
   seen.add(key);return true
 })
 return group('Flight and stay comparison',empty(r.mode==='sample'?'Illustrative flights and costs only.':'SerpApi Explore · one adult fare multiplied by party size. Verify seats, child fares and luggage. Lodging is checked separately.')+
 rows.map(o=>{
   const air=o.parts.Airfare,total=Object.values(o.parts).reduce((a,b)=>a+b,0)
   return `<article><b>${esc(o.origin)} → ${esc(o.arrival)} · ${esc(o.title)}</b><p>Group flights ${cash(air)} · Remaining after flights ${cash(+t.brief.budget-air)}${o.airOnly?'':'<br>Trip model '+cash(total)+' · Buffer '+cash(+t.brief.budget-total)}</p></article>`
 }).join(''))
}

function workspace(){
  if(!state.email)return `<div class="wrap narrow"><h1>My trips</h1><p>Sign in with the email from your request to review proposals, messages and travel documents.</p>${btn('Sign in','account','primary')}</div>`
  const tabs=state.agent?['Overview','Inquiries','Suppliers','Calendar','Finances','Templates','Knowledge','Research','Settings','Status']:['My trips','Favorites']
  if(state.owner)tabs.push('Advisors')
  else if(state.agent&&!state.demo&&!state.preview)tabs.splice(2,tabs.length-2,'Calendar','Research')
  if(!tabs.includes(tab))tab=tabs[0]
  return `<div class="wrap dashboard"><div class="row"><h1>${state.agent?'Advisor workspace':'My trips'}</h1>
    ${btn(state.agent?'＋ New inquiry':'Plan a trip','reset','primary')}</div>
    ${state.demo?empty('Portfolio demo · Fictional information only · Switch roles under Account.'):''}
    <nav>${tabs.map(x=>btn(x,'tab',tab===x?'selected':'',x)).join('')}</nav>
    ${trip()?tripView(trip()):section()}</div>`
}
function rows(list,fn,msg='Nothing here yet.'){
  return list.length?list.map(fn).join(''):empty(msg)
}
function removable(key,label){
  return rows(state[key],(o,i)=>`<div class="line">${label(o)}${btn('Remove','remove','soft',key+':'+i)}</div>`)
}
function section(){
  const trips=state.agent?[...state.trips].sort((a,b)=>urgency(a).localeCompare(urgency(b))):state.trips
  const queue=panel(state.agent?'Client inquiries':'Requests','<input id="filter" type="search" placeholder="Find by traveler, destination or status" aria-label="Filter inquiries">'+rows(trips,t=>btn(`<span>${esc(t.name)} · ${esc(t.brief.destination)}<small>${esc(t.brief.start)} · ${esc(t.brief.party)} travelers</small></span><b>${esc(t.status)} →</b>`,'trip','line',t.id),'No requests yet. Start a trip to create one.'))
  switch(tab){
    case 'Overview':return overview(queue)
    case 'Status':return diagnostics()
    case 'Templates':return toolsPanel()
    case 'Suppliers':return panel('Directory',removable('suppliers',o=>`<div><b>${esc(o.title)}</b> ${source(o.url)}<p>${esc(o.notes)}</p></div>`))+
      panel('Add supplier',form('supplier',field('title','Company','text','',true)+field('url','HTTPS booking link','url')+area('notes','Destinations, specialties and benefits'),'Save supplier'))
    case 'Research':return archive(trips)+insights(trips)
    case 'Calendar':return timelineList(trips.filter(running))+(canManage()?
      panel('Consultation availability',rows(state.allSlots,(s,i)=>`<p>${esc(s)} ${state.slots.includes(s)?btn('Remove','remove','soft','slots:'+i):'Reserved or past'}</p>`)+form('slot',field('slot','Start time · UTC','datetime-local','',true),'Add availability')):'')
    case 'Finances':{
      const sum=k=>state.ledger.reduce((s,o)=>s+(o.kind===k?o.total:0),0)
      return panel('Manual ledger · USD',`<h3>Net ${cash(sum('Commission')-sum('Expense'))}</h3><p>Expected ${cash(sum('Expected commission'))} · Received ${cash(sum('Commission'))} · Expenses ${cash(sum('Expense'))}</p>`+
        removable('ledger',o=>esc(o.kind+' · '+o.title)+' '+cash(o.total))+form('record',select('kind','Type',['Commission','Expected commission','Expense'])+field('title','Memo','text','',true)+field('total','Amount','number','',true),'Add record'))
    }
    case 'Knowledge':return panel('Research library','<input id="libraryFilter" type="search" placeholder="Find a destination or property" aria-label="Search research library">'+removable('knowledge',e=>`<div data-record>${esc(e.destination)} · ${esc(e.title)} · ${e.public?'Public':'Private'} · ${source(e.source)}<p>${esc(e.notes)}</p></div>`))+
      panel('Verify a travel source',form('entry',field('title','Property or experience','text','',true)+field('destination','Destination','text','',true)+
        select('style','Type',styles.slice(1))+field('source','Source URL','url','',true)+area('notes','Verified facts','',true)+
        '<details class="wide"><summary>Optional exact package price</summary>'+field('total','USD','number')+field('expires','Valid through','date')+
        field('origin','Departure')+field('party','Travelers','number')+field('ages','Child ages / Adults only')+field('start','Start','date')+field('end','End','date')+'</details>'+
        tick('verified','Source checked by me')+tick('public','Authorized for public display'),'Save source'))
    case 'Advisors':return panel('Advisor access',empty('Add a Google account, then share your site link privately. Each advisor sets up their own authenticator on first sign-in and sees only assigned inquiries. No email is sent.')+
      form('team',field('address','Google account','email','',true),'Add advisor')+
      rows(state.team,m=>`<article><h3>${esc(m.email)}</h3><small>${!m.active?'Suspended':m.enrolled?'Enrolled':'Awaiting setup'}</small><div class="chips">${[m.active?'Suspend':'Restore','Reset','Remove'].map(label=>btn(label==='Reset'?'Reset authenticator':label,'manage','soft',label.toLowerCase()+' '+m.email)).join('')}</div></article>`))+
      panel('Recent access changes',rows(state.teamLog.slice(0,25),x=>`<p>${date(x.time)} · ${esc(x.action)} · ${esc(x.email||'Owner')} ${esc(x.trip)}</p>`))
    case 'Settings':return customize()+
        panel('Review moderation',rows(trips.filter(t=>t.review),t=>`<p>${esc(t.review)} ${btn(t.published?'Hide':'Publish','publish','soft',t.id)}</p>`))
    case 'Favorites':return panel('Saved ideas',rows(state.favorites,v=>btn(esc(v),'savedIdea','soft',v)+btn('Remove','favorite','soft',v)))+btn('Refer a friend','refer','primary')
    default:return queue
  }
}
function quoteCard(t,q){
  return `<article><h3>${esc(q.option||'Trip proposal')} · ${state.agent?cash(q.total)+' · ':''}${esc(q.decision)}</h3><p>${esc(q.details)}</p>
    <small>Review by ${esc(q.expires)} · Your advisor shares pricing by phone or email.</small>
    ${state.preview?btn('Print proposal','print','soft',q.id):`<a class="soft" href="/api/file/${t.id}/${q.id}">Download PDF</a>`}
    ${!state.agent&&q.decision==='Pending'&&q.expires>=clockDay()&&t.status==='Quote ready'?btn('Accept proposal','acceptPlan','primary',q.id)+btn('Decline','declinePlan','soft',q.id)+empty('Acceptance asks your advisor to proceed. Your booking requires separate confirmation.'):''}</article>`
}
const group=(name,body,open=false)=>`<details class="panel" ${open?'open':''}><summary>${name}</summary>${body}</details>`
const net=o=>Math.round(100*(o.price+o.fees+(o.transfer||0)-(o.credit||0)))/100
function history(t){
  const obs=t.observations
  if(!obs.length)return empty('Enter prices with matching dates, terms, travelers and inclusions under one reference.')
  return [...new Set(obs.map(o=>o.basis))].map(key=>{
    const series=obs.filter(o=>o.basis===key), last=series.at(-1)
    const low=series.reduce((a,b)=>a.total<=b.total?a:b)
    const prior=series.findLast(o=>o.time.slice(0,10)===String(Number(last.time.slice(0,4))-1)+last.time.slice(4,10))
    const prices=series.map(x=>Number(x.total))
    const high=Math.max(...prices)
    const chart=series.length<2?'':'<svg class="chart" role="img" aria-label="Recorded USD price history" viewBox="0 0 330 90"><polyline fill="none" stroke="#159783" stroke-width="3" points="'+prices.map((n,i)=>[6+318*i/(prices.length-1),80-68*(n-low.total)/Math.max(1,high-low.total)].join(',')).join(' ')+'"/></svg>'
    const savings=t.booking.watch===key&&t.booking.cancel>clockDay()?t.booking.paid-last.total-t.booking.penalty:0
    const stats=t.outlooks?.find(x=>x.basis===key),prediction=stats?.forecast
    const note=prediction?.reason||(!prediction?'Insufficient data':
      'Estimated '+cash(prediction.low)+'–'+cash(prediction.high)+' on '+prediction.date+
      ' · '+(prediction.method||'Historical model')+' · Average error '+cash(prediction.mae)+' over '+prediction.trials+' historical checks. No guarantee.')
    return `<h3>${esc(key)} · ${cash(last.total)}</h3><p>${stats?.recentLow?'30-day low '+cash(stats.recentLow)+' · ':''}${stats?.change!=null?'Last change '+(stats.change>0?'+':'')+cash(stats.change)+'<br>':''}Lowest recorded ${cash(low.total)} · ${date(low.time)}<br>Same day last year: ${prior?cash(prior.total):'No observation'} <br>Outlook: ${esc(note)}<br>${esc(last.terms)}</p>${chart}
      ${savings>0?empty('Potential savings after entered penalties: '+cash(savings)+'. Recheck eligibility before rebooking.'):''}
      ${series.map(o=>`<div class="line">${date(o.time)} · ${esc(o.source)} <b>${cash(o.total)}</b></div>`).join('')}`
  }).join('')
}
function offerDelta(t){
 const sorted=t.offers.filter(o=>!estimated(o).length&&(!o.valid||o.valid>=clockDay())).sort((a,b)=>net(a)-net(b))
 if(!sorted.length)return empty('Paste a supplier quote below. Planning estimates stay out of the lowest-offer ranking.')
 const first=sorted[0],delta=net(first)-Number(t.brief.budget)
 return `<div class="notice"><b>Lowest entered total · ${esc(first.supplier)} · ${cash(net(first))}</b>
 ${t.brief.budget?'<p>'+cash(Math.abs(delta))+(delta>0?' over budget':' within budget remaining')+'</p>':''}
 ${sorted.length>1?'<p>'+cash(net(sorted[1])-net(first))+' below the next offer. Check dates, inclusions and terms before recommending.</p>':''}</div>`
}
const costLabels={air:'Round-trip flights',stay:'Lodging',tax:'Taxes and fees',ground:'Transfers and rentals',food:'Meals',activities:'Activities',insurance:'Insurance',other:'Other expenses',credit:'Subtract credits'}
function packageSum(parts){
 return Object.keys(costLabels).reduce((sum,k)=>sum+(k==='credit'?-1:1)*Math.round(100*Number(parts[k]||0)),0)/100
}
function packageTool(t){
 return group('Build a package','<p id="autoHint">'+(state.preview?'Use whole-party USD totals.':'Select a flight and hotel in Live flights & hotels to autofill these fields.')+'</p>'+
 '<div id="allowanceSwitch" hidden><label class="check"><input type="checkbox" id="useAllowance">Include planning estimates</label><small>Per traveler, allow $65 for transfers, plus $65 for meals and $35 for activities per night. Reserve 15% for hotel fees only if taxes are unclear. Replace estimates with quotes or enter zero for included items.</small></div>'+
 (state.preview?'':btn('Use latest selection','replaceRates','soft'))+
 form('package',field('supplier','Package name','text','',true)+field('origin','Departure airport','text',t.brief.origin,true)+
 field('departure','Depart','date',t.brief.start,true)+field('returnDate','Return','date',t.brief.end,true)+
 '<input type="hidden" name="estimates" value="">'+
 Object.entries(costLabels).map(([k,v])=>field(k,v,'number').replace('</label>','<small>Optional / unknown</small></label>')).join('')+
 '<output class="wide notice" id="packageSum" aria-live="polite">Enter components to compare with the trip budget.</output>'+
 field('evidence','Source or quote ID','text','',true)+field('valid','Valid through','date')+
 area('benefits','Included services')+area('terms','Cancellation and change terms')+area('description','Comparison notes')+
 tick('verified','I reviewed the costs, estimates and terms'),'Save private package'),true)
}
function comparisonTable(t){
 if(!t.offers.length)return ''
 const ordered=t.offers.map((o,i)=>({...o,i})).sort((a,b)=>net(a)-net(b))
 return `<div class="comparisonTable" tabindex="0" role="region" aria-label="Supplier comparison"><table><thead><tr><th>Supplier</th><th>Trip total</th><th>Budget left</th><th>Airport</th><th>Depart</th><th>Valid through</th></tr></thead><tbody>`+
 ordered.map(o=>`<tr><td>${esc(o.supplier)}${estimated(o).length?' · estimate':''}</td><td>${cash(net(o))}</td><td>${t.brief.budget?cash(t.brief.budget-net(o)):'—'}</td><td>${esc(o.origin)}</td><td>${esc(o.departure)}</td><td>${esc(o.valid||'Check') }${o.valid&&o.valid<clockDay()?' · Expired':''}</td></tr>`).join('')+'</tbody></table></div>'
}
function estimated(o){
 return String(o.estimates||'').split(',').filter(k=>Object.hasOwn(costLabels,k))
}
function offerActions(o,t){
 const i=t.offers.indexOf(o)
 const expired=o.valid&&o.valid<clockDay()
 const parts=o.parts?group('Cost breakdown',Object.entries(costLabels).map(([k,v])=>`<div class="line">${esc(v)}${estimated(o).includes(k)?' (estimate)':''}<b>${cash(o.parts[k])}</b></div>`).join('')+'<p>Checked against '+esc(o.evidence)+'</p>'):''
 if(estimated(o).length)return '<p class="notice">Planning estimate · '+estimated(o).map(k=>costLabels[k]).join(', ')+'</p>'+parts+btn('Review estimates','reviewEstimates','soft',i)
 return parts+(expired?empty('Expired · Recheck before publishing.'):btn('Use in proposal','copyOffer','soft',i))+btn('Track price','trackOffer','soft',i)
}
function timelineList(trips){
 const dates=trips.flatMap(t=>[...deadlines(t),[t.brief.end,'Return']].filter(([d])=>d).map(([day,label])=>({day,label,t})))
 dates.sort((a,b)=>a.day.localeCompare(b.day))
 const section=(name,list)=>group(name+' · '+list.length,rows(list,({day,label,t})=>btn(esc(day+' · '+label+' · '+t.name),'trip','line',t.id),'No dates here.'),name==='Next 30 days')
 return panel('Schedule · UTC',section('Next 30 days',dates.filter(x=>x.day>=clockDay()&&x.day<=shifted(clockDay(),30)))+
 section('Later',dates.filter(x=>x.day>shifted(clockDay(),30)))+section('Earlier',dates.filter(x=>x.day<clockDay())))
}
function archive(trips){
 const records=trips.flatMap(t=>[...(t.researchHistory||[]),t.report].filter(r=>r?.checked).map(r=>({t,r})))
 records.sort((a,b)=>b.r.checked.localeCompare(a.r.checked))
 return panel('Research history','<input type="search" id="reportSearch" placeholder="Find a traveler, property, destination or supplier" aria-label="Search research history">'+
 rows(records,({t,r})=>`<div data-report>${group(esc(t.name+' · '+t.brief.destination)+' · '+date(r.checked),
 '<p>'+esc(r.summary)+'</p>'+(r.sources||[]).map(item=>'<p>'+esc(item.title)+' · '+esc(item.notes)+' '+source(item.source)+'</p>').join('')+btn('Open inquiry','trip','soft',t.id))}</div>`,'Reports appear after the first research check.'))
}
function insights(trips){
 const groups=new Map()
 for(const t of trips){
   const dest=t.brief.destination
   if(!groups.has(dest))groups.set(dest,{count:0,booked:0,offers:[],months:new Set()})
   const g=groups.get(dest)
   g.count++;if(['Booked','Traveling','Completed'].includes(t.status))g.booked++
   g.months.add(t.brief.start.slice(0,7))
   for(const o of t.offers)g.offers.push(net(o))
 }
 return panel('Agency trends',empty('Your own requests and supplier totals. Different party sizes and dates make these unsuitable as market prices.')+
 rows([...groups.entries()].sort((a,b)=>b[1].count-a[1].count),([dest,g])=>`<article><h3>${esc(dest)}</h3><p>${g.count} requests · ${g.booked} booked<br>Departure months · ${esc([...g.months].sort().join(', '))}</p>
 ${g.offers.length?'<b>'+cash(Math.min(...g.offers))+' – '+cash(Math.max(...g.offers))+'</b> across '+g.offers.length+' offers':'No supplier offers yet'}</article>`))
}
function makeItinerary(t){
 const b=t.brief,days=Math.min(31,1+(Date.parse(b.end)-Date.parse(b.start))/86400000)
 const stay=t.quotes?.find(q=>q.decision==='Accepted')?.option||t.choices[0]||b.destination
 return Array.from({length:days},(_,i)=>{
  if(i===0)return 'Arrival and check-in · '+stay+' | '+b.destination
  if(i===days-1)return 'Check out and return to '+b.origin+' | '+b.destination
  return (i%2?'Explore '+b.destination+' · Confirm activities with your advisor':'Open day for rest or an optional excursion')+' | '+b.destination
 }).join('\n')
}

function watchPanel(t){
 const w=t.rateWatch
 if(!w)return ''
 const paused=w.paused||['Declined','Canceled','Completed','Traveling'].includes(t.status)||w.criteria.start<=clockDay()||(t.status==='Booked'&&!(t.booking.cancel>clockDay()))
 return panel('Watching '+esc(w.criteria.scope),
  '<p>'+esc(w.terms)+'</p><strong>'+cash(w.last)+'</strong> · '+esc(paused?'Paused':w.status)+
  '<p>Drop threshold '+cash(w.drop)+' · Every '+esc(w.hours)+' hours'+(paused?'':' · Next check '+date(new Date(w.due*1000).toISOString()))+'</p>'+
  (w.original?'<p>Original '+cash(w.original)+'</p>':'')+
  btn(w.paused?'Resume checks':'Pause checks','pauseRate','soft',w.id)+btn('Stop automatic checks','stopRate','soft'))
}
function watchControls(s){
 if((s.air&&!s.air.rows?.length)||(s.stay&&!s.stay.rows?.length))return ''
 return group('Monitor selected rates',form('autoRate',
   select('hours','Hours between checks',state.demo?['6']:['6','12','24','48','72','168'],state.demo?'6':'24')+
   field('drop','Minimum drop in USD','number',50,true)+
   (state.demo?empty('Demo workspaces expire 12 hours after the session begins. Only checks scheduled before expiry can run.'):'')+
   empty('One watch per trip. Each check uses up to '+((s.air?1:0)+(s.stay?s.groups?.length||1:0))+' searches'+'. Rechecking stops at departure or a booked trip’s cancellation cutoff. This comparison cannot guarantee identical return flights, rooms or terms.')+
   tick('agree','Use my search quota and replace any previous watch'),'Start automatic checks'))
}


function searchPanel(t){
 if(state.preview)return ''
 const d=t.searchDefaults||{}, prev=t.searches?.[0]||{}, h=state.health||{}
 const controls=h.flights?form('market',
   select('scope','Search',['Flights + hotels','Flights','Hotels'],prev.scope)+
   field('origin','Departure airports','text',prev.origin||d.origin)+
   field('arrival','Arrival airports','text',prev.arrival||d.arrival)+
   field('area','City or hotel only','text',prev.area||d.area||t.brief.destination)+
   field('ages','Child ages or Adults only','text',prev.ages?.join(', ')||(prev.ages?'Adults only':t.brief.ages),true)+
   select('seating','Infants, if traveling',['Ask advisor','On lap','Own seat'],prev.seating||t.brief.seating)+
   select('offset','Shift both dates by days',['0','-1','1','-2','2','-3','3','-7','7'],String(prev.offset||0))+
   '<small class="wide">Use airport codes separated by commas. Confirm the proposed airports and hotel area before searching. One flight search and one hotel search per distinct room occupancy. Matching results are reused for 30 minutes. No names or contact details.</small>',
   'Check live rates'):empty('Live rates are off. Configure SerpApi on the server. You can still compare supplier offers below.')
 return watchPanel(t)+panel('Live rate search',
  travelDates(t.brief)+scheduleLine('Travelers',t.brief.party)+
  (h.flights&&t.areas?.length?'<div class="chips">'+t.areas.map((a,i)=>btn(esc(a.title),'scopeArea','soft',i)).join('')+'</div>':'')+controls+
  '<p role="status" class="marketStatus"></p><div class="marketResults">'+searchResults(t)+'</div>')
}
function searchResults(t){
 const history=t.searches||[]
 const last=history[0]
 if(!last)return ''
 const older=history.slice(1).map(s=>group(esc(s.start+' · '+(s.arrival||s.area)+' · '+(s.air?.checked||s.stay?.checked||'Unavailable').slice(0,16)),rateRows(s,false))).join('')
 return rateRows(last,true)+watchControls(last)+(older?group('Previous searches · '+(history.length-1),older):'')
}
function nextDay(r){
 return /^\d{4}-\d\d-\d\d/.test(r.land)&&r.land.slice(0,10)>r.depart.slice(0,10)
}
function rateTools(rows,air){
 if(!rows.length)return ''
 if(!air)return '<input type="search" aria-label="Filter hotels" placeholder="Find a hotel in these results" data-filter="hotel">'
 const airports=[...new Set(rows.map(r=>r.origin))]
 return '<div class="fareFilters"><select aria-label="Departure airport" data-filter="airport"><option value="">All airports</option>'+
 airports.map(x=>'<option>'+esc(x)+'</option>').join('')+'</select>'+
 '<label class="check"><input type="checkbox" data-filter="direct">Nonstop</label>'+
 '<label class="check"><input type="checkbox" data-filter="today">Arrives on departure day</label></div>'
}
function filterRates(input){
 const box=input.closest('.ratePane')
 const read=k=>box.querySelector('[data-filter='+k+']')
 const rows=trip().searches[0][box.dataset.type].rows
 const sort=read('order')?.value
 const list=box.querySelector('.rateList')
 const priority=r=>sort==='Duration'?r.minutes||Infinity:sort==='Stops'?r.stops:sort==='Rating'?-(r.rating||0):r.total
 const rank=el=>priority(rows[+el.querySelector('input').value])
 const sorted=[...list.querySelectorAll('.rateRow')].sort((a,b)=>rank(a)-rank(b)||a.querySelector('input').value-b.querySelector('input').value)
 for(const row of sorted)list.append(row)
 let first,visible=0
 for(const radio of list.querySelectorAll('input[type=radio]')){
   const r=rows[radio.value]
   const hide=!!((read('airport')?.value&&r.origin!==read('airport').value)||
     (read('direct')?.checked&&r.stops!==0)||(read('today')?.checked&&nextDay(r))||
     (read('hotel')&&!r.title.toLowerCase().includes(read('hotel').value.toLowerCase().trim())))
   radio.closest('label').hidden=hide
   if(hide)radio.checked=false
   else {first??=radio;visible++}
 }
 if(first&&!list.querySelector('input:checked[type=radio]'))first.checked=true
 box.querySelector('.noRates').hidden=!!visible
 updateRateTotal()
}
document.addEventListener('input',e=>{if(e.target.dataset.filter)filterRates(e.target)})


let rateChoice={}
const returnOptions=new WeakMap()
function returnPanel(s,leg){
 if(!leg)return ''
 if(!leg.returnRef)return empty('Return schedule unavailable for this result. Refresh rates or check the airline.')
 const saved=returnOptions.get(s)
 if(saved?.ref!==leg.returnRef)return btn('Check return flights · up to 1 search','returns','soft',leg.returnRef)
 const rows=saved.rows.map((r,i)=>{
   const change=r.origin!==leg.arrival||r.arrival!==leg.origin
   return `<label class="rateRow"><input type="radio" name="pickReturn" value="${i}" ${saved.index===i?'checked':''}><span><b>${esc(r.origin)} → ${esc(r.arrival)} · ${esc(r.title)}</b>
   ${scheduleLine('Return',r.depart)}${scheduleLine('Arrival',r.land)}${scheduleLine('Round trip',cash(r.total))}
   ${change?'<em>Different airport on return. Check ground transport.</em>':''}</span></label>`
 }).join('')
 return `<h3>Return · ${esc(travelDay(s.end))}</h3><small>Select one to update the round-trip fare. Price watches use the original outbound search.</small>${rows}`
}
function chosenReturn(s,leg){
 const saved=returnOptions.get(s)
 return leg?.returnRef&&saved?.ref===leg.returnRef?saved.rows[saved.index]:null
}

function rateRows(s,current){
 const head='<h3>'+esc(s.start)+' – '+esc(s.end)+'</h3><p>'+esc([s.origin&&s.origin+' → '+s.arrival,s.area,s.party+' travelers',s.ages.length?'Child ages '+s.ages.join(', '):'Adults only'].filter(Boolean).join(' · '))+'</p>'
 const split=s.groups?.length>1?'<p>'+s.groups.map((g,i)=>'Room '+(i+1)+' · '+g.adults+' adults'+(g.ages.length?' · ages '+g.ages.join(', '):'')).join('<br>')+'<br>Check simultaneous availability.</p>':''
 const sections=['air','stay'].map(key=>{
   const res=s[key],air=key==='air'
   if(!res)return ''
   const label='<h3>'+(air?'Round-trip airfare':'Full stay')+'</h3>'+(air?'<small>Local airport times · 24-hour clock</small>':scheduleLine('Check-in',travelDay(s.start))+scheduleLine('Check-out',travelDay(s.end)))
   if(res.error)return '<div>'+label+empty(esc(res.error))+'</div>'
   const i=res.insights||{}
   return '<div class="ratePane" data-type="'+key+'">'+label+'<small>Google '+(air?'Flights':'Hotels')+' via SerpApi · '+date(res.checked)+(res.cached?' · cached':'')+'</small>'+
   (i.low?'<p><b>Lowest observed route price</b> '+cash(i.low)+' on '+esc(i.day)+' · '+i.samples+' observations</p>':'')+
   (i.typical?'<p><b>Typical route range</b> '+i.typical.map(cash).join(' – ')+'</p>':'')+
   (current&&res.rows.length?'<select aria-label="Sort '+(air?'flights':'hotels')+'" data-filter="order"><option>Price</option>'+(air?'<option>Duration</option><option>Stops</option>':'<option>Rating</option>')+'</select>'+rateTools(res.rows,air):'')+'<div class="rateList">'+
   (res.rows.length?res.rows.map((r,index)=>{
     const title=air?r.origin+' → '+r.arrival+' · '+r.title:r.title
     const note=air?outboundSchedule(r,s.end):
       scheduleLine('Taxes',r.taxes?'Reported taxes and fees included':'Check taxes and fees')+
       (r.rating?scheduleLine('Guest rating',Number(r.rating).toFixed(1)+' / 5'):'')
     const thumb=!air&&state.settings.propertyPhotos&&r.photos?.length?hotelImage(r,r.photos[0]):''
     const content=thumb+'<span><b>'+(s.suggestion?.[key]===index?'★ ':'')+esc(title)+'</b>'+note+'</span><strong>'+cash(r.total)+'</strong>'
     return current?'<label class="rateRow"><input type="radio" name="pick'+key+'" value="'+index+'" '+(index===(rateChoice.id===active&&rateChoice.stamp===marketStamp(s)?rateChoice[key]??0:s.suggestion?.[key]??0)?'checked':'')+'>'+content+'</label>':'<div class="rateRow">'+content+'</div>'
   }).join(''):empty('No matching totals returned. Check the area, dates or party.'))+'</div><p class="noRates" hidden>No matches. Try changing the filters.</p>'+(current&&air&&res.rows.length?'<div id="returnTimes"></div>':'')+'</div>'
 }).join('')
 const both=s.air?.rows?.length&&s.stay?.rows?.length
 return head+split+(s.seating?empty('Infant seating · '+esc(s.seating)):'')+(s.suggestion?empty('★ Suggested pair based on budget, stops, duration and arrival day. '+(s.suggestion.matched?'Requested hotel.':'Different hotel. Confirm the fit.')):'')+'<div class="rateColumns">'+sections+'</div>'+empty('Indicative USD rates. Recheck party pricing, return flight, baggage, room capacity and mandatory fees. Fares count ages 12+ as adults. No seats or rooms held.')+
  (current&&both?'<div class="rateDock"><div id="rateTotal" aria-live="polite"></div>'+btn('Draft package from selection','combineRates','primary')+'</div>':'')
}
function ratePick(){
 const s=trip()?.searches?.[0]
 const air=s?.air?.rows?.[$('[name=pickair]:checked')?.value]
 const stay=s?.stay?.rows?.[$('[name=pickstay]:checked')?.value]
 if(air&&stay){
   const home=chosenReturn(s,air)
   return {s,air:home?{...air,total:home.total}:air,stay,home}
 }
}
function updateRateTotal(){
 if($('.marketResults'))rateChoice={id:active,stamp:marketStamp(trip()?.searches?.[0]),air:Number($('[name=pickair]:checked')?.value||0),stay:Number($('[name=pickstay]:checked')?.value||0)}
 const leg=trip()?.searches?.[0]?.air?.rows?.[$('[name=pickair]:checked')?.value]
 const box=$('#returnTimes')
 if(box&&box.dataset.ref!==(leg?.returnRef||'-')){
   box.dataset.ref=leg?.returnRef||'-'
   box.innerHTML=returnPanel(trip().searches[0],leg)
 }
 if(box){
   const home=chosenReturn(trip().searches[0],leg)
   const line=$('[name=pickair]:checked')?.closest('.rateRow').querySelector('[data-home]')
   for(const row of document.querySelectorAll('[data-home]'))row.textContent=row.dataset.home
   if(home&&line)line.textContent=travelDay(home.depart.slice(0,10),false)+' · '+home.depart.slice(11,16)+' → '+(nextDay(home)?travelDay(home.land.slice(0,10),false)+' ':'')+home.land.slice(11,16)
 }
 const pick=ratePick()
 const draftButton=$('[data-act=combineRates]')
 if(draftButton)draftButton.disabled=!pick||nextDay(pick.air)
 const check=$('[data-op=autoRate] button.primary')
 if(check)check.disabled=!!(pick&&nextDay(pick.air))||['air','stay'].some(k=>$('[name=pick'+k+']')&&!$('[name=pick'+k+']:checked'))
 if(!pick){
   if($('#rateTotal'))$('#rateTotal').textContent='Select both a flight and a stay to compare costs.'
   return
 }
 const total=pick.air.total+pick.stay.total,b=Number(trip().brief.budget)
 $('#rateTotal').textContent=(pick.home?'Selected round trip + stay ':'Flights + stay ')+cash(total)+(b?' · '+cash(Math.abs(b-total))+(total>b?' over budget':' left for all other expenses'):'')+'. Excludes extras.'+(nextDay(pick.air)?' Arrival is after check-in day. Verify the first night.':'')
}
// Private planning allowances use the same assumptions as destinations.breakdown.
// Keep them separate from provider totals, even when the advisor keeps the defaults.
function allowances(s,stay){
 const nights=Math.round((Date.parse(s.end)-Date.parse(s.start))/86400000)
 if(!Number.isInteger(nights)||nights<1||nights>21||s.party<1||s.party>6)return {}
 return {food:65*s.party*nights,ground:65*s.party,activities:35*s.party*nights,
   ...(!stay.taxes?{tax:Math.round(stay.total*15)/100}:{})}
}
function packageTotals(f){
 const values=Object.fromEntries(new FormData(f))
 const estimates=Object.keys(costLabels).filter(k=>f.elements[k].dataset.kind==='estimate'&&values[k]!=='')
 const subtotal=packageSum(values),budget=Number(trip().brief.budget)
 const reserve=packageSum(Object.fromEntries(estimates.map(k=>[k,values[k]])))
 f.elements.estimates.value=estimates.join(',')
 $('#packageSum').textContent=(estimates.length?'Planning total ':'Entered total ')+cash(subtotal)+
    (budget?' · '+cash(Math.abs(budget-subtotal))+(subtotal>budget?' over budget':' remaining'):'')+
    (estimates.length?'\nIncludes '+cash(reserve)+' in estimated allowances.':'')+
    '\nBlank costs are excluded.'
 for(const k of Object.keys(costLabels)){
   const input=f.elements[k]
   const kind=input.dataset.kind
   input.closest('label').querySelector('small').textContent=({estimate:'Estimate',rate:'Search result',included:'Included in lodging',manual:'Entered manually'})[kind]||'Optional / unknown'
 }
}
function setAllowanceMode(f,on){
 for(const k of ['ground','food','activities','tax']){
   const el=f.elements[k]
   if(el.dataset.kind==='estimate'&&!on){el.value='';el.dataset.kind=''}
   if(on&&el.dataset.kind!=='manual'&&el.dataset.kind!=='included'&&el.dataset.default){
     el.value=el.dataset.default;el.dataset.kind='estimate'
   }
 }
 f.elements.verified.checked=false
 packageTotals(f)
}
function preparePackage(explicit=false){
 const pick=ratePick(), f=$('[data-op=package]')
 if(!pick||!f)return
 const {s,air,stay,home}=pick
 const key=JSON.stringify([s.start,s.end,air,stay,home,s.air.checked,s.stay.checked])
 if(f.dataset.source===key&&!explicit)return
 if(f.dataset.edited){
    if(!explicit){$('#autoHint').textContent='Your edits are preserved. Use the latest selection to replace this draft.';return}
    if(!confirm('Replace this edited draft with the selected flight and hotel?'))return
 }
 f.reset()
 f.dataset.source=key
 delete f.dataset.edited
 const estimates=allowances(s,stay)
 const taxes=stay.taxes?'Reported taxes included in lodging':'Check hotel taxes and mandatory fees'
 const overnight=nextDay(air)?'Arrival after check-in day. Confirm the first night.':''
 const titleMatch=trip().choices.some(v=>v.toLowerCase()===stay.title.toLowerCase())
 const mismatch=titleMatch?'':'Selected hotel differs from the requested options. Confirm the property.'
 const values={origin:air.origin,departure:s.start,returnDate:s.end,air:air.total,stay:stay.total,
    supplier:stay.title,evidence:'Google Flights '+s.air.checked+' / Google Hotels '+s.stay.checked+' via SerpApi',
    description:[air.title,air.origin+' to '+air.arrival,air.depart,s.party+' travelers',taxes,overnight,mismatch,home?'Return '+home.title+' · '+home.origin+' '+home.depart+' → '+home.arrival+' '+home.land:'Verify return flight and extras'].filter(Boolean).join(' · ')}
 for(const k of Object.keys(costLabels)){
   const el=f.elements[k]
   el.dataset.kind=['air','stay'].includes(k)?'rate':k==='tax'&&stay.taxes?'included':''
   el.dataset.default=estimates[k]??''
 }
 Object.entries(values).forEach(([k,v])=>f.elements[k].value=v)
 const included=f.elements.tax
 included.placeholder=stay.taxes?'Already in stay total':'Enter if known'
 $('#autoHint').textContent=[taxes,overnight,mismatch,'Confirm baggage, meal plan, refunds and expiry.'].filter(Boolean).join(' ')
 $('#allowanceSwitch').hidden=!Object.keys(estimates).length
 $('#useAllowance').checked=true
 setAllowanceMode(f,true)
 const supplier=$('[data-op=offer]')
 if(supplier&&!supplier.dataset.edited){
    supplier.elements.origin.value=air.origin
    supplier.elements.departure.value=s.start
 }
 f.closest('details').open=true
}
function combineRates(){
 if(!ratePick())return
 switchDesk('Packages',true)
}
function parseOffer(text){
 const pick=re=>text.match(re)?.[1]?.trim()||''
 const money=label=>pick(new RegExp('^(?:'+label+')\\s*[:=-]?\\s*(?:USD\\s*)?\\$?([\\d,]+(?:\\.\\d{1,2})?)(?=\\s|$)','im')).replaceAll(',','')
 const total=money('grand total|package total|total price|all-in total|total')
 const data={
   supplier:pick(/^(?:supplier|company|provider|vendor)\s*[:=-]\s*(.+)$/im),
   price:total||money('base price|base|fare|price'),
   fees:total?'':money('fees|taxes|taxes and fees'),
   transfer:total?'':money('transfer|transfers|ground transport'),
   credit:total?'':money('credits?|discount'),
   origin:pick(/^(?:origin|from|airport|departing from)\s*[:=-]\s*([a-z]{3})\b/im).toUpperCase(),
   departure:pick(/^(?:depart(?:ure)?(?: date)?|check.in|start)\s*[:=-]\s*(\d{4}-\d\d-\d\d)/im),
   benefits:pick(/^(?:benefits|includes|included services)\s*[:=-]\s*(.+)$/im),
   loyalty:pick(/^(?:rewards|loyalty)\s*[:=-]\s*(.+)$/im),
   terms:pick(/^((?:refund|cancel|terms).*)$/im),
   description:((total?'Imported total used once. Check inclusions before saving.\n':'')+text).slice(0,1500)
 }
 return data
}

document.addEventListener('change',event=>{
 if(event.target.id==='useAllowance'){
   const f=$('[data-op=package]')
   f.dataset.edited='1'
   setAllowanceMode(f,event.target.checked)
 }
 if(event.target.id==='deskJump')switchDesk(event.target.value)
 if(event.target.name==='pickReturn'){
   const saved=returnOptions.get(trip().searches[0])
   if(saved)saved.index=Number(event.target.value)
   updateRateTotal()
 }
 if(['pickair','pickstay'].includes(event.target.name))updateRateTotal()
})


function advisor(t){
  const b=t.booking
  const people=t.people||[]
  const allocated=people.reduce((sum,x)=>sum+Number(x.cost),0)
  const pending=people.reduce((sum,x)=>sum+Number(x.cost)-Number(x.settled),0)
  const research=group('Private research · '+esc(t.research),
    btn('Refresh','refresh','soft')+btn('Restart','restart','soft')+btn('Stop','stop','soft')+
    `<p class="researchSummary">${esc(t.report.summary)}</p>`+(t.report.weather?'<p>'+esc(t.report.weather)+'</p><small>Adapted from <a href="https://api.met.no/weatherapi/locationforecast/2.0/documentation" target="_blank" rel="noopener">MET Norway</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></small>':'')+researchCards(t),true)
  const contact=t.brief.contact?`<p class="notice">Pricing by ${esc(t.brief.contact.toLowerCase())} · ${esc(t.brief.contact==='Phone'?t.phone:t.email)}</p>`:''
  const suggestions=recommendation(t)
  const comparison=routeCosts(t)+costCards(t)
  const packages=
    packageTool(t)+group('Compare supplier offers',offerDelta(t)+(state.preview?'':form('supplierExtract','<label class="wide">Supplier quote · PDF, PNG, JPEG, email or text<input type="file" name="file" required accept=".pdf,.eml,.png,.jpg,.jpeg,.txt"></label><small class="wide">Remove names, payment data and identifiers first. Review the extracted text before saving.</small>','Read supplier quote'))+comparisonTable(t)+btn('Review captured text','pasteOffer','soft')+rows([...t.offers].sort((a,b)=>net(a)-net(b)),o=>`<article><h3>${esc(o.supplier)} · ${cash(net(o))}</h3><p>${esc(o.description)} · Fees ${cash(o.fees)}<br>${esc(o.departure)} · ${esc(o.origin)} · Ground ${cash(o.transfer||0)} · Credit ${cash(o.credit||0)} ${esc(o.loyalty)}<br>${esc(o.benefits)}<br>${esc(o.terms)}</p>${offerActions(o,t)}</article>`)+
      form('offer','<label>Supplier<input name="supplier" required list="companies"><datalist id="companies">'+state.suppliers.map(o=>`<option value="${esc(o.title)}"></option>`).join('')+'</datalist></label>'+
      field('price','Base or inclusive total USD','number','',true)+field('fees','Fees USD','number')+field('benefits','Benefits')+field('origin','Airport','text',t.brief.origin)+field('departure','Departure date','date',t.brief.start)+
      field('transfer','Ground transport USD','number')+field('credit','Confirmed reward credit USD','number')+field('loyalty','Rewards used')+area('description','Components and dates')+area('terms','Refunds and cancellation'),'Record offer'),true)
  const historyPane=group('Price history & rebooking',history(t)+form('observe',field('basis','Comparable reference','text',b.watch,true)+field('source','Source','text','',true)+area('terms','Dates, occupancy, room, fees and terms (leave blank to reuse)')+field('total','All-in USD','number','',true),'Log price'))
  const accepted=t.quotes.find(q=>q.decision==='Accepted')
  const booking=group('Manage reservation',(accepted?'<p class="notice"><b>Accepted proposal</b> · '+esc(accepted.option)+' · '+cash(accepted.total)+'<br>Confirm the final cost and booking reference with the supplier.</p>':'')+insertTemplates('Itinerary')+(state.preview?'':form('extract','<label>Selected confirmation (.eml, PDF, PNG, JPEG or text)<input type="file" name="file" accept=".eml,.pdf,.txt,.png,.jpg,.jpeg" required></label>','Extract for review'))+form('booking',btn('Draft daily itinerary','outline','soft')+select('status','Status',['Researching','Booked','Traveling','Completed','Canceled'],t.status)+
      field('confirmation','Supplier confirmation','text',b.confirmation)+area('itinerary','One day per line · activity | map location',b.itinerary)+field('deadline','Final payment date','date',b.deadline)+
      field('balance','Client balance USD','number',b.balance)+field('cancel','Cancellation cutoff','date',b.cancel)+field('refund','Refund deadline','date',b.refund)+field('paid','Original total USD','number',b.paid)+
      field('payment','Approved payment link','url',b.payment)+field('alternative','Alternative reference','text',b.alternative)+
      field('frequency','Hours between checks (1–168)','number',b.frequency||24)+field('threshold','Minimum drop USD','number',b.threshold)+
      field('watch','Feed reference','text',b.watch)+field('target','Target price','number',b.target)+field('penalty','Rebooking penalties USD','number',b.penalty)+
      area('group','Travelers and individual expenses · private',b.group)+area('notes','Agent notes',b.notes),'Update reservation'))+
    group('Group travelers · '+people.length+' of '+esc(t.brief.party),
      `<p>${cash(allocated)} allocated · ${cash(pending)} outstanding</p>`+
      people.map((x,i)=>`<div class="line">${esc(x.label)} · ${cash(x.cost)} · ${cash(x.cost-x.settled)} due ${btn('Remove','removeMember','soft',i)}</div>`).join('')+
      form('member',field('label','Nickname or initials','text','',true)+field('cost','Assigned expenses USD','number',0,true)+field('settled','Already paid USD','number',0,true),'Add traveler'))
  const tasks=group('Timeline & follow-ups',t.timeline.map(x=>`<p>${date(x.time)} · ${esc(x.event)}</p>`).join('')+(t.tasks||[]).map((x,i)=>btn(esc((x.done?'✓ ':'○ ')+x.title+' · '+x.date),'toggleTask','line',i)).join('')+form('task',field('title','Task','text','',true)+field('date','Due','date','',true),'Schedule follow-up')+(canManage()?btn('Erase inquiry','erase','soft'):''))
  return {research,contact,suggestions,comparison,packages,history:historyPane,booking,tasks}
}
let deskTrip='',deskPage='Brief'
function switchDesk(key,explicit=false){
 const target=document.getElementById('desk-'+key)
 if(!target)return
 deskPage=key
 for(const pane of document.querySelectorAll('.deskPane'))pane.hidden=pane!==target
 for(const tab of document.querySelectorAll('.deskNav button')){
   tab.setAttribute('aria-pressed',String(tab.dataset.value===key))
 }
 if(key==='Packages')preparePackage(explicit)
 if(key==='Booking')target.querySelector('details').open=true
 if(key==='Tracking')target.querySelector('details:last-of-type').open=true
 $('#deskStart').scrollIntoView({block:'start'})
 $('#deskJump').value=key
 $('.deskNav [aria-pressed=true]').scrollIntoView({block:'nearest',inline:'nearest'})
}
function researchCards(t){
 const requested=[],nearby=[],other=[],guides=[],activities=[]
 const dest=t.brief.destination.toLowerCase().replace(/^the /,'')
 for(const r of t.report.sources||[]){
   const list=r.attraction?activities:t.choices.includes(r.title)?requested:!r.destination?guides:
      [r.area,r.destination].some(v=>v?.toLowerCase()===dest)?nearby:other
   list.push(r)
 }
 function cards(items){
   return '<div class="sourceGrid">'+items.map(r=>`<article><small>${esc([r.area,r.destination].filter(Boolean).join(' · '))}</small>
   <h3>${esc(r.title)}</h3><p>${esc(r.notes)}</p><small>${source(r.source)} · ${date(r.checked)}</small></article>`).join('')+'</div>'
 }
 return (requested.length?'<h3>Requested by the traveler</h3>'+cards(requested):'')+
   (nearby.length?'<h3>More in '+esc(t.brief.destination)+'</h3>'+cards(nearby):'')+
   (activities.length?'<h3>Attractions to check</h3>'+cards(activities):'')+
   (guides.length?group('Travel guides & references',cards(guides)):'')+
   (other.length?group('Other destinations · '+other.length,cards(other)):'')
}
function advisorStep(t){
 const pending=t.quotes.find(q=>q.decision==='Pending'&&q.expires>=clockDay())
 const accepted=t.quotes.find(q=>q.decision==='Accepted')
 if(t.status==='Accepted')return ['Booking','Record reservation','The traveler accepted '+(accepted?.option||'the proposal')+'. Confirm with the supplier before marking it booked.']
 if(['Booked','Traveling'].includes(t.status))return ['Tracking','Review deadlines','Check payment, cancellation and refund deadlines.']
 if(['Completed','Canceled'].includes(t.status))return ['Tracking','Review timeline','Review outstanding follow-ups.']
 if(pending&&t.status==='Quote ready')return ['Quotes','View proposal','Waiting for a decision by '+travelDay(pending.expires)+'. Share pricing by '+(t.brief.contact||'phone or email').toLowerCase()+'.']
 if(t.status==='Declined'||t.status==='Quote ready')return ['Quotes','Review feedback','Check with the traveler before preparing another option.']
 if(t.offers.length)return ['Packages','Compare offers','Review costs and terms before using an offer in a proposal.']
 if(t.searches?.[0]?.air?.rows?.length&&t.searches[0].stay?.rows?.length)return ['Rates','Review available rates','Select a flight and stay to draft the package.']
 if(!t.brief.start||!t.brief.end||t.brief.group==='yes')return ['Quotes','Contact traveler','Confirm dates and room needs before requesting supplier rates.']
 if(!state.preview&&state.health?.flights&&!['Cruise','Adventure'].includes(t.brief.style))return ['Rates','Check flight and hotel options','Confirm airports, dates and occupancy before searching.']
 return ['Packages','Enter supplier offer','Compare a supplier quote with the traveler’s preferences.']
}
function handoff(t){
 const [key,label,detail]=advisorStep(t)
 return `<section class="nextAction"><div><b>Next step</b><p>${esc(detail)}</p></div>${btn(label,'nextStep','primary',key)}</section>`
}
function tripFacts(t){
 const b=t.brief,p=partyState(b)
 const row=(label,value)=>value?scheduleLine(label,value):''
 const party=[p.adults+(p.adults===1?' adult':' adults'),p.kids?p.kids+(p.kids===1?' child':' children')+' (ages '+p.ages.join(', ')+')':'',b.style==='Cruise'?'':p.rooms+(p.rooms===1?' room':' rooms')].filter(Boolean).join(' · ')
 const budget=+b.budget?cash(b.budget)+(b.strict==='Strict'?' · strict':b.margin?' · up to '+cash(b.margin)+' extra':''):'Open'
 return '<div class="tripFacts">'+row('From',b.origin)+row('Destination',b.destination)+travelDates(b)+row('Timing',b.flexibility||b.dateMode)+
   row('Travelers',party)+row('Group',b.group)+row('Infant seat',b.seating)+row('Budget',budget)+
   row('Trip type',[b.style,b.purpose].filter(x=>x&&x!=='Open').join(' · '))+row('Priority',b.priority)+
   row('Main goal',b.event||b.objective)+row('Experiences',b.interests)+row('Avoid',b.avoid)+
   row('Travel needs',[b.domestic?'Domestic only':'',b.accessible?'Accessible route':'',b.shortFlight?'Short flights':'',b.minTemp?'Minimum '+b.minTemp+'°F':'',b.dry?'Low rainfall':'',b.lowHumidity?'Low humidity':''].filter(Boolean).join(' · '))+
   row('Room planning',b.advisorRooms?'Confirm split with traveler':'')+
   row('Budget basis',b.budgetBasis==='Per person'?'Converted from per-person budget':'')+
   row('Must-haves',b.required)+row('Preferences',b.preferences)+row('Add-ons',b.extras)+row('Rewards',b.loyalty)+row('Inspiration',b.link)+
   row('Contact',b.contact)+row('Call',t.slot&&date(t.slot))+row('Check',t.discoveryNote)+'</div>'+
   (t.areas||[]).map(a=>`<article class="areaBrief"><strong>${esc(a.title)}</strong><p>${esc(a.notes)}</p>
   ${row('Airport',a.airport)+row('Season',a.seasonal)+row('Check',a.checks.join(' · '))+row('Research leads',a.evidence.join(' · '))}
   ${a.schedule?source(a.schedule):''}</article>`).join('')
}
function desk(t,brief,proposals,messages,files){
 const a=advisor(t),b=t.brief
 const panes={Brief:handoff(t)+brief+'<div>'+planOverview(t)+a.contact+a.suggestions+'</div>',Research:a.research+a.comparison,
   ...(!state.preview?{Rates:searchPanel(t)}:{}),Packages:a.packages,
   Quotes:proposals+messages,Booking:a.booking+files,Tracking:a.history+a.tasks}
 if(deskTrip!==t.id||!panes[deskPage]){deskTrip=t.id;deskPage='Brief'}
 const labels={Brief:'Trip brief',Research:'Trip research',Rates:'Live flights & hotels',Packages:'Packages',Quotes:'Proposals & messages',Booking:'Reservation',Tracking:'Tracking & tasks'}
 return `<div id="deskStart"></div><div class="deskBar"><div class="deskHeading">${btn('← Inquiries','back','soft')}
 <div><strong>${esc(t.name)} · ${esc(b.destination)}</strong><small>${esc(b.origin)} · ${esc(b.start)} – ${esc(b.end)} · ${esc(b.party)} travelers</small></div>
 <div class="deskBudget"><strong>${b.budget?cash(b.budget):'Open budget'}</strong><small>${esc(t.status)}</small></div></div>
 <select aria-label="Inquiry tool" id="deskJump">${Object.keys(panes).map(k=>`<option value="${k}" ${k===deskPage?'selected':''}>${labels[k]}</option>`).join('')}</select>
 <div class="deskNav" role="group" aria-label="Inquiry tools">${Object.keys(panes).map(k=>`<button type="button" data-act="desk" data-value="${k}" aria-controls="desk-${k}" aria-pressed="${k===deskPage}">${labels[k]}</button>`).join('')}</div></div>
 ${Object.entries(panes).map(([k,html])=>`<section class="deskPane" aria-label="${labels[k]}" id="desk-${k}" ${k===deskPage?'':'hidden'}>${html}</section>`).join('')}`
}


function tripView(t){
 const assignment=state.owner?form('assign',select('address','Assigned advisor',['Owner',...state.team.filter(m=>m.active||m.email===t.assigned).map(m=>m.email)],t.assigned),'Assign'):''
 const brief=panel('Trip brief',`<b>Requested options</b><ul>${t.choices.map(choice=>'<li>'+esc(choice)+'</li>').join('')}</ul>`+tripFacts(t)+
    (state.agent?'<div class="tripFacts">'+scheduleLine('Email',t.email)+(t.phone?scheduleLine('Phone',t.phone):'')+(t.referral?scheduleLine('Referral',t.referral):'')+'</div>':'')+assignment)
 const proposals=panel('Proposals',rows([...t.quotes].reverse(),q=>quoteCard(t,q),'Waiting for a verified quote.')+(state.agent?insertTemplates('Proposal')+'<p class="notice" hidden id="proposalHint"></p>'+form('quote',select('option','Vacation option',t.choices)+field('total','Private total USD · advisor only','number','',true)+field('expires','Valid through','date','',true)+area('details','Traveler summary · no pricing','',true),'Publish proposal'):''))
 const messages=panel('Messages',rows(t.messages,m=>`<p><b>${esc(m.sender)}</b> · ${date(m.time)}<br>${esc(m.text)}</p>`) +insertTemplates('Message')+(state.agent?btn('Draft follow-up','writeDraft','soft')+btn('Save draft','saveDraft','soft'):'')+form('message',area('text','Message',state.agent?t.draft||'':'',true),'Send message')+btn('Refresh','refresh','soft'))
 const files=panel('Itinerary & files',itinerary(t)+`<p>${esc(t.booking.confirmation)}</p>${t.booking.deadline?(state.agent?'Balance '+cash(t.booking.balance)+' due ':'Payment due ')+esc(t.booking.deadline):''}
      ${t.documents.map(d=>`<a class="soft" href="/api/file/${t.id}/${d.id}">${esc(d.name)}</a>`).join('')}
      ${state.agent&&state.settings.uploads?btn('Share document','document','soft'):''}`)
 if(state.agent)return desk(t,brief,proposals,messages,files)
 return btn('← Back to list','back','soft')+`<h2>${esc(t.name)} · ${esc(t.status)}</h2>
 <div class="columns"><div>${brief}${btn('Reuse these details','reuse','soft')}</div><div>
 ${proposals}${messages}${files}
 ${!state.agent&&state.settings.reviews&&t.status==='Completed'?panel('Your review',form('review',area('review','Public testimonial · no personal details',t.review,true),'Submit for approval')):''}
    </div></div>`
}


function rememberForm(){
  const form=$('[data-op="options"]')
  if(form){
    const before=draft.brief
    const data=Object.fromEntries(new FormData(form))
    for(const [k] of areaFilters)data[k]=form.elements[k].checked?'yes':''
    if(before.budgetBasis==='Per person'&&before.unitBudget&&data.budget!==before.budget){
      before.budgetBasis='Whole trip';delete before.unitBudget
    }else if(before.budgetBasis==='Per person'&&before.unitBudget&&draft.partyKnown&&+data.party!==+before.party){
      data.budget=String(Math.round(+data.party*+before.unitBudget*100)/100)
      form.elements.budget.value=data.budget
    }
    if(!draft.partyKnown&&!before.party&&!+data.kids){delete data.party;delete data.ages}
    Object.assign(before,data)
    const b=draft.brief,summary=form.querySelectorAll('.tripFold > summary'),p=partyState(b)
    summary[0].textContent=(b.origin||'From')+' → '+(b.destination||'Where to?')+' · '+(b.dateMode==='Undecided'?'Dates open':b.dateMode==='Choose a month'?b.month||'Month':b.start?b.start+' – '+(b.end||'?'):'Choose dates')
    summary[1].textContent=p.adults+' adults · '+p.kids+' children · '+(draft.roomsChosen?p.rooms+' rooms':'Advisor arranges rooms')
    summary[2].textContent='Trip style & budget'+(b.budget?' · '+cash(+b.budget):'')
  }
  save()
}
function reviseRequest(text,b,local){
 const n=v=>({one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,a:1,an:1}[v?.toLowerCase()]||Number(v))
 const rooms=text.match(/\b(\d+|one|two|three|four|five|six|seven|eight|nine) rooms?\b/i)
 if(rooms)local.rooms=String(n(rooms[1]))
 const infants=text.match(/\b(\d+|one|two|three|an?|our) (?:infants?|bab(?:y|ies))\b/i)
 if(infants){
   const number=n(infants[1])||1
   const kids=text.match(/\b(\d+|one|two|three|four) (?:kids?|children|child)\b/i)
   const adults=text.match(/\b(\d+|one|two|three|four) adults?\b/i)
   const old=partyState(b)
   const count=(kids?n(kids[1]):adults?0:old.kids)+number
   local.kids=String(count)
   local.party=String((adults?n(adults[1]):old.adults)+count)
   if(!local.ages||local.ages==='Adults only')local.ages=adults?'':old.ages.join(', ')
   const months=text.match(/(\d+) months? old/i)
   if(months&&+months[1]<24&&number===1)local.ages=[local.ages,String(Math.floor(+months[1]/12))].filter(Boolean).join(', ')
 }
 if(/on (?:my |our |a )?lap|lap infant/i.test(text))local.seating='On lap'
 if(/own seat|infant in (?:a )?seat/i.test(text))local.seating='Own seat'
 if(/\b(no kids|no children|just (?:the )?adults)\b/i.test(text)){
   Object.assign(local,{ages:'Adults only',kids:'0',party:String(partyState(b).adults)})
 }
 if(/flexible budget|budget is flexible/i.test(text))local.strict='Flexible'
 const requirements=new Set((b.required||'').split(', ').filter(Boolean))
 for(const value of musts){
   const key=value==='Nonstop'?'non[- ]?stop':value==='Water park'?'water[- ]?park':value.replace(' ','[- ]')
   const clause=text.split(/[.;,]|\bbut\b/i).find(part=>new RegExp(key,'i').test(part))
   if(!clause)continue
   if(value==='All inclusive')local.preferInclusive=false
   if(/no longer|optional|remove|don['’]t need|not required|not a must|without|do not need|\b(?:no|not|skip|avoid)\b/i.test(clause))requirements.delete(value)
   else if(value==='Water park'&&!/\b(must|required?|need|essential|only|have to)\b/i.test(clause))continue
   else if(/prefer|ideally|if possible|nice to have|love|would like|hope for/i.test(clause)){
     requirements.delete(value)
     if(value==='All inclusive')local.preferInclusive=true
   }
   else if(/must|require|need|only|have to|want/i.test(clause)||/\b(?:want|need|require|must)\b/i.test(text)){
     requirements.add(value)
     if(value==='Family friendly')requirements.delete('Adults only')
     if(value==='Adults only')requirements.delete('Family friendly')
   }
 }
 if(+(local.kids??b.kids)>0)requirements.delete('Adults only')
 local.required=[...requirements].join(', ')
 if(b.destination==='Palm Beach'&&/^(florida|aruba)[.! ]*$/i.test(text))local.destination=/aruba/i.test(text)?'Aruba':'Palm Beach, Florida'
 return local
}

function startsNewTrip(text,b){
 if(/\b(new trip|start over|different trip)\b/i.test(text))return true
 if(!b.destination||!parseTrip(text).start||!/\bfrom\b/i.test(text)||!/\b(?:adults?|family|honeymoon)\b/i.test(text))return false
 const next=clarified(text,{},{}).destination
 return !!next&&next.toLowerCase()!==b.destination.toLowerCase()
}
// Process explicit corrections before deciding which single question comes next.
function nextQuestion(b){
 if(b.conflict)return ['conflict',b.conflict]
 if(b.event==='?')return ['event','Which team or event do you want to see?']
 if(b.destination==='Palm Beach')return ['destination','Which Palm Beach do you mean, Aruba or Florida?']
 if(!b.destination&&!b.event)return ['destination','Where would you like to go, or what would you love to do?']
 const open=/^(anywhere|open|flexible|somewhere warm)$/i.test(b.destination)
 if(!b.start&&b.dateMode!=='Undecided'&&!b.month)return ['when','When would you like to travel? A month is fine.']
 if(open&&!b.budget&&!b.openBudget&&!b.event)return ['budget','What’s your approximate budget for the whole trip? You can say “open.”']
 if(!b.party||b.confirmParty)return ['party','How many adults and children are traveling?']
 if(+b.kids>(b.ages?.match(/\d+/g)||[]).length)return ['ages','How old will the children be when you travel?']
 if(!b.ages)return ['ages','Are all travelers adults, or are there children coming along?']
 if(!b.origin)return ['origin','Where will you be leaving from?']
 if(b.start&&!b.end&&b.dateMode!=='Undecided')return ['duration','How many nights would you like to stay?']
 return ['ready','Ready to explore. You can change anything before sending your request.']
}
function refine(text,b,local,step){
 const q=text.toLowerCase().trim().replace(/[.!?]+$/,'')
 const anywhere=/somewhere|anywhere|open to ideas|surprise me|no destination/
 const asName=s=>s.trim().replace(/\b\w/g,x=>x.toUpperCase())
 if(/^(egypt|egpyt)$/i.test(q)||/\b(?:to|visit|in) (?:egypt|egpyt)\b/.test(q))local.destination='Egypt'
 if(/\b(?:anywhere|somewhere) (?:warm|hot|sunny|tropical)/.test(q))local.destination='Anywhere'
 if(step==='origin'&&/^[a-z.' -]{2,55}(?:, [a-z ]+)?$/i.test(q)&&!/(?:travel|want|trip|change|from|skip|instead|adults?|kids?|budget|hotel|days|nights|weeks|avoid|no |actually)/.test(q)&&!local.start){
   local.origin=q.length===3?q.toUpperCase():asName(q)
   delete local.destination
 }
 if(step==='destination'&&!b.destination&&!local.destination&&!local.start&&!local.origin&&/^[a-z'-]+(?: [a-z'-]+){0,3}$/i.test(q)&&!/\b(i|we|trip|travel|me|go|want|vacation|somewhere|anywhere|surprise|need|hello|hi|warm|cheap|cruise)\b/.test(q))local.destination=asName(q)
 const unknown=q.match(/\b(?:go to|visit|travel to|fly to) (?:the )?([a-z'-]+(?: [a-z'-]+){0,3}?)(?=,|$| in | for | from | this | next | with | on )/i)
 if(!local.destination&&unknown&&!/^(?:a |an |my |see |somewhere|anywhere)/.test(unknown[1]))local.destination=asName(unknown[1])
 const meta=[
   ['warm',/\b(warm|hot|tropical|sunny)\b/],['ski',/\bski(?:ing)?\b/],['aurora',/northern lights|aurora/],
   ['pyramids',/pyramids?/],['disney',/disney world/],['snorkeling',/snorkel|reef/],
   ['nature',/nature|hiking|outdoors/],['nightlife',/nightlife|clubbing/],['history',/history|historical/],
   ['beach',/beach/],['relaxation',/relax|peaceful|quiet/],['food',/food|cuisine|dining/],
   ['romance',/romantic|anniversary|honeymoon/],['family',/family|children|kids/]]
 const tags=new Set((b.interests||'').split(' ').filter(Boolean))
 for(const [tag,re] of meta)if(re.test(q)){
   if(new RegExp("(?:avoid|skip|no|without|don't want|remove) (?:the )?"+tag).test(q))tags.delete(tag)
   else tags.add(tag)
 }
 local.interests=[...tags].join(' ')
 const exclude=q.match(/\b(?:avoid|except|skip|don['’]t want|no more|not going to) (?:the )?([a-z' -]+?)(?=[,.]|$| and | but )/)
 if(exclude&&!/budget|water|rooms|kids|adults|inclusive/.test(exclude[1])){
    local.avoid=[b.avoid,exclude[1]].filter(Boolean).join(', ')
    if(b.destination)delete local.destination
 }
 if(/no passport|don['’]t have (?:a )?passport|domestic only/.test(q))local.domestic='yes'
 if(/have (?:a )?passport|international is fine/.test(q)&&!/(?:don['’]t|not) have/.test(q))local.domestic=''
 if(/wheelchair accessible|need accessible|step.free access/.test(q))local.accessible='yes'
 if(/short flight|no long flights|don['’]t want a long flight/.test(q))local.shortFlight='yes'
 if(/little rain|low rainfall|no rain/.test(q))local.dry='yes'
 if(/low humidity|without (?:extreme )?humidity/.test(q))local.lowHumidity='yes'
 const temp=q.match(/(?:above|over|at least|warmer than)\s*(\d{2,3})\s*(?:°|degrees|f\b)/)
 if(temp)local.minTemp=temp[1]
 if(/this week|next week|this weekend|next weekend/.test(q)&&!local.start){
    const day=clockDay(),dow=(new Date(day).getUTCDay()+6)%7
    const delta=q.includes('next')?7-dow:0
    local.start=shifted(day,delta+(q.includes('weekend')?(delta?5:Math.max(0,5-dow)):0))
    local.end=shifted(day,delta+(delta?7:7-dow))
    local.flexibility='Flexible dates'
 }
 if(/(?:no dates|whenever|undecided|any time|not sure when|dates are open)/.test(q)){
    local.dateMode='Undecided';local.start=local.end=local.month=''
 }
 if(/my (?:favorite )?(?:(?:baseball|football|soccer|basketball) )?team\b/.test(q))local.event='?'
 const event=q.match(/\b(?:see|watch|catch|attend|go to) (?:the )?([a-z'. -]+?) (?:play|game|concert|festival)\b/)
 const team=q.match(/\b(yankees|mets|dodgers|phillies|red sox|cubs|rolling loud|pax east)\b/)
 if(team||event||step==='event'&&/^[a-z .'-]{2,60}$/i.test(q)&&!local.start){
    const name=team?.[1]||event?.[1]||q.replace(/^the /,'')
    if(!/my (?:favorite )?.*team/.test(name))local.event=asName(name)
 }
 if(/baseball|yankees|mets|dodgers|phillies|red sox|cubs/.test(q))local.sport='baseball'
 if(/skip the game|forget the event|no game|forget the game/.test(q)){local.event='';local.sport=''}
 if(local.event&&team&&!/\b(?:in|at|near) (?!the game|home|away)/.test(q))local.destination=b.destination||'Anywhere'
 if(local.event||b.event&&!Object.hasOwn(local,'event')){
   local.style='Flexible'
   if(!b.destination&&!/\b(?:in|at|to) (?!the |see |watch |catch |attend )/.test(q))local.destination='Anywhere'
   if(!b.destination&&!local.destination)local.destination='Anywhere'
 }
 if((anywhere.test(q)||tags.size||local.style==='Cruise'||/cheap (?:trip|vacation)/.test(q))&&!b.destination&&!local.destination)local.destination='Anywhere'
 if(/pyramids/.test(q)&&!b.destination&&!local.destination?.match(/egypt|giza/i))local.destination='Egypt'
 if(/disney world/.test(q))local.destination='Orlando'
 if(/^(?:adults only|all adults|just adults|no kids|no children)$/.test(q))local.ages='Adults only'
 if(step==='party'&&/^(?:\d{1,3}|two|three|four|five|six)$/.test(q)){
   local.party=String(({two:2,three:3,four:4,five:5,six:6})[q]||q)
   local.ages='';local.confirmParty=false
 }
 if(step==='budget'&&/^(\d[\d,]*)(k)?(?: total| per person| each)?$/.test(q))local.budget=String(parseInt(q.replaceAll(',',''))*(/\dk/.test(q)?1000:1))
 if(/^(open|flexible|not sure|whatever|skip)$/.test(q)&&step==='budget'||/no budget|open budget|budget is open/.test(q)){
    local.openBudget=true;local.budget=''
    if(step==='budget')delete local.destination
 }
 if(local.budget){
    local.budgetBasis=/per person|each\b|a head/.test(q)?'Per person':'Whole trip'
    local.openBudget=false
    if(/under |no more than|cannot spend more|can['’]t spend more|at most|maximum|hard cap|strict|limit of/.test(q))local.strict='Strict'
 }
 if(/per person|each\b/.test(q)&&b.budget&&!local.budget)local.budgetBasis='Per person'
 if(local.budgetBasis==='Per person'||!local.budgetBasis&&b.budgetBasis==='Per person'&&local.party){
   const unit=local.budget||b.unitBudget||b.budget
   if(unit){local.unitBudget=unit;local.budget=String(Math.round(+unit*+(local.party||b.party||1)*100)/100)}
 }
 if(local.budgetBasis==='Whole trip')local.unitBudget=''
 if(local.openBudget){local.unitBudget='';local.budgetBasis='Whole trip';local.strict='Flexible'}
 if(+local.party>9)local.group='yes'
 if(/adults[- ]only/.test(q)&&+(local.kids??b.kids)>0)local.conflict='You mentioned children and an adults-only stay. Should I keep this a family trip?'
 if(b.conflict&&/family|yes|remove adults.only|no kids/.test(q))local.conflict=''
 if(step==='duration'&&/^\d{1,2}$/.test(q)&&+q>0&&b.start)local.end=shifted(b.start,+q)
 if(local.start&&local.end&&local.start>=local.end)local.conflict='Your return needs to be after departure. Which dates should I use?'
 else if(local.start&&b.conflict?.startsWith('Your return'))local.conflict=''
 if(local.start)local.dateMode=local.flexibility?'Flexible dates':'Exact dates'
 if(local.preferInclusive)tags.add('inclusive')
 if(/water[- ]?park|waterslides/.test(q)&&!/(skip|avoid|remove|without|no) (?:a )?water/.test(q))tags.add('waterpark')
 if(/(?:skip|avoid|remove|without|no|don't need) (?:a |the )?water/.test(q))tags.delete('waterpark')
 if(local.preferInclusive===false)tags.delete('inclusive')
 local.interests=[...tags].join(' ')
 local.objective=[local.event??b.event,local.interests].filter(Boolean).join(' · ')
}


async function ask(text){
  if(Date.now()<cooldown)return notify('Please wait '+Math.ceil((cooldown-Date.now())/1000)+'s or use the form.')
  if(draft.history.at(-1)?.[1]==='Checking trip details…')return
  rememberForm()
  minimized=false
  if(startsNewTrip(text,draft.brief)){
    draft={brief:{},history:[],choices:[]}
  }
  const current=draft
  const lastResults=draft.results, lastChoices=draft.choices
  const step=nextQuestion(draft.brief)[0]
  const prior={...draft.brief}
  draft.history.push(['me',text],['bot','Checking trip details…'])
  draft.results=null
  draft.choices=[]
  if(page!=='plan'&&!openChat)go('plan')
  render()
  let reply
  try{
    const brief=Object.fromEntries(['origin','destination','start','end','style','budget','party','purpose','priority'].map(k=>[k,draft.brief[k]]))
    reply=await api('ask',{text,brief})
    if(current!==draft)return
    if(reply.refused){
      draft.results=lastResults;draft.choices=lastChoices
      draft.history[draft.history.length-1]=['bot','I help with travel plans. '+nextQuestion(prior)[1]]
      save();render();return
    }
    if(/[$€£]|\b(?:usd|dollars?|price|pricing|rates?)\b/i.test(reply.reply))reply.reply=''
    const local=clarified(text,prior,reply.fields)
    if(reply.fields?.destination&&!/\bfrom\s+$/i.test(text.split(reply.fields.destination)[0]))local.destination=reply.fields.destination
    if(/palm beach/i.test(text))local.destination=/aruba/i.test(text)?'Aruba':/florida/i.test(text)?'Palm Beach, Florida':'Palm Beach'
    if(+draft.brief.kids&&/^\d+(?:(?:, ?| and )\d+)*$/.test(text.trim()))local.ages=text.trim().replace(/ and /g,', ')
    if(local.ages){local.confirmParty=false;delete draft.brief.familyTotal}
    if(local.ages)local.kids=String(local.ages.match(/\d+/g)?.length||0)
    const children=text.match(/\b(one|two|three|four|\d+) (?:kids?|children|infants?)\b/i)
    if(children&&!local.ages)local.kids=String(({one:1,two:2,three:3,four:4})[children[1].toLowerCase()]||+children[1])
    if(local.start)local.dateMode=local.flexibility?'Flexible dates':'Exact dates'
    if(local.start&&local.end&&local.end>local.start)local.duration=String(Math.round((Date.parse(local.end)-Date.parse(local.start))/86400000))
    if(/flexible dates|dates (are )?flexible/i.test(text))local.dateMode='Flexible dates'
    if(/no dates|dates undecided/i.test(text))local.dateMode='Undecided'
    if(/strict budget|no more than|hard cap/i.test(text))local.strict='Strict'
    reviseRequest(text,prior,local)
    refine(text,prior,local,step)
    if(local.party)draft.partyKnown=true
    if(local.rooms)draft.roomsChosen=true
    delete draft.areaToken;delete draft.discovery;delete draft.flights;delete draft.first
    Object.assign(draft.brief,local)
    const follow=nextQuestion(draft.brief)
    if(Date.now()>=cooldown)reply.reply=(local.assumedYear?'I assumed '+local.assumedYear+'. ':'')+
      (local.flexibility?'These dates are flexible. ':'')+(/family beach trip|family of four/i.test(text)||follow[0]==='ready'?'Check the details below. ':'')+follow[1]
    if(/water ?park|lazy river|water slides/i.test(text))draft.brief.priority=/\b(?:skip|avoid|no|without|remove|don't need|do not need)\s+(?:a |the )?water ?park/i.test(text)?'Balanced':'Water park'
    const request=text.match(/(?:special request|please note|we also need)[: ]+(.+)/i)
    if(request)draft.brief.preferences=[draft.brief.preferences,request[1]].filter(Boolean).join('\n').slice(-1500)
  }catch(e){reply={reply:e.message}}
  if(current!==draft)return
  draft.history[draft.history.length-1]=['bot',reply.reply+(reply.sources?.length?'\n'+reply.sources.join('\n'):'')]
  save()
  render()
}
function reset(b={}){
  minimized=false
  draft={brief:b,choices:[],history:[]}
  save()
  go('plan')
}
function upload(shared){
  dialog(shared?'Send a trip document':'Attach a reference',form('file',`<input type="file" name="file" accept="image/png,image/jpeg,application/pdf" required>
  <input type="hidden" name="shared" value="${shared?'yes':''}"><p>PDF, PNG or JPEG up to 5 MB. For advisor review only. Remove passport, payment and login details.</p>`,'Upload'))
}
async function click(a,v){
  switch(a){
    case 'early':{
      rememberForm()
      const current=draft
      const out=await api('discover',{brief:draft.brief,early:true})
      if(current!==draft)return
      draft.early=true;draft.results=out.items;draft.discovery=out.message||'ideas'
      draft.choices=draft.choices.filter(t=>out.items.some(o=>o.title===t))
      delete draft.areaToken
      break
    }
    case 'scopeArea':{
      const area=trip().areas[v],fields=$('[data-op=market]').elements
      fields.area.value=area.area;fields.arrival.value=area.airport
      fields.area.focus();return
    }
    case 'returns':{
      const box=$('#returnTimes'),s=trip().searches[0]
      box.textContent='Checking return flights…'
      try{
        const result=await api('returns',{id:active,ref:v})
        if(!box.isConnected||box.dataset.ref!==v)return
        state.health.flightCalls=result.calls
        $('.marketStatus').textContent=result.calls+' of '+state.health.flightLimit+' monthly searches used.'
        const leg=s.air.rows.find(r=>r.returnRef===v)
        if(result.error||!result.rows?.length){
          box.innerHTML=empty(esc(result.error||'No matching returns found. Check with the airline.'))+returnPanel(s,leg)
        }else{
          returnOptions.set(s,{ref:v,rows:result.rows,index:-1})
          box.innerHTML=returnPanel(s,leg)
        }
      }catch(err){if(box.dataset.ref===v)box.innerHTML=empty(esc(err.message))+btn('Retry return search','returns','soft',v)}
      return
    }
    case 'manage':{
      const [action,address]=v.split(' ')
      if(!confirm(action+' access for '+address+'?'))return
      await change('team',{action,address});break
    }
    case 'enablePush':case 'disablePush':{
      if(!('serviceWorker' in navigator&&'PushManager' in window))return notify('This device does not support web push.')
      const reg=await navigator.serviceWorker.ready
      let sub=await reg.pushManager.getSubscription()
      if(a==='enablePush'){
        const padded=state.push.replaceAll('-','+').replaceAll('_','/')
        sub=sub||await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:Uint8Array.from(atob(padded),ch=>ch.charCodeAt(0))})
      }else{
        if(sub)await sub.unsubscribe()
        sub=null
      }
      await change('push',{subscription:sub});modal.close();return notify('Notifications updated')
    }
    case 'connectAI':if(state.canConnect)connectDialog();return
    case 'disconnectAI':if(state.canConnect){access={};state.ai=false;modal.close();render()}return
    case 'wipe':if(state.preview&&confirm('Remove sample records in this browser?')){localStorage.removeItem('sample');sessionStorage.removeItem('draft');location.assign('/')}return
    case 'print':{
      const quote=trip().quotes.find(q=>q.id===v)
      const popup=window.open('','_blank')
      if(!popup)return notify('Allow a new tab to print')
      popup.document.body.textContent='FareSight · Demo proposal\n'+trip().brief.destination+'\n'+'Pricing by phone or email · Review by '+quote.expires+'\n\n'+quote.details
      popup.document.body.style.whiteSpace='pre-line'
      popup.print();return
    }
    case 'startIdea':{
      const item=state.library[Number(v)]
      return reset({destination:item.destination,style:item.style,preferences:item.title})
    }
    case 'savedIdea':{
      const idea=state.library.find(o=>o.title===v)
      return reset({destination:idea?.destination||v,preferences:idea?v:''})
    }
    case 'sample':return reset(sampleBrief())
    case 'access':return dialog('Display settings',btn('Larger text','size','soft')+btn('Reduce motion','motion','soft')+btn('Light or dark mode','theme','soft'))
    case 'size':case 'motion':localStorage[a]=document.body.classList.toggle(a);return
    case 'slide':slide=1-slide;$('.vista').classList.toggle('island');$('.counter').textContent='0'+(slide+1)+'   ━━━   02';return
    case 'saved':tab='Favorites';active='';return go('trips')
    case 'openTrip':active=v;return go('trips')
    case 'jump':modal.close();if(page!=='home')go('home');setTimeout(() => $('#'+v)?.scrollIntoView(),80);return
    case 'filters':$('#filters').hidden=!$('#filters').hidden;return
    case 'place':{
      const [destination,preferences,style]=places[v]
      return reset({destination,style,preferences,budget:$('#filters input')?.value||''})
    }
    case 'upWidget':case 'downWidget':{
      const keys=['Briefing','Watchlist','Updates','Inquiries','Assistant']
      const order=[...new Set([...(localStorage.layout||'').split(','),...keys])].filter(k=>keys.includes(k))
      const i=order.indexOf(v),j=i+(a==='upWidget'?-1:1)
      ;[order[i],order[j]]=[order[j],order[i]]
      localStorage.layout=order.join(',');break
    }
    case 'removeMember':await change(a,{index:Number(v)});break
    case 'toggleTask':await change('toggleTask',{index:Number(v)});break
    case 'emailLogin':return emailLogin()
    case 'sendCode':{
      const el=$('#codeStatus')
      try{await api('code',{email:modal.querySelector('[name=email]').value});el.textContent='Check your email for a code.'}
      catch(e){el.textContent=e.message}
      return
    }
    case 'alternative':draft.brief.destination=v;draft.results=null;draft.choices=[];draft.brief.style='Flexible';break
    case 'writeDraft':{
      const f=$('[data-op=message] textarea')
      if(f.value&&!confirm('Replace current draft?'))return
      const result=await api('assistant',{mode:'message',id:active,prompt:'Draft a short traveler follow-up. Do not promise availability.'})
      f.value=result.text;f.focus();return
    }
    case 'saveDraft':await change('draft',{text:$('[data-op=message] textarea').value});return notify('Draft saved privately')
    case 'useTemplate':{
      const obj=state.templates[v], el=$(({Message:'[data-op=message] textarea',Proposal:'[name=details]',Itinerary:'[name=itinerary]'})[obj.kind])
      el.value+=obj.text;el.focus();return
    }
    case 'theme':document.body.classList.toggle('dark');localStorage.dark=document.body.classList.contains('dark');header();return
    case 'account':rememberForm();return account()
    case 'login':
      state=await api('login',{role:v});active='';openChat=false;modal.close()
      if(v==='logout'){sessionStorage.clear();return location.assign('/')}
      return go('trips')
    case 'menu':return dialog('Menu',btn('Discover','jump','','discover')+nav('plan','Plan a trip')+nav('trips','My trips')+btn('How it works','jump','','advice'))
    case 'call':modal.close();draft.history.push(['bot','Enter your trip details, then choose a phone appointment when you request your quote.']);return go('plan')
    case 'go':rememberForm();return go(v)
    case 'close':return modal.close()
    case 'privacy':return dialog('Privacy & terms','<p>Trip details and attachments are shared with the agency when submitted. Chat text may be processed by a configured AI provider. Avoid sensitive details. Contact your advisor to remove an inquiry. Current prices are shared by phone or email. This site does not take payments or book automatically.</p>')
    case 'refer':case 'share':{
      const url=new URL('/',location.origin)
      url.searchParams.set(a==='share'?'idea':'ref',a==='share'?v:(localStorage.ref||=crypto.randomUUID()))
      await navigator.clipboard.writeText(url.href)
      return notify('Link copied')
    }
    case 'idea':return ask(v)
    case 'reviewMusts':{
      draft.results=null;minimized=true;save();render()
      const item=$('[data-must]:checked')
      if(item){item.closest('details').open=true;item.focus()}
      return
    }
    case 'reset':active='';return reset()
    case 'collapse':rememberForm();openChat=false;if(page==='plan'){minimized=true;render();$('aside button').focus({preventScroll:true});return}break
    case 'float':if(page==='plan'){minimized=false;render();$('.plan').classList.add('showMia');$('.composer textarea').focus();return}openChat=true;break
    case 'expand':{
      const back=page==='detail'&&draft.results
      go(back&&draft.previous==='compare'?'compare':'plan')
      if(back)setTimeout(()=>window.scrollTo(0,draft.scroll||0),90)
      return
    }
    case 'attach':rememberForm();return upload(false)
    case 'document':return upload(true)
    case 'detail':draft.previous=page;draft.index=v;draft.scroll=window.scrollY;save();openChat=false;return go('detail')
    case 'request':return requestQuote()
    case 'choose':{
      const title=draft.results[v].title
      if(!draft.choices.includes(title)&&draft.choices.length>=4)return notify('Choose up to four options')
      draft.choices=draft.choices.includes(title)?draft.choices.filter(x=>x!==title):[...draft.choices,title]
      break
    }
    case 'showFlights':$('.routeTabs')?.closest('details')?.scrollIntoView({block:'start'});return
    case 'routeTab':draft.airport=v;break
    case 'firstChoice':Object.assign(draft,draft.first);delete draft.first;break
    case 'useRoute':{
      const o=draft.flights.items[+v]
      const brief={...draft.brief,destination:o.airportSearch?o.arrival:o.destination,origin:o.origin,style:o.style[0].toUpperCase()+o.style.slice(1)}
      const options=ranked(await api('options',{brief}),brief)
      const chosen=options.find(x=>x.title===o.title)||(o.airOnly?options[0]:null)
      if(!chosen)notify('No verified stay matched. You can still request a custom search or return to your original trip.')
      draft.first={brief:draft.brief,results:draft.results,choices:draft.choices}
      draft.brief=brief
      draft.results=chosen?[chosen,...options.filter(x=>x!==chosen)]:options
      draft.choices=!chosen||o.airOnly?[]:[chosen.title]
      break
    }
    case 'walkthrough':{
      if(!state.demo)return
      const brief=sampleBrief()
      brief.contact='Email'
      brief.purpose='Family'
      const choices=ranked(await api('options',{brief}),brief).slice(0,2).map(x=>x.title)
      if(!choices.length)return notify('Enable resorts in Settings for the example.')
      const routes=state.preview&&enabled('Flights')?await api('routes',{brief}):{}
      await change('inquiry',{snapshot:routes.snapshot,name:'Jordan Rivera',email:'guest@example.test',brief,choices,consent:true})
      state=await api('login',{role:'agent'})
      active=state.trips[0].id
      tab='Inquiries'
      return go('trips')
    }
    case 'shift':case 'airport':case 'tryType':{
      const b=draft.brief
      if(a==='shift'){b.dateMode='Exact dates';b.end=shifted(v,(Date.parse(b.end)-Date.parse(b.start))/86400000);b.start=v;b.flexibility=''}
      if(a==='airport')b.origin=v
      if(a==='tryType')b.style=styles.find(s=>s.toLowerCase()===v)||'Flexible'
      draft.results=null;draft.choices=[];break
    }
    case 'pickDates':{const [start,end]=v.split('|');Object.assign(draft.brief,{start,end,dateMode:'Exact dates',flexibility:''});draft.results=null;break}
    case 'edit':draft.results=null;break
    case 'favorite':if(!state.email)return account();await change(a,{title:v});break
    case 'nextStep':case 'desk':return switchDesk(v)
    case 'trip':deskTrip='';active=v;render();$('.deskBar')?.scrollIntoView({block:'start'});return
    case 'back':active='';if(state.agent)tab='Inquiries';break
    case 'tab':active='';tab=v;if(v==='Status')state=await api('state');break
    case 'clear':case 'stop':case 'restart':await change(a);break
    case 'refresh':state=await api('state');break
    case 'acceptPlan':case 'declinePlan':await change('decision',{value:a==='acceptPlan'?'Accepted':'Declined',quote:v});break
    case 'pauseRate':await change('rateWatch',{watch:v,paused:!trip().rateWatch.paused});break
    case 'stopRate':await change('rateWatch',{stop:true});break
    case 'replaceRates':
      if(!ratePick())return notify('Select a flight and hotel first.')
      return preparePackage(true)
    case 'inspectRates':{
      if(+v){
        if([...document.querySelectorAll('form[data-edited]')].length&&!confirm('Open saved rates and discard unsaved form edits?'))return
        const s=trip().searches[+v]
        await change('openRates',{index:+v,checked:s.air?.checked||s.stay?.checked||''})
        rateChoice={}
        render()
      }
      return switchDesk('Rates')
    }
    case 'combineRates':return combineRates()
    case 'trackOffer':await change(a,{index:+v});notify('Added to price history');break
    case 'outline':{
      const el=$('[data-op=booking] [name=itinerary]')
      if(el.value&&!confirm('Replace this itinerary draft?'))return
      el.value=makeItinerary(trip());el.focus();return
    }
    case 'publish':await change(a,{id:v});break
    case 'erase':if(!confirm('Permanently delete this inquiry and its documents?'))return;await change(a);active='';break
    case 'remove':{
      const [key,i]=v.split(':')
      await change(a,{key:key==='allSlots'?'slots':key,value:state[key][i]});break
    }
    case 'reuse':if(confirm('Copy these trip preferences into a new request?'))return reset({...trip().brief,start:'',end:''});return
    case 'pasteOffer':return dialog('Review a supplier selection',form('pasteOffer',area('capture','Paste selected supplier text without personal data','',true)+empty('Review all extracted fields. No offer will be saved automatically.'),'Fill comparison fields'))
    case 'reviewEstimates':{
      const o=trip().offers[v], f=$('[data-op=package]')
      if(f.dataset.edited&&!confirm('Replace this draft with the saved estimate?'))return
      f.reset()
      delete f.dataset.source
      f.dataset.edited='1'
      for(const k of ['supplier','origin','departure','returnDate','valid','terms','description','benefits','evidence'])f.elements[k].value=o[k]||''
      for(const k of Object.keys(costLabels)){
        const el=f.elements[k]
        el.value=o.parts[k]||''
        el.dataset.kind=estimated(o).includes(k)?'estimate':el.value?'manual':''
        el.dataset.default=el.dataset.kind==='estimate'?el.value:''
        el.placeholder=''
      }
      $('#allowanceSwitch').hidden=true
      $('#autoHint').textContent='Replace each estimate with a confirmed cost or zero for an included item. Saving creates a separate comparison.'
      f.closest('details').open=true
      packageTotals(f)
      f.elements[estimated(o)[0]].focus()
      return
    }
    case 'copyOffer':{
      const o=trip().offers[v], f=$('[data-op="quote"]')
      if(f.dataset.edited&&!confirm('Replace your current proposal draft with this offer?'))return
      switchDesk('Quotes')
      fillProposal(o);return
    }
  }
  save()
  render()
}
function fillProposal(o){
 const f=$('[data-op=quote]')
 const match=trip().choices.find(x=>x.trim().toLowerCase()===o.supplier.trim().toLowerCase())
 f.elements.option.value=match||trip().choices[0]
 f.elements.total.value=net(o).toFixed(2)
 f.elements.expires.value=o.valid||''
 // Only prefill structured itinerary facts. Supplier terms and rates stay private.
 const route=/^[A-Z]{3}$/.test(o.origin)?'Departing from '+o.origin:''
 const dates=[o.departure,o.returnDate].filter(x=>/^\d{4}-\d{2}-\d{2}$/.test(x)).map(x=>travelDay(x)).join(' – ')
 f.elements.details.value=[match,route,dates].filter(Boolean).join('\n')
 f.dataset.edited='1'
 const note=$('#proposalHint')
 note.hidden=false
 note.textContent=match?'Review the dates and inclusions before publishing.':'Confirm the vacation option. The supplier name does not match a requested property.'
 if(deskPage==='Quotes')(match?f.elements.expires:f.elements.option).focus()
}
async function submit(f){
  const data=new FormData(f), values=Object.fromEntries(data), op=f.dataset.op
  if(op==='autoRate'){
    if(ratePick()?.home&&!confirm('This watch tracks the original outbound fare and stay. It cannot track a specific return flight. Continue?'))return
    const s=trip().searches[0]
    await change('rateWatch',{...values,stamp:[s.air?.checked,s.stay?.checked].join('|'),air:$('[name=pickair]:checked')?.value,stay:$('[name=pickstay]:checked')?.value})
    render()
    return notify('Automatic checks scheduled')
  }
  if(op==='market'){
    const t=trip(),status=$('.marketStatus')
    status.textContent='Checking current rates for this party…'
    try{
      const result=await api('market',{...values,id:t.id})
      if(!f.isConnected||trip()!==t)return
      rateChoice={}
      t.searches=result.searches
      state.health.flightCalls=result.calls
      status.textContent=result.calls+' of '+state.health.flightLimit+' monthly searches used.'
      $('.marketResults').innerHTML=searchResults(t)
      if(!$('#desk-Rates').hidden)status.scrollIntoView({block:'start'})
      updateRateTotal()
    }catch(err){status.textContent=err.message}
    return
  }
  if(op==='connectAI'&&state.canConnect)return connectAI(f,values)
  if(state.agent&&['quote','booking','message','entry','settings'].includes(op)){
    const visible=[values.details,values.itinerary,values.text,values.public&&values.notes,values.promo,values.intro]
    if(visible.some(v=>/[$€£]|\b(?:usd|dollars?)\b|(?:cost|price|total|rate)\s*(?:is|:)?\s*\d/i.test(v||'')))throw Error('Keep prices private. Share them by phone or email only.')
  }
  if(op==='pasteOffer'){
    const f=$('[data-op="offer"]'),text=values.capture
    const draftOffer=parseOffer(text)
    if(f.dataset.edited&&!confirm('Replace the current supplier fields with the captured quote?'))return
    f.reset()
    const selected=ratePick()
    if(selected){
      f.elements.origin.value=selected.air.origin
      f.elements.departure.value=selected.s.start
    }
    for(const [key,value] of Object.entries(draftOffer))if(value)f.elements[key].value=value
    f.dataset.edited='1'
    modal.close();f.elements.supplier.focus()
    return notify('Review terms, base price and fees before saving.')
  }
  if(op==='member'&&(+values.settled>+values.cost||trip().people?.length>=+trip().brief.party))throw Error('Check the group size and amount paid.')
  if(op==='team'||op==='assign'){
    await change('team',{action:op==='team'?'invite':'assign',address:values.address==='Owner'?'':values.address,trip:active})
    render();return notify('Access updated')
  }
  if(op==='ask')return ask(values.text)
  if(op==='password'){
    state=await api('login',{role:'password',...values});active='';modal.close();return go('trips')
  }
  if(op==='assistant'){
    const result=await api('assistant',values)
    return dialog(result.generated?'Assistant response':'Workspace summary','<p>'+esc(result.text)+'</p>')
  }
  if(op==='verify'){
    try{
      state=await api('verify',values)
      verifyDeadline=0
      clearInterval(verifyTick)
      return go('trips')
    }catch(err){
      if(!f.isConnected)return
      if(err.message.includes('Sign-in expired')){verifyDeadline=0;return render()}
      const input=f.elements.otp
      input.setAttribute('aria-invalid','true')
      $('#otpError').textContent=err.message==='Agent verification required'?'Check the latest code in your authenticator and try again.':err.message
      input.select()
      return
    }
  }
  if(op==='supplierExtract'){
    const result=await api('extract',data)
    return dialog('Review supplier quote',form('pasteOffer',area('capture','Review and remove private details',result.excerpt,true)+empty('Check taxes and transfers. A labeled total takes precedence over its components.'),'Fill comparison fields'))
  }
  if(op==='extract'){
    const result=await api('extract',data)
    const reservation=$('[data-op="booking"]')
    if(Object.keys(result.fields).some(k=>reservation.elements[k]?.value)&&!confirm('Replace overlapping reservation fields with these extracted values?'))return
    for(const [k,v] of Object.entries(result.fields))if(reservation.elements[k])reservation.elements[k].value=v
    dialog('Verify before saving','<p>'+esc(result.excerpt||'No readable text. Enter details manually.')+'</p>'+btn('Review reservation fields','close','primary'))
    return
  }
  if(op==='file'){
    const shared=!!values.shared
    const {key}=await api('upload'+(shared?'?trip='+active:''),data)
    if(shared)state=await api('state')
    else{draft.filename=values.file.name; draft.attachment=key}
    modal.close()
  }else if(op==='options'||op==='extras'){
    Object.assign(draft.brief,values)
    if(op==='options')for(const [k] of areaFilters)draft.brief[k]=f.elements[k].checked?'yes':''
    if(op==='options'&&state.demo){
      draft.brief.propertyMode=!!values.propertyMode
      if(values.propertyMode){delete draft.discovery;delete draft.areaToken}
    }
    draft.early=false
    if(op==='options'){syncPlanner(f);normalizeDates(draft.brief);save()}
    const previous=draft.results?.[draft.index]?.title
    const submitButton=f.querySelector('button.primary')
    const original=submitButton.textContent
    submitButton.textContent='Checking options…'
    try{
      if(!state.demo||!draft.brief.propertyMode){
        const current=draft
        draft.brief.advisorRooms=draft.roomsChosen?'':'yes'
        if(!draft.roomsChosen)draft.brief.rooms=String(Math.max(1,Math.min(partyState(draft.brief).adults,Math.ceil(+draft.brief.party/4))))
        if(draft.brief.conflict)throw Error(draft.brief.conflict)
        const out=await api('discover',{brief:draft.brief})
        if(current!==draft)return
        draft.results=out.items;draft.discovery=out.message||'ideas';draft.areaToken=out.token
        delete draft.first;delete draft.flights
      }else{
      draft.results=ranked(await api('options',{brief:draft.brief}),draft.brief)
      retainDates(draft.brief,draft.results)
      delete draft.first
      delete draft.flights
      draft.airport='All'
      if(draft.brief.start&&+draft.brief.budget>0&&enabled('Flights')){
        submitButton.textContent='Comparing departure airports…'
        try{draft.flights=await api('routes',{brief:draft.brief})}
        catch{draft.flights={mode:'offline',items:[],airports:[]}}
      }
      }
    }
    catch(e){
      if(state.demo&&draft.brief.propertyMode)throw e
      draft.history.push(['bot',e.message||'The search is unavailable. Your details are saved.'])
      save();render();return
    }
    finally{submitButton.textContent=original}
    if(draft.flights?.items?.length&&['anywhere','open'].includes(draft.brief.destination.toLowerCase())){
      const order=draft.flights.items.map(o=>o.title)
      draft.results.sort((a,b)=>(order.includes(a.title)?order.indexOf(a.title):Infinity)-(order.includes(b.title)?order.indexOf(b.title):Infinity))
    }
    if(op==='extras')draft.index=draft.results.findIndex(x=>x.title===previous)
    draft.choices=draft.choices.filter(title=>draft.results.some(x=>x.title===title))
    if(op==='extras'&&draft.index<0){save();return go('plan')}
    if(op==='extras'&&draft.results[draft.index]){
      draft.choices=[...new Set([draft.results[draft.index].title,...draft.choices])].slice(0,4)
      save()
      return go('plan')
    }
    draft.history.push(['bot',draft.discovery?(draft.results.length?'Which area sounds most like your trip? I’ll leave flights and stays to your advisor.':draft.discovery):draft.results.length?'Choose up to four ideas. Your advisor will contact you with current pricing.':'I’ll pass your preferences to the advisor when you request a quote.'])
  }else if(op==='inquiry'){
    if(values.contact==='Phone'&&!values.phone)throw Error('Enter a phone number for your advisor.')
    if(values.slot==='No call')values.slot=''
    draft.brief.contact=values.contact
    await change(op,{...values,areaToken:draft.areaToken,snapshot:draft.flights?.snapshot,brief:draft.brief,choices:draft.choices.length?draft.choices:['Custom vacation'],ref,attachment:draft.attachment})
    sessionStorage.removeItem('draft')
    draft={brief:{},choices:[],history:[]}
    modal.close()
    active=state.trips[0]?.id||''
    go(state.email?'trips':'home')
    return dialog('Request received','<p>Your advisor can now review the trip. Sign in to see proposal updates. No booking or payment has been made.</p>'+btn('Done','close','primary'))
  }else{
    await change(op,values)
    if(op==='package'){
      const o=trip().offers.at(-1)
      if(!estimated(o).length&&(!o.valid||o.valid>=clockDay())){
        save();render()
        fillProposal(o)
        return notify('Private package saved. Review the draft in Proposals.')
      }
    }
    if(op==='quote')deskPage='Quotes'
    notify('Saved')
  }
  save()
  render()
}
document.addEventListener('click',e=>{
  if(e.target.closest('.skipLink')){e.preventDefault();main.focus();return}
  const b=e.target.closest('[data-act]')
  if(b)click(b.dataset.act,b.dataset.value).catch(err=>notify(err.message))
})
document.addEventListener('submit',async e=>{
  e.preventDefault()
  if(e.target.dataset.busy)return
  e.target.dataset.busy='yes'
  const b=e.target.querySelector('button:not([type=button])')
  if(b)b.disabled=true
  try{await submit(e.target)}catch(err){
    if(modal.open){
      modal.querySelector('[role=alert]')?.remove()
      modal.insertAdjacentHTML('beforeend','<p role="alert">'+esc(err.message)+'</p>')
    }else notify(err.message)
  }finally{delete e.target.dataset.busy;if(b)b.disabled=false}
})
document.addEventListener('keydown',e=>{
  if(e.target.name==='text'&&e.target.closest('.composer')&&e.key==='Enter'&&!e.shiftKey){
    e.preventDefault()
    e.target.form.requestSubmit()
  }
})
document.addEventListener('input',e=>{
  if(e.target.closest('[data-op=options]')){
    const f=e.target.form
    if(e.target.name==='budget'){draft.brief.budgetBasis='Whole trip';delete draft.brief.unitBudget}
    if(e.target.name==='destination'||e.target.name==='start'||e.target.name==='end')draft.brief.conflict=''
    if(e.target.hasAttribute('data-confirm-adults'))draft.partyKnown=true
    if(e.target.hasAttribute('data-confirm-adults'))draft.brief.confirmParty=!e.target.checked
    if(e.target.hasAttribute('data-age'))f.elements.ages.value=[...f.querySelectorAll('[data-age]')].map(x=>x.value).join(', ')
    if(e.target.matches('[data-must]:checked')&&['Adults only','Family friendly'].includes(e.target.value)){
      for(const other of f.querySelectorAll('[data-must]'))if(other!==e.target&&['Adults only','Family friendly'].includes(other.value))other.checked=false
    }
    syncPlanner(f)
    rememberForm()
  }
  if(e.target.id==='reportSearch'){
    for(const node of document.querySelectorAll('[data-report]'))node.hidden=!node.textContent.toLowerCase().includes(e.target.value.toLowerCase())
  }
  if(e.target.closest('.deskPane form'))e.target.form.dataset.edited='1'
  if(e.target.closest('[data-op=package]')){
    const f=e.target.form
    f.dataset.edited='1'
    if(e.target.name!=='verified')f.elements.verified.checked=false
    if(Object.hasOwn(costLabels,e.target.name)){
      e.target.dataset.kind=e.target.value?'manual':''
      e.target.placeholder=''
    }
    packageTotals(f)
  }
  if(e.target.id==='libraryFilter'){
    for(const node of document.querySelectorAll('[data-record]'))node.parentElement.hidden=!node.textContent.toLowerCase().includes(e.target.value.toLowerCase())
  }
  if(e.target.id==='filter'){
    for(const node of e.target.parentNode.querySelectorAll('[data-act=trip]')){
      node.hidden=!node.textContent.toLowerCase().includes(e.target.value.toLowerCase())
    }
  }
})
window.addEventListener('hashchange',render)
for(const k of ['size','motion'])document.body.classList.toggle(k,localStorage[k]==='true')
document.body.classList.toggle('dark',localStorage.dark==='true')
try{
  state=await api('state')
  verifyDeadline=Date.now()+(state.verifyMs||0)
  render()
  const idea=new URLSearchParams(location.search).get('idea')
  const match=state.library.find(o=>o.title===idea)
  if(match&&page==='home')reset({destination:match.destination,preferences:idea,style:match.style})
  else if(page==='home'&&idea&&idea.length<=150&&/^[\p{L} .,'’()\-]+, [\p{L} .,'’()\-]+$/u.test(idea)){
    reset({destination:idea})
  }
  if(!state.preview&&'serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')
}catch(e){notify(e.message)}


let placeTimer
function showPlaces(x,remote=[]){
 const box=x.nextElementSibling,q=x.value.trim().toLowerCase()
 const labels=[...(x.name==='destination'?(state.regions||[]):[]),...(state.locations||[]).map(v=>v.label),'New York','Newark','Union, NJ 07088','Palm Beach, Aruba','Palm Beach, Florida',...(x.name==='destination'?['Anywhere','Caribbean',...state.library.map(o=>o.destination)]:[])]
 const matches=q.length<2?[]:[...new Set([...labels.filter(v=>v&&v.toLowerCase().includes(q)),...remote.map(o=>o.label)])].slice(0,6)
 box.innerHTML=matches.map((v,i)=>`<div id="${box.id}-${i}" role="option" aria-selected="false">${esc(v)}</div>`).join('')
 x.removeAttribute('aria-activedescendant')
 x.setAttribute('aria-expanded',String(!!matches.length))
 box.hidden=!matches.length
}
function closePlaces(x){
 clearTimeout(placeTimer)
 x.nextElementSibling.hidden=true
 x.setAttribute('aria-expanded','false')
 x.removeAttribute('aria-activedescendant')
}
function choosePlace(x,item){
 if(item){x.value=item.textContent;rememberForm()}
 closePlaces(x)
}
document.addEventListener('pointerdown',e=>{
 const item=e.target.closest('.locationField [role=option]')
 if(item){e.preventDefault();choosePlace(item.parentNode.previousElementSibling,item)}
})
document.addEventListener('focusout',e=>{if(e.target.matches('.locationField input'))closePlaces(e.target)})
document.addEventListener('keydown',e=>{
 const x=e.target
 if(!x.matches('.locationField input'))return
 const box=x.nextElementSibling
 if(e.key==='Escape')return closePlaces(x)
 if(e.key==='Enter'){e.preventDefault();return choosePlace(x,box.hidden?null:box.querySelector('[aria-selected=true]'))}
 if(!['ArrowDown','ArrowUp'].includes(e.key))return
 e.preventDefault()
 if(box.hidden)showPlaces(x)
 const items=[...box.children],i=items.findIndex(o=>o.ariaSelected==='true')
 const next=items[i<0?0:(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length]
 if(!next)return
 items.forEach(o=>o.ariaSelected=String(o===next))
 x.setAttribute('aria-activedescendant',next.id)
 next.scrollIntoView({block:'nearest'})
})
document.addEventListener('input',e=>{
 const x=e.target
 if(!x.matches('.locationField input'))return
 clearTimeout(placeTimer)
 showPlaces(x)
 const q=x.value.trim()
 if(/^(?:07088|union,? nj 07088)$/i.test(q)||!(state.geoEnabled||state.atlas||state.airportIndex)||q.length<3||[...x.nextElementSibling.children].some(o=>o.textContent.toLowerCase()===q.toLowerCase()))return
 placeTimer=setTimeout(async()=>{
   try{
     const rows=await api('places',{query:q,field:x.name})
     if(x.value.trim()===q&&document.activeElement===x)showPlaces(x,rows)
   }catch{/* Local matches stay available. */}
 },450)
})
