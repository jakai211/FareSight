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
const id=active
assert(tripView(trip()).includes('planning costs'))
await change('quote',{total:3800,expires:'2030-12-01',details:'Pool access'})
state=await api('login',{role:'client'})
assert(!state.trips[0].quotes[0].total)
assert(!tripView(state.trips[0]).includes('3,800'))
await change('decision',{value:'Accepted',quote:state.trips[0].quotes[0].id})
assert.equal(state.trips[0].status,'Accepted')
`)(assert)
console.log('Traveler, honeymoon, role switch, private pricing and approval passed')
