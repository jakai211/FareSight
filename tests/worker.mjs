import assert from 'node:assert/strict'
import {planner} from '../preview/worker.mjs'
const providers=[['Groq','https://example.test/a','a'],['Gemini','https://example.test/b','b']]
const origin='https://demo.test'
const access={Groq:'fake-primary-00000',Gemini:'fake-secondary-00000'}
const headers={Origin:origin,'X-FareSight':'1','oai-authenticated-user-id':'demo'}
const send=h=>planner(new Request(origin+'/api/plan',{method:'POST',headers:h,body:JSON.stringify({
  text:'Make it four',brief:{destination:'Bahamas',email:'private@example.test'},access
})}),providers)
let calls=0
globalThis.fetch=async(url,opts)=>{
  calls++
  assert(!opts.body.includes('private@example.test'))
  assert(!opts.body.includes('fake-'))
  assert(opts.body.includes('Bahamas'))
  assert.equal(opts.redirect,'error')
  assert.equal(opts.headers.Authorization,'Bearer '+(url.endsWith('/a')?access.Groq:access.Gemini))
  if(url.endsWith('/a'))return new Response('',{status:429})
  return Response.json({choices:[{message:{content:'{"party":4,"reply":"What dates?","total":2}'}}]})
}
assert.equal((await send({})).status,401)
assert.equal((await send({...headers,Origin:'https://other.test'})).status,403)
assert.equal(calls,0)
assert.deepEqual(await (await send(headers)).json(),{provider:'Gemini',fields:{party:'4'},reply:'What dates?'})
assert.equal(calls,2)
globalThis.fetch=async()=>{throw Error('offline')}
assert.equal((await send(headers)).status,503)
console.log('Worker identity, origin, fallback and field isolation passed')
