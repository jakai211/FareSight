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
  if(!r.ok)throw Error((await r.json().catch(()=>({}))).detail||(r.status===429?'Too many requests. Try again in a minute.':'Request failed. Please retry.'))
  return r.json()
}
async function change(op,data={}){
  state=await api('do',{...data,id:active,op})
}
function dialog(title,html){
  modal.innerHTML=`<div class="row"><h2>${title}</h2>${sym('close','close','Close')}</div>${html}`
  if(!modal.open)modal.showModal()
}
const nav=(p,label)=>btn(label,'go',p===page?'selected':'',p)
function header(){
  const links=nav('home','Home')+nav('plan','Plan a trip')+nav('trips','My trips')+btn('Talk to an advisor','call')
  const account=btn(icon('user')+(state.email?(state.agent?'Advisor':'Account'):'Sign in'),'account','primary account')
  $('header').innerHTML=`<div class="wrap row">${btn('<img src="/icon.svg" alt="">'+esc(state.settings.brand),'go','logo','home')}<nav>${links}</nav><div class="tools">${sym(document.body.classList.contains('dark')?'sun':'moon','theme','Switch theme')}${account}${sym('menu','menu','Menu')}</div></div>`
}
function account(){
  dialog(state.email?'Your account':'Welcome to '+esc(state.settings.brand),
    (state.demo?'<p>Private demo session. Use fictional information only. Switch roles to test both sides of a quote.</p>'+btn('Open traveler demo','login','primary','client')+btn('Open advisor demo','login','soft','agent'):
    state.email?esc(state.email):'<p>Sign in to save favorites, view proposals and message your advisor.</p><a class="primary" href="/api/google">Continue with Google</a>')+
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
function home(){
  return `<section class="hero"><div class="wrap"><div class="intro">
  <div class="eyebrow"><span></span> PERSONALIZED TRAVEL PLANNING</div>
  <h1>Where to <em>next?</em></h1>
  <p>Tell us what you have in mind. We’ll help you plan the trip, with a real travel advisor by your side.</p>
  ${composer(true)}
  <div class="chips">${['A family beach trip','A Caribbean cruise','Surprise me'].map((v,i)=>btn(v,'idea','',i===2?'Plan a trip anywhere':ideas[2-i][2])).join('')}</div>
  </div></div><div class="leg">${state.demo?'Portfolio demo · Fictional offers':'FareSight'} </div></section>
  <section class="wrap inspiration"><div class="row"><h2>What’s your travel style?</h2><span class="muted">Pick a starting point</span></div>
  <div class="tiles">${ideas.map(([title,style,prompt])=>btn(photo(style)+`<strong>${title}${icon('arrow')}</strong>`,'idea','tile',prompt)).join('')}</div>
  ${state.settings.reviews?state.testimonials.map(t=>`<blockquote>“${esc(t)}”</blockquote>`).join(''):''}
  <footer class="row">© ${new Date().getFullYear()} ${esc(state.settings.brand)} ${btn('Privacy & terms','privacy')} ${btn('Refer a friend ↗','refer')}</footer></section>`
}
function conversation(){
  return `<div class="row"><b>${icon('sparkle')} Trip planner</b><div class="tools">${page==='plan'?btn('Start over','reset'):sym('expand','expand','Expand chat')}${sym('minus','collapse','Minimize')}</div></div>
   <div class="history" aria-live="polite">${draft.history.length?draft.history.map(([who,msg])=>`<p class="${who}">${esc(msg)}</p>`).join(''):'<p>Where would you like to go? Tell me about your dates, travelers and must-haves.</p>'}</div>
   <small>${state.ai?'AI assisted · Verify with your advisor':'Guided planning · AI disconnected'}</small>${composer()}`
}
function details(){
  const b=draft.brief
  return panel('Your trip details',form('options',
    field('destination','Destination or “Anywhere”','text',b.destination,true)+field('origin','Departing from','text',b.origin,true)+
    field('start','Departure','date',b.start,true)+field('end','Return','date',b.end,true)+field('party','Travelers','number',b.party,true)+
    field('ages','Child ages or “Adults only”','text',b.ages,true)+select('style','Trip type',styles,styles.find(x=>x.toLowerCase()===b.style?.toLowerCase()))+
    field('budget','Budget in USD (optional)','number',b.budget)+area('preferences','Must-haves and preferences',b.preferences)+
    field('loyalty','Reward programs (no IDs)','text',b.loyalty)+
    field('flexibility','Alternate airports or dates','text',b.flexibility)+
    select('ranking','Prioritize',['Preference match','Lowest total'],b.ranking)+
    field('link','Inspiration link (optional)','url',b.link)+field('extras','Add-ons to quote', 'text',b.extras),'Find options '+icon('arrow')))
}
function options(){
  return `<div class="row"><h2>Trip options</h2>${btn('Edit details','edit','soft')}</div>
    ${draft.results.length?'':empty('No verified match in the library yet. Your advisor can check suppliers for this exact trip.')}
    ${draft.results.map((o,i)=>`<article class="panel">${photo(o.style)}<h3>${esc(o.title)}</h3><p>${esc(o.notes)}</p>
      <b>${o.total?cash(o.total)+' estimated total':'Ask for current pricing'}</b>
      ${o.total>Number(draft.brief.budget)&&draft.brief.budget?'<p>Above your budget</p>':''}
      <p>${source(o.source)} · ${date(o.checked)}</p>
      ${btn(draft.choices.includes(o.title)?'✓ Selected':'Select for quote','choose','primary',i)}
      ${btn('Details','detail','soft',i)}${btn(icon('heart')+(state.favorites.includes(o.title)?' Saved':' Save'),'favorite','soft',o.title)}
    </article>`).join('')}
    ${btn(draft.choices.length?'Request quotes ('+draft.choices.length+')':'Request a custom quote','request','primary')}`
}
function requestQuote(){
  dialog('Request a quote',`<p>${esc(draft.choices.join(' • ')||'Custom vacation')} · ${esc(draft.brief.destination)}</p>`+
    form('inquiry',field('name','Full name','text','',true)+field('email','Email','email',state.demo?'guest@example.test':state.agent?'':state.email,true)+
    field('phone','Phone for consultations','tel')+(state.settings.appointments?select('slot','Optional call · UTC',['No call',...state.slots]):'')+
    tick('consent','I agree to share these details with the agency for this request.')+
    empty(state.demo?'Demo only. No email or booking will be sent.':'An advisor will confirm pricing. Do not include passport or payment details.'),'Submit request'))
}
function render(){
  page=location.hash.slice(1)||'home'
  header()
  aside.innerHTML=''
  if(page==='plan'){
    main.innerHTML=`<div class="wrap plan"><section class="panel thread">${conversation()}</section><div>${draft.results?options():details()}</div></div>`
  }else if(page==='detail'&&draft.results?.[draft.index]){
    const item=draft.results[draft.index]
    main.innerHTML=`<div class="wrap narrow">${btn('← All options','expand','soft')}${photo(item.style)}
      <h1>${esc(item.title)}</h1><p>${esc(item.notes)}</p>
      ${form('extras',area('extras','Customize meals, activities and transfers',draft.brief.extras),'Update package')}
      ${state.settings.sharing?btn('Share this idea','share','soft',item.title):''}</div>`
  }else if(page==='trips')main.innerHTML=workspace()
  else if(page==='verify')main.innerHTML=panel('Verify agent login',form('verify',field('otp','Authenticator code','text','',true),'Verify'))
  else main.innerHTML=home()
  if(page!=='plan'&&page!=='verify'&&(!state.agent||page==='detail')&&(openChat||draft.history.length||page==='detail')){
    aside.innerHTML=openChat?`<section class="panel thread">${conversation()}</section>`:btn(icon('chat')+' Planner','float','primary')
  }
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
function workspace(){
  if(!state.email)return `<div class="wrap narrow"><h1>My trips</h1><p>Sign in with the email from your request to review proposals, messages and travel documents.</p>${btn('Sign in','account','primary')}</div>`
  const tabs=state.agent?['Overview','Inquiries','Suppliers','Calendar','Finances','Knowledge','Settings']:['My trips','Favorites']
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
  const trips=state.trips
  const queue=panel(state.agent?'Client inquiries':'Requests','<input id="filter" type="search" placeholder="Find by traveler, destination or status" aria-label="Filter inquiries">'+rows(trips,t=>btn(`<span>${esc(t.name)} · ${esc(t.brief.destination)}<small>${esc(t.brief.start)} · ${esc(t.brief.party)} travelers</small></span><b>${esc(t.status)} →</b>`,'trip','line',t.id),'No requests yet. Start a trip to create one.'))
  switch(tab){
    case 'Overview':return `<div class="metrics">${[['Inquiries',trips.length],['Booked',trips.filter(t=>t.status==='Booked').length],['Alerts',state.alerts.length]].map(([k,v])=>panel(k,'<strong>'+v+'</strong>')).join('')}</div>`+
      panel('Price watchlist',rows(trips.filter(t=>t.observations.length),t=>btn(esc(t.name)+' · '+esc(t.brief.destination)+' · '+cash(t.observations.at(-1).total),'trip','line',t.id),'Record a comparable price in an inquiry to begin tracking.'))+
      panel('Recent updates',rows(state.alerts.slice(0,10),a=>btn(esc(a.event)+' · '+date(a.time),'trip','line',a.trip))+btn('Dismiss updates','clear','soft'))+queue
    case 'Suppliers':return panel('Directory',removable('suppliers',o=>`<div><b>${esc(o.title)}</b> ${source(o.url)}<p>${esc(o.notes)}</p></div>`))+
      panel('Add supplier',form('supplier',field('title','Company','text','',true)+field('url','HTTPS booking link','url')+area('notes','Destinations, specialties and benefits'),'Save supplier'))
    case 'Calendar':return panel('Schedule · UTC',rows(trips.flatMap(t=>[t.slot&&'Call '+t.slot,
      'Departure '+t.brief.start,'Return '+t.brief.end,t.booking.deadline&&'Payment '+t.booking.deadline,t.booking.cancel&&'Cancel by '+t.booking.cancel,...t.tasks.map(x=>x.title+' '+x.date)].filter(Boolean).map(e=>[e,t])),([e,t])=>btn(esc(e+' · '+t.name),'trip','line',t.id)))+
      panel('Consultation availability',rows(state.allSlots,(s,i)=>`<p>${esc(s)} ${state.slots.includes(s)?btn('Remove','remove','soft','slots:'+i):'Reserved or past'}</p>`)+form('slot',field('slot','Start time · UTC','datetime-local','',true),'Add availability'))
    case 'Finances':{
      const sum=k=>state.ledger.reduce((s,o)=>s+(o.kind===k?o.total:0),0)
      return panel('Manual ledger · USD',`<h3>Net ${cash(sum('Commission')-sum('Expense'))}</h3><p>Commissions ${cash(sum('Commission'))} · Expenses ${cash(sum('Expense'))}</p>`+
        removable('ledger',o=>esc(o.kind+' · '+o.title)+' '+cash(o.total))+form('record',select('kind','Type',['Commission','Expense'])+field('title','Memo','text','',true)+field('total','Amount','number','',true),'Add record'))
    }
    case 'Knowledge':return panel('Research library',removable('knowledge',e=>`<div>${esc(e.title)} · ${e.public?'Public':'Private'} · ${source(e.source)}<p>${esc(e.notes)}</p></div>`))+
      panel('Verify a travel source',form('entry',field('title','Property or experience','text','',true)+field('destination','Destination','text','',true)+
        select('style','Type',styles.slice(1))+field('source','Source URL','url','',true)+area('notes','Verified facts','',true)+
        '<details class="wide"><summary>Optional exact package price</summary>'+field('total','USD','number')+field('expires','Valid through','date')+
        field('origin','Departure')+field('party','Travelers','number')+field('ages','Child ages / Adults only')+field('start','Start','date')+field('end','End','date')+'</details>'+
        tick('verified','Source checked by me')+tick('public','Authorized for public display'),'Save source'))
    case 'Settings':return panel('Agency preferences',form('settings',field('brand','Business name','text',state.settings.brand,true)+['appointments','sharing','reviews','uploads'].map(k=>tick(k,k,state.settings[k])).join(''),'Save preferences'))+
        panel('Review moderation',rows(trips.filter(t=>t.review),t=>`<p>${esc(t.review)} ${btn(t.published?'Hide':'Publish','publish','soft',t.id)}</p>`))
    case 'Favorites':return panel('Saved ideas',rows(state.favorites,v=>btn(esc(v)+' ×','favorite','soft',v)))+btn('Refer a friend','refer','primary')
    default:return queue
  }
}
function quoteCard(t,q){
  return `<article><h3>${cash(q.total)} · ${esc(q.decision)}</h3><p>${esc(q.details)}</p>
    <small>Valid through ${esc(q.expires)} · Subject to supplier confirmation</small>
    <a class="soft" href="/api/file/${t.id}/${q.id}">Download PDF</a>
    ${!state.agent&&q===t.quotes.at(-1)&&t.status==='Quote ready'?btn('Accept proposal','decision','primary','Accepted')+btn('Decline','decision','soft','Declined')+empty('Acceptance asks your advisor to proceed. Your booking requires separate confirmation.'):''}</article>`
}
const group=(name,body,open=false)=>`<details class="panel" ${open?'open':''}><summary>${name}</summary>${body}</details>`
const net=o=>o.price+o.fees+(o.transfer||0)-(o.credit||0)
function history(t){
  const obs=t.observations
  if(!obs.length)return empty('Enter prices with matching dates, terms, travelers and inclusions under one reference.')
  return [...new Set(obs.map(o=>o.basis))].map(key=>{
    const series=obs.filter(o=>o.basis===key), last=series.at(-1)
    const low=series.reduce((a,b)=>a.total<=b.total?a:b)
    const prior=series.find(o=>o.time.slice(0,10)===String(Number(last.time.slice(0,4))-1)+last.time.slice(4,10))
    const prices=series.map(x=>x.total)
    const high=Math.max(...prices)
    const chart=series.length<2?'':'<svg class="chart" role="img" aria-label="Recorded USD price history" viewBox="0 0 330 90"><polyline fill="none" stroke="#159783" stroke-width="3" points="'+prices.map((n,i)=>[6+318*i/(prices.length-1),80-68*(n-low.total)/Math.max(1,high-low.total)].join(',')).join(' ')+'"/></svg>'
    const savings=t.booking.watch===key?t.booking.paid-last.total-t.booking.penalty:0
    const prediction=t.outlooks?.find(x=>x.basis===key)?.forecast
    const note=prediction?.reason||(!prediction?'Insufficient data':
      'Estimated '+cash(prediction.low)+'–'+cash(prediction.high)+' on '+prediction.date+
      ' · Average error '+cash(prediction.mae)+' over '+prediction.trials+' historical checks. No guarantee.')
    return `<h3>${esc(key)} · ${cash(last.total)}</h3><p>Lowest recorded ${cash(low.total)} · ${date(low.time)}<br>Same day last year: ${prior?cash(prior.total):'No observation'} <br>Outlook: ${esc(note)}<br>${esc(last.terms)}</p>${chart}
      ${savings>0?empty('Potential savings after entered penalties: '+cash(savings)+'. Recheck eligibility before rebooking.'):''}
      ${series.map(o=>`<div class="line">${date(o.time)} · ${esc(o.source)} <b>${cash(o.total)}</b></div>`).join('')}`
  }).join('')
}
function advisor(t){
  const b=t.booking
  return group('Private research · '+esc(t.research),
    btn('Refresh','refresh','soft')+btn('Restart','restart','soft')+btn('Stop','stop','soft')+
    `<p>${esc(t.report.summary)}</p>`+(t.report.sources||[]).map(x=>`<p>${esc(x.title)} · ${esc(x.notes)} · ${source(x.source)} · ${date(x.checked)}</p>`).join(''),true)+
    group('Compare supplier offers',rows([...t.offers].sort((a,b)=>net(a)-net(b)),o=>`<article><h3>${esc(o.supplier)} · ${cash(net(o))}</h3><p>${esc(o.description)} · Fees ${cash(o.fees)}<br>${esc(o.departure)} · ${esc(o.origin)} · Ground ${cash(o.transfer||0)} · Credit ${cash(o.credit||0)} ${esc(o.loyalty)}<br>${esc(o.benefits)}<br>${esc(o.terms)}</p>${btn('Use in proposal','copyOffer','soft',t.offers.indexOf(o))}</article>`)+
      form('offer','<label>Supplier<input name="supplier" required list="companies"><datalist id="companies">'+state.suppliers.map(o=>`<option value="${esc(o.title)}"></option>`).join('')+'</datalist></label>'+
      field('price','Base USD','number','',true)+field('fees','Fees USD','number')+field('benefits','Benefits')+field('origin','Airport')+field('departure','Departure date','date')+
      field('transfer','Ground transport USD','number')+field('credit','Confirmed reward credit USD','number')+field('loyalty','Rewards used')+area('description','Components and dates')+area('terms','Refunds and cancellation'),'Record offer'),true)+
    group('Price history & rebooking',history(t)+form('observe',field('basis','Comparable reference','text',b.watch,true)+field('source','Source','text','',true)+area('terms','Dates, occupancy, room, fees and terms (leave blank to reuse)')+field('total','All-in USD','number','',true),'Log price'))+
    group('Manage reservation',form('extract','<label>Selected confirmation (.eml, PDF, text)<input type="file" name="file" accept=".eml,.pdf,.txt" required></label>','Extract for review')+form('booking',select('status','Status',['Researching','Booked','Traveling','Completed','Canceled'],t.status)+
      field('confirmation','Supplier confirmation','text',b.confirmation)+area('itinerary','Client itinerary',b.itinerary)+field('deadline','Final payment date','date',b.deadline)+
      field('balance','Client balance USD','number',b.balance)+field('cancel','Cancellation cutoff','date',b.cancel)+field('paid','Original total USD','number',b.paid)+
      field('watch','Feed reference','text',b.watch)+field('target','Target price','number',b.target)+field('penalty','Rebooking penalties USD','number',b.penalty)+
      area('group','Travelers and individual expenses · private',b.group)+area('notes','Agent notes',b.notes),'Update reservation'))+
    group('Timeline & follow-ups',t.timeline.map(x=>`<p>${date(x.time)} · ${esc(x.event)}</p>`).join('')+form('task',field('title','Task','text','',true)+field('date','Due','date','',true),'Schedule follow-up')+btn('Erase inquiry','erase','soft'))
}
function tripView(t){
  return btn('← Back to list','back','soft')+`<h2>${esc(t.name)} · ${esc(t.status)}</h2>
    <div class="columns"><div>${panel('Trip brief',`<p>${esc(t.choices.join(', '))}</p>${state.agent?`<p>${esc(t.email)} · ${esc(t.phone)} · ${esc(t.referral)}</p>`:''}
    ${Object.entries(t.brief).filter(([,v])=>v).map(([k,v])=>`<div class="line"><b>${esc(k)}</b> ${esc(v)}</div>`).join('')}
    ${t.slot?'<p>Consultation · '+date(t.slot)+'</p>':''}`)}
    ${state.agent?advisor(t):btn('Reuse these details','reuse','soft')}</div><div>
    ${panel('Proposals',rows([...t.quotes].reverse(),q=>quoteCard(t,q),'Waiting for a verified quote.')+(state.agent?form('quote',field('total','Package USD','number','',true)+field('expires','Valid through','date','',true)+area('details','Included services and terms','',true),'Publish proposal'):''))}
    ${panel('Messages',rows(t.messages,m=>`<p><b>${esc(m.sender)}</b> · ${date(m.time)}<br>${esc(m.text)}</p>`)+form('message',area('text','Message','',true),'Send message')+btn('Refresh','refresh','soft'))}
    ${panel('Itinerary & files',`<p>${esc(t.booking.itinerary)}</p><p>${esc(t.booking.confirmation)}</p>${t.booking.deadline?'Balance '+cash(t.booking.balance)+' due '+esc(t.booking.deadline):''}
      ${t.documents.map(d=>`<a class="soft" href="/api/file/${t.id}/${d.id}">${esc(d.name)}</a>`).join('')}
      ${state.agent&&state.settings.uploads?btn('Share document','document','soft'):''}`)}
    ${!state.agent&&state.settings.reviews&&t.status==='Completed'?panel('Your review',form('review',area('review','Public testimonial · no personal details',t.review,true),'Submit for approval')):''}
    </div></div>`
}


function rememberForm(){
  const form=$('[data-op="options"]')
  if(form)Object.assign(draft.brief,Object.fromEntries(new FormData(form)))
  save()
}
async function ask(text){
  if(draft.history.at(-1)?.[1]==='Checking trip details…')return
  const current=draft
  rememberForm()
  draft.history.push(['me',text],['bot','Checking trip details…'])
  draft.results=null
  draft.choices=[]
  if(page!=='plan'&&!openChat)go('plan')
  render()
  let reply
  try{
    reply=await api('ask',{text})
    if(current!==draft)return
    Object.assign(draft.brief,reply.fields)
    draft.brief.preferences=[draft.brief.preferences,text].filter(Boolean).join('\n').slice(-1500)
  }catch(e){reply={reply:e.message}}
  if(current!==draft)return
  draft.history[draft.history.length-1]=['bot',reply.reply+(reply.sources?.length?'\n'+reply.sources.join('\n'):'')]
  save()
  render()
}
function reset(b={}){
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
    case 'theme':document.body.classList.toggle('dark');localStorage.dark=document.body.classList.contains('dark');header();return
    case 'account':rememberForm();return account()
    case 'login':
      state=await api('login',{role:v});active='';openChat=false;modal.close()
      if(v==='logout'){sessionStorage.clear();return location.assign('/')}
      return go('trips')
    case 'menu':return dialog('Menu',nav('home','Home')+nav('plan','Plan a trip')+nav('trips','My trips')+btn('Talk to an advisor','call'))
    case 'call':modal.close();draft.history.push(['bot','Enter your trip details, then choose a phone appointment when you request your quote.']);return go('plan')
    case 'go':rememberForm();return go(v)
    case 'close':return modal.close()
    case 'privacy':return dialog('Privacy & terms','<p>Trip details and attachments are shared with the agency when submitted. Chat text may be processed by a configured AI provider. Avoid sensitive details. Contact your advisor to remove an inquiry. Estimates are subject to confirmation. This site does not take payments or book automatically.</p>')
    case 'refer':case 'share':{
      const url=new URL('/',location.origin)
      url.searchParams.set(a==='share'?'idea':'ref',a==='share'?v:(localStorage.ref||=crypto.randomUUID()))
      await navigator.clipboard.writeText(url.href)
      return notify('Link copied')
    }
    case 'idea':return ask(v)
    case 'reset':active='';return reset()
    case 'collapse':rememberForm();openChat=false;if(page==='plan')return go('home');break
    case 'float':openChat=true;break
    case 'expand':return go('plan')
    case 'attach':rememberForm();return upload(false)
    case 'document':return upload(true)
    case 'detail':draft.index=v;save();openChat=true;return go('detail')
    case 'request':return requestQuote()
    case 'choose':{
      const title=draft.results[v].title
      draft.choices=draft.choices.includes(title)?draft.choices.filter(x=>x!==title):[...draft.choices,title]
      break
    }
    case 'edit':draft.results=null;draft.choices=[];break
    case 'favorite':if(!state.email)return account();await change(a,{title:v});break
    case 'trip':active=v;break
    case 'back':active='';break
    case 'tab':active='';tab=v;break
    case 'clear':case 'stop':case 'restart':await change(a);break
    case 'refresh':state=await api('state');break
    case 'decision':await change(a,{value:v,quote:trip().quotes.at(-1).id});break
    case 'publish':await change(a,{id:v});break
    case 'erase':if(!confirm('Permanently delete this inquiry and its documents?'))return;await change(a);active='';break
    case 'remove':{
      const [key,i]=v.split(':')
      await change(a,{key:key==='allSlots'?'slots':key,value:state[key][i]});break
    }
    case 'reuse':if(confirm('Copy these trip preferences into a new request?'))return reset({...trip().brief,start:'',end:''});return
    case 'copyOffer':{
      const o=trip().offers[v], f=$('[data-op="quote"]')
      f.elements.total.value=net(o).toFixed(2)
      f.elements.details.value=[o.description,o.origin,o.departure,o.benefits,o.loyalty,o.terms].join('\n')
      f.elements.expires.focus();return
    }
  }
  save()
  render()
}
async function submit(f){
  const data=new FormData(f), values=Object.fromEntries(data), op=f.dataset.op
  if(op==='ask')return ask(values.text)
  if(op==='verify'){state=await api('verify',values);return go('trips')}
  if(op==='extract'){
    const result=await api('extract',data)
    const reservation=$('[data-op="booking"]')
    for(const [k,v] of Object.entries(result.fields))reservation.elements[k].value=v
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
    draft.results=await api('options',{brief:draft.brief})
    if(op==='extras'){
      draft.choices=[draft.results[draft.index].title]
      save()
      return go('plan')
    }
    draft.history.push(['bot',draft.results.length?'Review the options and select as many as you like.':'I’ll pass your preferences to the advisor when you request a quote.'])
  }else if(op==='inquiry'){
    if(values.slot==='No call')values.slot=''
    await change(op,{...values,brief:draft.brief,choices:draft.choices.length?draft.choices:['Custom vacation'],ref,attachment:draft.attachment})
    sessionStorage.removeItem('draft')
    draft={brief:{},choices:[],history:[]}
    modal.close()
    active=state.trips[0]?.id||''
    go(state.email?'trips':'home')
    return dialog('Request received','<p>Your advisor can now review the trip. Sign in to see proposal updates. No booking or payment has been made.</p>'+btn('Done','close','primary'))
  }else{
    await change(op,values)
    notify('Saved')
  }
  save()
  render()
}
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-act]')
  if(b)click(b.dataset.act,b.dataset.value).catch(err=>notify(err.message))
})
document.addEventListener('submit',async e=>{
  e.preventDefault()
  const b=e.target.querySelector('button:not([type=button])')
  if(b)b.disabled=true
  try{await submit(e.target)}catch(err){
    if(modal.open){
      modal.querySelector('[role=alert]')?.remove()
      modal.insertAdjacentHTML('beforeend','<p role="alert">'+esc(err.message)+'</p>')
    }else notify(err.message)
  }finally{if(b)b.disabled=false}
})
document.addEventListener('keydown',e=>{
  if(e.target.name==='text'&&e.target.closest('.composer')&&e.key==='Enter'&&!e.shiftKey){
    e.preventDefault()
    e.target.form.requestSubmit()
  }
})
document.addEventListener('input',e=>{
  if(e.target.closest('[data-op=options]'))rememberForm()
  if(e.target.id==='filter'){
    for(const node of e.target.parentNode.querySelectorAll('[data-act=trip]')){
      node.hidden=!node.textContent.toLowerCase().includes(e.target.value.toLowerCase())
    }
  }
})
window.addEventListener('hashchange',render)
document.body.classList.toggle('dark',localStorage.dark==='true')
try{
  state=await api('state')
  render()
  const idea=new URLSearchParams(location.search).get('idea')
  const match=state.library.find(o=>o.title===idea)
  if(match&&page==='home')reset({destination:match.destination,preferences:idea,style:match.style})
  if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')
}catch(e){notify(e.message)}

