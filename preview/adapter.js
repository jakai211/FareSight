// Browser-local fictional records. Optional hosted planner is isolated from this database.
const clock=()=>new Date().toISOString()
const db=JSON.parse(localStorage.getItem('sample')||'null')||{
 trips:[],knowledge:demoRecords,suppliers:[{title:'Atlas Holidays',notes:'Family vacations'},{title:'Horizon Travel',notes:'Cruises'}],
 slots:[2,5,8].map(n=>new Date(Date.now()+n*86400000).toISOString().slice(0,10)+'T15:00'),
 settings:{brand:'FareSight',appointments:true,reviews:true,sharing:true},ledger:[],alerts:[]
}
if((db.directoryVersion||0)<2){
 db.knowledge=[...demoRecords,...db.knowledge.filter(o=>!o.demo&&!o.directory)]
 db.directoryVersion=2
}
if(db.directoryVersion===2){
 db.knowledge.push(...demoRecords.slice(27).filter(o=>!db.knowledge.some(k=>k.title===o.title)))
 db.directoryVersion=3
}
if(db.directoryVersion===3){
 db.knowledge.push(...demoRecords.slice(41).filter(o=>!db.knowledge.some(k=>k.title===o.title)))
 db.directoryVersion=4
}
db.templates??=[]
db.promotions??=[]
db.settings.uploads=false
const available=()=>db.knowledge.filter(o=>o.public&&!(db.settings.disabled||[]).some(k=>k.toLowerCase()===o.style.toLowerCase()))
function view(){
 localStorage.setItem('sample',JSON.stringify(db))
 const current=structuredClone({...db,preview:true,demo:true,email:db.agent?'advisor@example.test':db.client?'guest@example.test':'',agent:!!db.agent,
 library:available(),favorites:db.saved||[],allSlots:db.slots,slots:db.slots.filter(x=>x>clock()&&!db.trips.some(t=>t.slot===x)),testimonials:db.trips.filter(x=>x.published).map(x=>x.review),trips:db.agent||db.client?db.trips:[]})
 if(!db.agent){
   delete current.routeSearch
   current.library=current.library.map(publicIdea)
   for(const k of ['suppliers','knowledge','ledger','promotions','templates','alerts'])delete current[k]
   current.trips=current.trips.map(t=>({
    id:t.id,name:t.name,brief:t.brief,slot:t.slot,choices:t.choices,status:t.status,review:t.review,created:t.created,
    messages:t.messages,documents:[],booking:{itinerary:t.booking.itinerary,deadline:t.booking.deadline,confirmation:t.booking.confirmation},
    quotes:t.quotes.map(({id,decision,details,expires,option})=>({id,decision,details,expires,option}))
   }))
 }
 return current
}
function publicIdea({destination,area,title,style,notes,tags,directory}){
 return {destination,area,title,style,notes,tags,directory}
}
function summary(t){
 const entries=db.knowledge.filter(o=>t.choices.includes(o.title))
 return {summary:'Review '+t.choices.join(', ')+'. Check occupancy, taxes, transport, meal plans and cancellation fees. Suppliers: '+db.suppliers.map(s=>s.title).join(', '),sources:entries,checked:clock()}
}
async function demo(path,d={}){
 if(path==='login'){db.agent=d.role==='agent';db.client=d.role==='client'}
 if(path==='assistant'){
   if(d.mode==='message'&&d.id){
     const x=db.trips.find(t=>t.id===d.id)
     return {text:'Hi! I’m checking in about '+x.brief.destination+' for '+x.brief.party+' travelers on '+x.brief.start+'. '+(x.status==='Booked'?'Please check your itinerary and let me know if anything has changed.':'Are your dates still flexible? I can review pricing by phone or email.')}
   }
   if(d.mode==='message')return {text:'Hi! Are there any dates or preferences you’d like to change before I check the latest offers?'}
   const activeTrips=db.trips.filter(running)
   return {text:activeTrips.length+' active trips. '+db.alerts.length+' recent updates.\n'+activeTrips.map(t=>t.name+' · '+t.brief.destination+' · '+t.status+' · '+t.brief.start).join('\n')}
 }
 if(path==='ask'){
  if(/homework|write (?:me )?(?:an? )?(?:song|essay|poem)|tell me a joke|python code/i.test(d.text))return {fields:{},refused:true}
  if(typeof access!=='undefined'&&Object.keys(access).length){
    try{return await planAI(d,access)}catch{}
  }
  const text=d.text.toLowerCase(),fields={}
  const dest=available().find(o=>text.includes(o.destination.toLowerCase()))
  if(dest)fields.destination=dest.destination
  if(text.includes('anywhere'))fields.destination='Anywhere'
  const count=text.match(/(?:for |family of |group of )(\d+|four|two|three|five|six)\b/)?.[1]
  if(count)fields.party=({two:2,three:3,four:4,five:5,six:6})[count]||count
  const style=['resort','cruise','hotel','adventure'].find(s=>text.includes(s))
  if(style)fields.style=style
  return {fields,reply:'Check the details below. This preview uses sample vacations. Try the Bahamas, Jamaica, Greece, Mexico or Switzerland.'}
 }
 if(path==='routes'){
   const result=previewFlights(d.brief)
   db.routeSearch={...result,snapshot:crypto.randomUUID(),original:d.brief.destination}
   return {mode:result.mode,airports:result.airports,snapshot:db.routeSearch.snapshot,items:result.items.map(({parts,...item})=>item)}
 }
 if(path==='discover'){
  const b=d.brief,q=b.destination.toLowerCase().replace(/^the /,'')
  const must=(b.required||'').split(', ').filter(Boolean).map(x=>({'Family friendly':'family','Adults only':'adult','All inclusive':'inclusive','Water park':'waterpark','Beachfront':'beachfront'})[x]||x)
  const interests=(b.interests||'').split(' ')
  const blocked=b.event||b.strict==='Strict'&&b.budget||b.accessible||b.minTemp||b.lowHumidity||b.dry||b.domestic||b.shortFlight
  const items=blocked?[]:previewAreas.filter(r=>{
    if(![r.area.toLowerCase(),r.destination.toLowerCase(),'anywhere','open',r.gateway.toLowerCase()].includes(q))return false
    if(r.tags.includes('cruise')!==(b.style==='Cruise'))return false
    if(interests.includes('warm')&&!['AW','Jamaica','Aruba','Mexico','Dominican Republic','Puerto Rico'].includes(r.destination))return false
    if((b.avoid||'').toLowerCase().split(/, */).some(x=>x&&[r.area.toLowerCase(),r.destination.toLowerCase(),...r.tags].includes(x)))return false
    return !must.length||r.verified.some(set=>must.every(t=>set.includes(t))&&(!set.includes('adult')||b.ages==='Adults only'))
  }).sort((a,c)=>interests.filter(t=>c.tags.includes(t)).length-interests.filter(t=>a.tags.includes(t)).length)
  .slice(0,6).map(({verified,...r})=>({...r,title:r.area+', '+r.destination,why:r.notes,checks:['Practice preview · verify with your advisor']}))
  const token=crypto.randomUUID()
  db.areaSearch={token,items}
  return {token,items,message:items.length?'':'This preview can’t verify those requirements. Ask your advisor to research your trip.'}
 }
 if(path==='options'){
  const b=d.brief,n=(Date.parse(b.end)-Date.parse(b.start))/86400000
  if(!(n>0)||!Number.isInteger(+b.party)||+b.party<1||+b.party>200||b.start<clockDay()||(b.budget&&!(+b.budget>0)))throw Error('Check dates and travelers.')
  return available().filter(x=>{
   const dest=b.destination.toLowerCase().replace(/^the /,'')
   if(!['anywhere','open',x.destination.toLowerCase(),x.area?.toLowerCase()].includes(dest))return false
   const required=b.required||'',tags=x.tags||[]
   if(required.includes('Water park')&&!tags.includes('waterpark')&&!(tags.includes('water')&&/\bwater ?park\b/i.test(x.notes)))return false
   if(required.includes('All inclusive')&&!tags.includes('inclusive'))return false
   if(required.includes('Family friendly')&&!tags.includes('family'))return false
   if(required.includes('Adults only')&&!tags.some(t=>['adult','couples'].includes(t)))return false
   if(required.includes('Beachfront')&&!/beachfront|oceanfront beach/i.test(x.notes))return false
   if(x.tags?.includes('adult')&&b.ages.toLowerCase()!=='adults only')return false
   if(x.tags?.includes('couples')&&(+b.party!==2||b.ages.toLowerCase()!=='adults only'))return false
   if(x.title==='Canaves Oia Suites'&&b.ages.toLowerCase()!=='adults only')return false
   return b.style==='Flexible'||b.style.toLowerCase()===x.style.toLowerCase()
  }).map(publicIdea)
 }
 if(path!=='do')return view()
 const now=clock(),t=db.trips.find(x=>x.id===d.id)
 switch(d.op){
 case 'inquiry':{
 if(!d.consent)throw Error('Confirm permission to continue.')
 if(d.slot&&(!d.phone||!view().slots.includes(d.slot)))throw Error('Select an available time and enter a fictional phone number.')
 const id=crypto.randomUUID()
 const lead={...d,id,created:now,status:'New inquiry',offers:[],quotes:[],timeline:[{time:now,event:'Inquiry created'}],messages:[],documents:[],observations:[],tasks:[],booking:{},research:'Sample report'}
 if(d.snapshot&&db.routeSearch?.snapshot===d.snapshot){
   lead.flights=db.routeSearch
   lead.originalDestination=db.routeSearch.original
 }
 if(d.areaToken&&d.areaToken===db.areaSearch?.token)lead.areas=db.areaSearch.items.filter(x=>d.choices.includes(x.title)).map(x=>({...x,evidence:[],airport:x.gateway}))
 lead.report=summary(lead)
 lead.plans=db.knowledge.filter(x=>x.directory&&d.choices.includes(x.title)).map(x=>({title:x.title,parts:sampleParts(x,d.brief)||{},source:x.source}))
 db.trips.unshift(lead)
 db.alerts.unshift({trip:id,event:'New inquiry',time:now});break}
 case 'favorite':db.saved=db.saved||[];db.saved.includes(d.title)?db.saved.splice(db.saved.indexOf(d.title),1):db.saved.push(d.title);break
 case 'supplier':db.suppliers.push(d);break
 case 'template':db.templates.push(d);break
 case 'promotion':db.promotions.push(d);break
 case 'record':db.ledger.push({...d,total:+d.total});break
 case 'slot':db.slots.push(d.slot);break
 case 'settings':db.settings={...d,disabled:categoryList.filter(k=>d['hide'+k]),uploads:false};break
 case 'remove':db[d.key]=db[d.key].filter(x=>JSON.stringify(x)!==JSON.stringify(d.value));break
 case 'clear':db.alerts=[];break
 case 'entry':if(!d.verified)throw Error('Confirm your source first.');db.knowledge.push({...d,checked:now});break
 case 'offer':t.offers.push({...d,price:+d.price,fees:+d.fees,transfer:+d.transfer,credit:+d.credit});break
 case 'observe':{
   const prev=t.observations.filter(o=>o.basis===d.basis).at(-1)
   if(prev&&d.terms&&prev.terms!==d.terms)throw Error('Terms changed. Use another reference.')
   t.observations.push({...d,terms:d.terms||prev?.terms||'',total:+d.total,time:now})
   if(!['Canceled','Completed','Traveling'].includes(t.status)&&(t.status!=='Booked'||t.booking.cancel>clockDay())&&
    ((prev&&prev.total>d.total&&prev.total-d.total>=Number(t.booking.threshold||0))||(+t.booking.target>0&&+d.total<=+t.booking.target)))db.alerts.unshift({trip:t.id,event:'Review price drop',time:now})
   break}
 case 'package':{
   const parts=Object.fromEntries(Object.keys(costLabels).map(k=>[k,+d[k]||0]))
   if(Object.values(parts).some(x=>x<0||!Number.isFinite(x)||x!==Number(x.toFixed(2))))throw Error('Check USD amounts.')
   if(!d.verified||!d.supplier?.trim()||!d.evidence?.trim()||!d.departure||!d.returnDate||packageSum(parts)<=0||d.departure>=d.returnDate||d.valid&&d.valid<clockDay())throw Error('Check dates, total and verification.')
   t.offers.push({...d,parts,price:packageSum(parts)+parts.credit-parts.ground-parts.tax,fees:parts.tax,transfer:parts.ground,credit:parts.credit,time:now})
   break
 }
 case 'trackOffer':{
   const o=t.offers[d.index],basis='Offer '+(d.index+1)+' · '+o.supplier.slice(0,90)
   if(t.observations.some(x=>x.basis===basis)||net(o)<=0)throw Error('Check the amount or use the existing price history.')
   t.observations.push({basis,total:net(o),time:now,source:o.supplier,terms:[o.origin,o.departure,o.returnDate,o.description,o.benefits,o.terms].join(' | ')})
   t.booking.watch||=basis
   break
 }
 case 'quote':{
   if(!+d.total||d.expires<clockDay()||['Booked','Traveling','Completed','Canceled'].includes(t.status))throw Error('Check total, status and expiry.')
   for(const q of t.quotes)if(q.decision==='Pending'&&(q.option||'')===(d.option||''))q.decision='Replaced'
   t.quotes.push({...d,id:crypto.randomUUID(),decision:'Pending',time:now})
   t.status='Quote ready';break
 }
 case 'decision':{
   const q=t.quotes.find(x=>x.id===d.quote)
   if(!q||q.decision!=='Pending'||q.expires<clockDay()||t.status!=='Quote ready')throw Error('Proposal no longer current.')
   q.decision=d.value
   if(d.value==='Accepted'){
     for(const other of t.quotes)if(other.decision==='Pending')other.decision='Not selected'
     t.status='Accepted'
   }else if(!t.quotes.some(x=>x.decision==='Pending'&&x.expires>=clockDay()))t.status='Declined'
   break
 }
 case 'draft':t.draft=d.text;break
 case 'message':if(db.agent)t.draft='';t.messages.push({sender:db.agent?'Advisor':'Traveler',text:d.text,time:now});break
 case 'booking':if(d.status==='Booked'&&!d.confirmation)throw Error('Enter a fictional confirmation.');t.booking={...d,payment:''};t.status=d.status;break
 case 'member':(t.people??=[]).push({label:d.label,cost:+d.cost,settled:+d.settled});break
 case 'removeMember':t.people.splice(d.index,1);break
 case 'task':t.tasks.push(d);break
 case 'toggleTask':t.tasks[d.index].done=!t.tasks[d.index].done;break
 case 'publish':t.published=!t.published;break
 case 'review':t.review=d.review;t.published=false;break
 case 'erase':db.trips=db.trips.filter(x=>x!==t);db.alerts=db.alerts.filter(x=>x.trip!==d.id);break
 case 'restart':if(t.report)(t.researchHistory??=[]).push(t.report);t.report=summary(t);t.research='Sample report';break
 case 'stop':t.research='Stopped';break
 }
 if(t)t.timeline.push({time:now,event:d.op})
 return view()
}

function previewFlights(b){
 const {areas,offsets,arrivals}=flightData
 const from=b.origin.toLowerCase().trim(),code=from.toUpperCase()
 const area=Object.entries(areas).find(([k,v])=>k.toLowerCase()===from||v.includes(code)||(['nyc','queens','brooklyn'].includes(from)&&k==='New York'))
 const airports=area?(area[1].includes(code)?[code,...area[1].filter(x=>x!==code)]:area[1]):[]
 const items=[],requested=[],target=b.destination.toLowerCase().replace(/^the /,'')
 for(const origin of airports){
   if(offsets[origin]===undefined)continue
   for(const [arrival,destination] of Object.entries(arrivals)){
     if(airports.includes(arrival)||arrival==='HND')continue
     for(const o of available()){
       if(!o.directory||o.destination!==destination||!['hotel','resort'].includes(o.style))continue
       if(['HNL','OGG'].includes(arrival)&&o.area!==(arrival==='OGG'?'Maui':'Waikiki'))continue
       if(o.tags.includes('adult')&&b.ages.toLowerCase()!=='adults only')continue
       if(['JTR','CFU'].includes(arrival)&&o.area!==(arrival==='JTR'?'Santorini':'Corfu'))continue
       if(b.style!=='Flexible'&&b.style.toLowerCase()!==o.style)continue
       if(o.tags.includes('couples')&&(+b.party!==2||b.ages.toLowerCase()!=='adults only'))continue
       if(arrival==='JTR'&&b.ages.toLowerCase()!=='adults only')continue
       const parts=sampleParts(o,b,o.air+offsets[origin])
       const match=[destination.toLowerCase(),o.area.toLowerCase()].includes(target)
       if(!parts||!match&&Object.values(parts).reduce((a,b)=>a+b,0)>+b.budget)continue
       ;(match?requested:items).push({origin,arrival,destination,title:o.title,style:o.style,tags:o.tags,parts})
     }
   }
 }
 items.sort((a,b)=>a.parts.Airfare-b.parts.Airfare||Object.values(a.parts).reduce((x,y)=>x+y,0)-Object.values(b.parts).reduce((x,y)=>x+y,0))
 requested.sort((a,b)=>a.parts.Airfare-b.parts.Airfare)
 return {mode:'sample',airports,items,requested}
}
