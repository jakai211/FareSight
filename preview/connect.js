// Private rehearsal only. Keys never enter draft, db or browser storage.
let access={}
function connectDialog(){
  modal.onclose=()=>{modal.querySelector('[data-op=connectAI]')?.reset()}
  dialog('Connect AI',`<p>Use fictional trips and free-tier keys only. Your message and basic trip fields go to Groq, then to Gemini if Groq fails. Free services may use prompts to improve their models.</p>
   <p>Keys stay in this tab until reload or disconnect. The private server forwards each key only to its provider. Testing sends one sample per key.</p>`+
   form('connectAI',`<label class="wide">Groq key<input name="Groq" type="password" autocomplete="off" maxlength="400"></label>
   <a href="https://console.groq.com/keys" target="_blank" rel="noreferrer">Get Groq key ↗</a>
   <label class="wide">Gemini key<input name="Gemini" type="password" autocomplete="off" maxlength="400"></label>
   <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">Get Gemini key ↗</a>`,'Test and connect')+
   (state.ai?btn('Disconnect','disconnectAI','soft'):''))
}
async function planAI(d,credentials){
  const result=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json','X-FareSight':'1'},
    body:JSON.stringify({...d,access:credentials}),redirect:'error'})
  if(!result.ok)throw Error('Unavailable')
  return result.json()
}
async function connectAI(f,values){
  const next={},failed=[]
  for(const name of ['Groq','Gemini']){
    const key=values[name].trim()
    if(!key)continue
    try{
      const result=await planAI({text:'A Bahamas trip for two.'},{[name]:key})
      if(result.provider!==name)throw Error()
      next[name]=key
    }catch{failed.push(name)}
  }
  if(!modal.open||!f.isConnected)return
  f.reset()
  if(!Object.keys(next).length)throw Error(failed.length?failed.join(' and ')+' did not respond. Check the key and free quota.':'Enter at least one key.')
  access=next
  state.ai=true
  modal.close()
  render()
  notify(Object.keys(next).join(' + ')+' connected'+(failed.length?' · '+failed.join(', ')+' unavailable':''))
}
