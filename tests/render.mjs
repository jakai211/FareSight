import fs from 'node:fs'
import assert from 'node:assert/strict'
if(!globalThis.navigator)globalThis.navigator={language:"en-US"}
const dummy=()=>{}
const main={},header={},aside={},modal={close:dummy,showModal:dummy}
const dom={main,header,aside,dialog:modal,'#toast':{}}
globalThis.document={querySelector:s=>dom[s],addEventListener:dummy,body:{classList:{toggle:dummy,contains:()=>false}}}
globalThis.location={hash:'',search:''}
globalThis.window={addEventListener:dummy}
globalThis.localStorage={}
globalThis.sessionStorage={getItem:()=>null}
let sample={public:true,style:'resort',title:'Test resort',source:'Sample',notes:'Pool',total:1200}
let mock={email:'',demo:true,favorites:[],library:[sample],trips:[],testimonials:[],settings:{brand:'FareSight',uploads:true,sharing:true}}
globalThis.fetch=async()=>({ok:true,json:async()=>mock})
const source=fs.readFileSync('web/site.js','utf8')
const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor
await new AsyncFunction('assert','sample',source+`
assert(main.innerHTML.includes('Where to'))
assert(art("Bahamas","resort","The Cove at Atlantis").includes("propertyPhoto"))
assert(art("Aruba","resort","Unlisted").includes("destination photo"))
assert.equal((gallery({title:'Aruba Marriott Resort & Stellaris Casino'}).match(/<img/g)||[]).length,2)
const family=reviseRequest('two adults and an infant 8 months old on my lap, two rooms',{}, {})
assert.equal(family.rooms,'2')
assert.equal(family.ages,'0')
assert.equal(family.seating,'On lap')
assert.equal(family.party,'3')
assert.equal(reviseRequest('nonstop is optional, need all-inclusive',{required:'Nonstop'},{}).required,'All inclusive')
assert.equal(reviseRequest('Florida',{destination:'Palm Beach'},{}).destination,'Palm Beach, Florida')
assert.equal(reviseRequest('we need a water park',{},{}).required,'Water park')
assert.equal(reviseRequest('we would love a water park',{},{}).required,'')
const airfare=recommendation({brief:{budget:'5000'},flights:{mode:'indicative',requested:[{title:'A',origin:'EWR',arrival:'NAS',parts:{Airfare:1200},airOnly:true}]}})
assert(airfare.includes('3,800')&&!airfare.includes('NaN')&&!airfare.includes('Modeled trip'))
const weekend=clarified('I want to go to santo domimgo to see my favorite baseball team, End of january 23th - 25th Just me and a friend',{}, {})
assert.equal(weekend.destination,'Santo Domingo')
assert.equal(weekend.ages,'Adults only')
assert.equal(weekend.party,'2')
assert.equal(weekend.start,weekend.assumedYear+'-01-23')
assert.equal(weekend.end,weekend.assumedYear+'-01-25')
assert(weekend.preferences.includes('Baseball'))
assert.equal(clarified('just me',{},{}).party,'1')
assert.equal(clarified('my family of four',{ages:'Adults only'},{}).confirmParty,true)
const base={origin:"EWR",destination:"Aruba",start:"2031-01-01",end:"2031-01-08",party:"2"}
retainDates(base,[{title:"Stay",estimate:{amount:3400}}])
assert.equal(dateGraph(),"")
retainDates({...base,start:"2031-01-02",end:"2031-01-09"},[{title:"Stay",estimate:{amount:3200}}])
assert(dateGraph().includes("Lowest checked"))
assert(dateGraph().includes("pickDates"))
retainDates({...base,party:"4"},[])
assert.equal(dateGraph(),"")
draft.brief={destination:'Bahamas'}
location.hash='#plan'
render()
assert(main.innerHTML.includes('Find options'))
draft.results=[sample]
draft.index=0
render()
assert(main.innerHTML.includes('Test resort'))
location.hash='#detail'
render()
assert(main.innerHTML.includes('Customize'))
location.hash='#trips'
active='x'
state.trips=[{id:'x',brief:draft.brief,choices:['Example'],booking:{},name:'<test>',tasks:[],messages:[],documents:[],quotes:[],observations:[],offers:[],timeline:[],report:{}}]
state.email='guest@example.test'
render()
assert(main.innerHTML.includes('&lt;test&gt;'))
assert(!main.innerHTML.includes('Private research'))
Object.assign(state,{agent:true,suppliers:[],ledger:[],allSlots:[],slots:[],alerts:[],knowledge:[]})
render()
assert(main.innerHTML.includes('Private research'))
Object.assign(state,{owner:true,team:[{email:'a@example.test',active:true}],teamLog:[]})
render()
assert(main.innerHTML.includes('Assigned advisor'))
active=''
tab='Advisors'
render()
assert(main.innerHTML.includes('Reset authenticator'))
assert(main.innerHTML.includes('a@example.test'))
assert.equal((gallery({title:'Example',photos:['one','two']}).match(/<img/g)||[]).length,2)
for(const key of ['Overview','Calendar','Inquiries','Finances','Settings','Knowledge','Suppliers','Templates','Status']){
 tab=key
 render()
 assert(main.innerHTML.includes('Advisor workspace'))
}
`)(assert,sample)
