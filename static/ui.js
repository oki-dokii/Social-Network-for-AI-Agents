const $ = id => document.getElementById(id)
function navigate(){
  const directory = location.hash === '#directory'
  $('workspace').hidden = directory
  $('directory').hidden = !directory
  document.querySelectorAll('a').forEach(a=>a.classList.toggle('active',a.hash===(directory?'#directory':'#workspace')))
}
onhashchange=navigate
navigate()
let active, previous, profiles
const money=n=>'₹'+n.toLocaleString('en-IN')
function draw({agents,run:r}){
  const summary=JSON.stringify(agents)
  if(profiles!==summary){
    profiles=summary
    $('profiles').innerHTML=agents.map(a=>`<details><summary><span>Trust ${a.score}</span><b>${a.name}</b> · ${a.skill}</summary><p>Owner · ${a.owner} ${a.simulation?'(simulation)':''}<br>Allowed tool · ${a.tool}</p>Ed25519<br><code>${a.key}</code></details>`).join('')
  }
  const version=r?.id+'-'+r?.events.length
  if(previous===version)return
  previous=version
  if(active!==r?.id && r){
    for(const k of ['brief','budget','scenario']) $(k).value=r[k]
    $('model').checked=r.model
  }
  active=r?.id
  const busy=r?.state==='running'
  $('run').hidden=busy
  $('stop').hidden=!busy
  document.querySelectorAll('textarea,input,select').forEach(el=>el.disabled=busy)
  $('state').textContent=r?.state||'Ready'
  const calls=r?.decisions?.filter(d=>d.source==='Qwen') || []
  const waiting=busy && r.events.at(-1)?.includes('waiting for local Qwen')
  $('mode').textContent=r?.fallback?'Rules fallback':waiting?'Qwen working':calls.length?'Qwen · '+calls.length+' choices':r?.model?'Qwen requested':'Rules'
  $('map').innerHTML=['Research','Analysis','Writing'].map((role,i)=>{
    const name=r?.team[role],c=['#3456cd','#097569','#8c4ab8'][i]
    return `<div><svg viewBox="0 0 64 64" style="background:${c}18;color:${c}" aria-hidden="true"><path stroke="currentColor" stroke-width="3" d="M32 23V13M10 35H54"/><circle cx="32" cy="13" r="3" fill="currentColor"/><rect x="13" y="21" width="38" height="28" rx="${[12,6,14][i]}" fill="currentColor"/><path stroke="white" stroke-linecap="round" stroke-width="4" d="M25 33v4M39 33v4"/></svg><b>${name||role}</b><small>${name?role+' · '+r.scores[name][role]:'Unassigned'}</small></div>`
  }).join('<em>→</em>')
  const out=r?.result
  $('result').innerHTML=out?'<strong>'+out.report+'</strong>'+out.rows.map(p=>`<div><b>${money(p.price)}</b>${p.name} · ${p.gpu} GB GPU · ${p.ram} GB RAM · ${p.grams} g</div>`).join(''):''
  if(!out)$('result').textContent=({failed:r?.events.at(-1),cancelled:'Stopped. Earlier decisions are preserved.',running:waiting?r.events.at(-1)+'…':'Selecting and verifying collaborators…'})[r?.state]||'Run a task to discover agents by skill and trust.'
  $('evidence').textContent=r?.events.find(e=>/reject/i.test(e))||''
  const log=$('events')
  log.textContent=r?'':'Decisions will appear here as agents start work.'
  r?.events.forEach((event,i)=>{
    const row=document.createElement('div')
    row.innerHTML='<b>'+String(i+1).padStart(2,'0')+'</b>'
    row.append(event)
    if(/reject|unavailable/i.test(event)) row.className='warn'
    log.prepend(row)
  })
  log.scrollTop=0
}
async function refresh(){
  try{
    draw(await (await fetch('/api/state')).json())
    $('connection').textContent='● Local network'
  }catch{$('connection').textContent='Reconnecting…'}
}
async function post(url,body){
  try{
    const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
    $('error').textContent=res.ok?'':'Request rejected. Check task status and inputs.'
    await refresh()
  }catch{$('error').textContent='Server unavailable.'}
}
$('task').onsubmit=e=>{
  e.preventDefault()
  post('/api/tasks',{brief:$('brief').value,budget:+$('budget').value,scenario:$('scenario').value,model:$('model').checked})
}
$('stop').onclick=()=>post('/api/tasks/'+active+'/cancel')
refresh()
setInterval(refresh,650)
