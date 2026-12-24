import assert from 'node:assert/strict'
import fs from 'node:fs'
const dummy=()=>{}
const dom={main:{},header:{},aside:{},dialog:{close:dummy,showModal:dummy},'#toast':{}}
globalThis.document={querySelector:s=>dom[s],addEventListener:dummy,body:{classList:{toggle:dummy,contains:()=>false}}}
globalThis.location={hash:'#plan',search:''}
globalThis.window={addEventListener:dummy,scrollTo:dummy}
const saved={}
globalThis.localStorage=globalThis.sessionStorage={getItem:k=>saved[k],setItem:(k,v)=>saved[k]=v}
const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor
const source=fs.readFileSync(process.argv[2]+'/site.js','utf8')
await new AsyncFunction('assert',source+`
await ask("My wife and I want an adults-only, all-inclusive honeymoon in Aruba from March 13–20, 2027, flying from Newark. We want a beachfront resort, romantic atmosphere and a total budget of $5,000.")
assert.deepEqual(draft.brief.required.split(', ').sort(),['Adults only','All inclusive','Beachfront'])
await ask("Two adults flying from Newark to Orlando, Florida, March 13–20, 2027. Hotel and flights with a total budget of $3,000.")
assert.equal(draft.brief.destination,'Orlando')
assert.equal(draft.brief.style,'Hotel')
assert.equal(draft.brief.required,'')
assert(!draft.brief.preferences)
assert(!main.innerHTML.includes('Groq'))
assert.equal(new Set(dailyStays(state.library).map(o=>o.destination)).size,6)
draft={brief:{},history:[],choices:[]}
await ask("We're flying from Newark to the Bahamas November 6–13, 2027. Two adults and two kids ages 7 and 12. We want a beachfront resort with a water park. Our total budget is $6,000.")
assert.equal(draft.brief.origin,'Newark')
assert.equal(draft.brief.party,'4')
assert.equal(draft.brief.start,'2027-11-06')
assert.equal(draft.brief.end,'2027-11-13')
assert.equal(draft.brief.ages,'7, 12')
assert.equal(draft.brief.style.toLowerCase(),'resort')
let family=ranked(await api('options',{brief:draft.brief}),draft.brief)
assert(family[0].tags.includes('water'))
assert(family.every(x=>!x.tags.includes('couples')&&!x.total&&!x.nightly))
draft.flights=await api('routes',{brief:draft.brief})
draft.results=family
assert(flightIdeas().includes('Orlando'))
assert(!flightIdeas().includes('$'))
assert(!JSON.stringify(draft.flights).includes('Airfare'))
assert(options().includes('Why it fits'))
assert(story(family.find(o=>o.title.includes('Margaritaville'))).includes('four-foot minimum'))
await click('useRoute','0')
assert.equal(draft.brief.destination,'Orlando')
await click('firstChoice')
assert.equal(draft.brief.destination,'Bahamas')
draft.brief.budget=''
assert.equal(flightIdeas(),'')
await ask('Make that five people')
assert.equal(draft.brief.party,'5')
assert.equal(draft.brief.destination,'Bahamas')
reset()
await ask('A honeymoon in the Bahamas for two flying from JFK in November 2027')
assert.equal(draft.brief.start,'2027-11-01')
assert(draft.brief.flexibility.includes('provisional'))
assert.equal(draft.brief.ages,'Adults only')
draft.brief.style='Flexible'
draft.results=ranked(await api('options',{brief:draft.brief}),draft.brief)
assert(draft.results[0].tags.includes('romance'))
assert(!options().includes('$'))
assert(!compare().includes('$'))
await click('walkthrough')
assert(state.agent)
assert(trip().plans.length===2)
const plan={start:'2027-11-01',end:'2027-11-08',party:4}
assert.deepEqual(allowances(plan,{taxes:true,total:1000}),{ground:260,food:1820,activities:980})
assert.equal(allowances(plan,{taxes:false,total:1000}).tax,150)
const captured=parseOffer(['Supplier: Test','Total: $2,700.50','Taxes: $150','Transfers: 80','Airport: JFK'].join(String.fromCharCode(10)))
assert.equal(captured.price,'2700.50')
assert.equal(captured.fees,'')
assert.equal(captured.transfer,'')
assert.equal(captured.origin,'JFK')
const id=active
assert(demoRecords.length>=41)
await change('package',{supplier:'Secret Offer',air:900,stay:2000,tax:60,ground:90,credit:50,evidence:'Case A',departure:'2030-11-06',returnDate:'2030-11-13',verified:true})
await change('trackOffer',{index:trip().offers.length-1})
assert.equal(trip().observations.at(-1).total,3000)
assert(tripView(trip()).includes('planning costs'))
await change('quote',{total:3800,expires:'2030-12-01',details:'Pool access'})
await change('quote',{option:trip().choices[1],total:4000,expires:'2030-12-01',details:'Second property'})
state=await api('login',{role:'client'})
assert(!JSON.stringify(state.trips).includes('Secret Offer'))
assert(!state.trips[0].quotes[0].total)
assert(!tripView(state.trips[0]).includes('3,800'))
await change('decision',{value:'Accepted',quote:state.trips[0].quotes[0].id})
assert.equal(state.trips[0].status,'Accepted')
assert.equal(state.trips[0].quotes[1].decision,'Not selected')
`)(assert)
console.log('Traveler, honeymoon, role switch, private pricing and approval passed')
