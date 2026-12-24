// The generated bundle appends static files and fixed provider endpoints.
const json=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store'}})
const keys=['origin','destination','party','budget','start','end','style','purpose','priority']
function fields(obj){
  const out={}
  for(const k of keys){
    const v=obj?.[k]
    if(!['string','number'].includes(typeof v)||!String(v).trim())continue
    if(['party','budget'].includes(k)&&!/^\d{1,8}$/.test(v))continue
    if(['start','end'].includes(k)&&!/^\d{4}-\d\d-\d\d$/.test(v))continue
    out[k]=String(v).slice(0,80)
  }
  return out
}
export async function planner(request,providers){
  if(!request.headers.get('oai-authenticated-user-id'))return json({},401)
  if(request.method!=='POST'||request.headers.get('X-FareSight')!=='1'||
    request.headers.get('Origin')!==new URL(request.url).origin)return json({},403)
  const raw=await request.text()
  if(raw.length>12000)return json({},413)
  let body
  try{body=JSON.parse(raw)}catch{return json({},400)}
  if(!body?.text||typeof body.text!=='string')return json({},400)
  for(const [name,url,model] of providers){
    const key=body.access?.[name]
    if(typeof key!=='string'||!/^[-A-Za-z0-9_.]{15,400}$/.test(key))continue
    try{
      const response=await fetch(url,{method:'POST',redirect:'error',signal:AbortSignal.timeout(16000),
        headers:{'Content-Type':'application/json',Authorization:'Bearer '+key},
        body:JSON.stringify({model,max_tokens:1100,response_format:{type:'json_object'},messages:[
         {role:'system',content:'You are FareSight, a travel intake assistant. Today is '+new Date().toISOString().slice(0,10)+'. Return JSON with a short conversational reply in reply. Ask for the next missing trip detail. Include only explicitly supplied changes as top-level fields destination, origin, party (total count), start, end (YYYY-MM-DD), style (Resort, Hotel, Cruise or Adventure), budget (USD total digits). Leave ambiguous dates out. Never claim availability, booking, research, prices or legal advice.'},
         {role:'user',content:JSON.stringify({current:fields(body.brief),message:body.text.slice(0,2000)})}
        ]})})
      if(!response.ok)continue
      const data=JSON.parse((await response.json()).choices[0].message.content)
      if(typeof data?.reply==='string'&&data.reply.trim())return json({provider:name,fields:fields(data),reply:/[$€£]|\b(?:usd|dollars?)\b/i.test(data.reply)?'Your advisor will confirm prices by phone or email.':data.reply.slice(0,900)})
    }catch{}
  }
  return json({},503)
}
export default {async fetch(request){
  const path=new URL(request.url).pathname
  if(path==='/api/plan')return planner(request,providers)
  const asset=files[path==='/'?'/index.html':path]
  if(!asset)return new Response('Not found',{status:404})
  return new Response(Uint8Array.from(atob(asset[1]),c=>c.charCodeAt(0)),{headers:{
    'Content-Type':asset[0],'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
    'Content-Security-Policy':"default-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' https: data:; style-src 'self' 'unsafe-inline'; base-uri 'none'; form-action 'self'"
  }})
}}
