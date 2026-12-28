const $ = id => document.getElementById(id)
const money = n => '₹'+n.toLocaleString('en-IN')
const icons = {
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  users:'M15 21v-2a6 5 0 0 0-12 0v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4a4 4 0 0 1 0 7 M18 15q4 1 3 6',
  chart:'M3 3v18h18 M7 15l5-6 4 3 5-7',
  shield:'M12 2l9 4v6q-1 7-9 10Q4 19 3 12V6z M8 12l3 3 5-6',
  plus:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M8 12h8 M12 8v8',
  history:'M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v5l3 2',
  nodes:'M12 8v4M5 16v-4h14v4 M9 2h6v6H9z M2 16h6v6H2z M16 16h6v6h-6z',
  play:'M6 4l13 8-13 8z', pulse:'M2 12h5l3-9 5 18 3-9h4'
}
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',
  `<svg width="19" height="19" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${icons[el.dataset.icon]}"/></svg>`))
const pages={
  workspace:['Workspace','Choose a task and follow the team as it builds and verifies a result.'],
  directory:['Agent directory','Inspect ownership, permissions and identity. Sandbox agents only participate in attacks.'],
  investigate:['Trust investigation','Inspect the recorded checks, candidate rankings and trust changes for each handoff.'],
  trust:['Reputation','Network trust excludes attacks. History covers the latest 50 runs.'],
  lab:['Attack lab','Lab runs reset scores and use a ₹80,000 brief. Analysts qualify through a catalog check regardless of owner. Bad-work tests admit Mirage at 98 trust.']
}
const scenarios={normal:'Normal run',impersonation:'Impersonation',reviews:'Fake reviews',bad:'Bad work',omit:'Missing winner',reverse:'Reversed ranking',duplicate:'Duplicate product',subtle:'Price drift'}
const attacks={
  impersonation:'Mask signs a message using Analyst’s identity.',
  reviews:'Compare five alias ratings with a verified teammate’s review.',
  bad:'Mirage invents a ₹1 price. Watch the team find a replacement.',
  omit:'The analyst leaves out the best affordable laptop.',
  reverse:'All products are correct, but the ranking is backwards.',
  duplicate:'A qualifying product appears twice in the comparison.',
  subtle:'The winning price is understated by just ₹1.'
}
const roles=['Research','Analysis','Writing']
const counts=['keyboards','monitors','docks']
const stock=r=>r?.workflow==='inventory'
const runName=r=>stock(r)?'Inventory':scenarios[r.scenario]
const context=r=>stock(r)?r.counts.join(' / ')+' counted':money(r.budget)
function showWorkflow(){
  const inventory=$('workflow').value==='inventory'
  $('stockForm').hidden=!inventory
  $('laptopForm').hidden=inventory
  for(const group of ['stockForm','laptopForm']){
    $(group).querySelectorAll('input,textarea,select').forEach(el=>el.disabled=$(group).hidden||current?.state==='running'||suiteActive)
  }
  if(!current)network(null)
}
$('workflow').onchange=showWorkflow
let visitor=false
let agents=[], runs=[], current, version, page, pending=false
function avatar(role,shadow=false){
  const i=({Intake:0,Reconcile:1,Audit:0,Summary:2})[role]??roles.indexOf(role)
  const [ink,light]=shadow?['#973e2e','#ffb294']:[['#125b47','#a2e3be'],['#424597','#c0bcff'],['#864b17','#ffd28d']][i]
  const eyes=['<circle cx="29" cy="37" r="5"/><circle cx="51" cy="37" r="5"/>','<path d="M27 32v10m26-10v10" stroke-width="6" stroke-linecap="round"/>','<path d="M24 39q6-11 12 0m8 0q6-11 12 0" fill="none" stroke-width="4" stroke-linecap="round"/>'][i]
  return `<svg class="bot" viewBox="0 0 80 74" aria-hidden="true">
    <path d="M40 22V8M9 37H71" stroke="${ink}" stroke-width="6" stroke-linecap="round"/>
    <circle cx="40" cy="7" r="5" fill="${ink}"/>
    <rect x="12" y="15" width="56" height="48" rx="${[22,12,18][i]}" fill="${light}" stroke="${ink}" stroke-width="2.6"/>
    <rect x="18" y="23" width="44" height="28" rx="13" fill="${ink}"/>
    <g stroke="${light}" fill="${light}">${eyes}</g>
    <path d="M35 57h10M23 66h6m22 0h6" stroke="${ink}" stroke-width="4" stroke-linecap="round"/></svg>`
}
function navigate(){
  page=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'workspace'
  const [title,sub]=pages[page]
  if(page==='investigate'){
    $('auditRun').value=''
    renderAudit(current)
    window.scrollTo(0,0)
  }
  $('title').textContent=title
  document.title=title+' · AgentTrust'
  $('subtitle').textContent=sub
  for(const id of ['lab','directory','trust','investigate']) $(id).hidden=page!==id
  $('work').hidden=!['workspace','lab'].includes(page)
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+page))
}
function renderAudit(r){
  const audit=$('audit')
  audit.replaceChildren()
  $('receipt').hidden=!r?.has_receipt
  if(r?.has_receipt)$('saveReceipt').href='/api/tasks/'+r.id+'/receipt'
  $('summary').textContent=r ? [runName(r),r.id.slice(0,8),r.state,r.brief,context(r)].join(' · ') : 'Run a task to collect evidence.'
  if(!r)return
  if(r.peer_review){
    const v=r.peer_review
    const block=document.createElement('article')
    block.innerHTML='<h2>Peer review</h2><p></p>'
    block.querySelector('p').textContent=v.agent+' → '+v.target+' · '+v.stars+'/5 · '+(v.accepted?'Accepted':'Rejected')+' · Trust '+v.before+' → '+v.after
    audit.append(block)
  }
  if(!r.attempts){
    audit.innerHTML='<article><h2>Earlier run</h2><p>This run predates structured verification records. Only the original log is available.</p><ol></ol></article>'
    timeline(audit.querySelector('ol'),r)
    return
  }
  if(!r.attempts.length)audit.textContent=r.state==='running'?'Waiting for discovery…':'No assignments recorded.'
  for(const [index,item] of r.attempts.entries()){
    const card=document.createElement('article')
    const rejected=['Rejected','Blocked','Failed'].includes(item.status)
    card.className='attempt'+(rejected?' rejected':'')
    const next=r.attempts.slice(index+1).find(x=>x.skill===item.skill)
    const checks=[['Tool access',item.permission],['Signature',item.signature],['Output',item.valid]]
    card.innerHTML=`<div class="between"><h2>${index+1}. ${item.agent||'No match'} · ${item.skill}</h2><span class="pill">${item.status}</span></div>
      <div class="checks">${checks.filter(([,v])=>v!=null).map(([k,v])=>`<div><small>${k}</small><b class="${v?'pass':'fail'}">${v?'Passed':'Failed'}</b></div>`).join('')}
      ${item.before!=null?`<div><small>Trust</small><b>${item.before} → ${item.after}</b></div>`:''}</div>
      <p class="explanation"></p>`
    card.querySelector('p').textContent=item.detail||item.tool||item.status
    for(const diff of item.discrepancies||[]){
      const row=document.createElement('div')
      row.className='comparison'
      row.textContent=diff.product+' · Submitted '+money(diff.submitted)+' · Catalog '+money(diff.expected)
      card.append(row)
    }
    if(next?.agent)card.insertAdjacentHTML('beforeend',`<div class="replacement">Replacement → ${next.agent} · ${next.status}</div>`)
    if(item.reviews)for(const rev of item.reviews){
      card.insertAdjacentHTML('beforeend',`<div class="between list">${rev.agent}<small>Signature ${rev.signature?'valid':'invalid'}</small><b>${rev.accepted?'Accepted':'Rejected'}</b></div>`)
    }
    if(item.candidates){
      const list=document.createElement('details')
      list.open=rejected||!!item.candidates.some(c=>!c.eligible)
      list.innerHTML=`<summary>Discovery · ${item.candidates.length} matching profiles</summary>
        <small>Eligible scores use 60 + 0.4 × skill trust. Ties go in alphabetical order.</small>
        ${item.candidates.map(c=>`<div class="candidate"><b>${c.name}</b><small>Trust ${c.trust}</small><small>${c.eligible?'Score '+c.score:'—'}</small><strong>${c.reason}</strong></div>`).join('')}`
      card.append(list)
    }
    audit.append(card)
  }
}
$('auditRun').onchange=async()=>{
  const id=$('auditRun').value
  if(!id)return renderAudit(current)
  try{
    const r=await read('/api/tasks/'+id)
    if($('auditRun').value===id)renderAudit(r)
  }catch{$('summary').textContent='Could not open the selected run.';$('audit').replaceChildren()}
}
function showAvailability(offline,busy){
  $('availability').innerHTML=agents.filter(a=>!a.simulation).map(a=>{
    const online=!offline.includes(a.name)
    return `<button type="button" class="availability" role="switch" aria-checked="${online}" aria-label="${a.name} availability" data-availability="${a.name}" ${busy?'disabled':''}><b>${a.name}</b><span>${online?'Online':'Offline'}</span></button>`
  }).join('')
  $('roster').textContent=offline.length?'Offline · '+offline.join(', ')+' →':'Manage availability →'
}
function timeline(el,r){
  el.replaceChildren()
  if(!r){el.innerHTML='<p class="blank">Your first run will appear here.</p>';return}
  r.events.forEach((message,i)=>{
    const li=document.createElement('li'), time=document.createElement('time')
    const stamp=r.times?.[i]
    time.textContent=stamp?new Date(stamp*1000).toLocaleTimeString('en-GB'):'#'+(i+1)
    li.append(time,document.createTextNode(message))
    el.prepend(li)
  })
  el.scrollTop=0
}
function network(r){
  const running=r?.state==='running'
  $('state').className='pill '+(r?.state||'')
  $('state').textContent=r?.state||'Ready'
  const steps=r?.plan||(r||$('workflow').value==='laptop'?roles:['Intake','Reconcile','Summary'])
  $('plan').textContent=(r?'Run plan · ':'Initial plan · ')+steps.join(' → ')
  $('map').classList.toggle('four',steps.length===4)
  $('map').innerHTML=steps.map((role,i)=>{
    const name=r?.team[role]
    const candidate=agents.find(a=>a.name===name)
    const stage=!name?'':r.state==='completed'||r.team[steps[i+1]]?'done':running?'live':''
    return (i?`<div class="link ${stage}"></div>`:'')+
      `<button class="node ${stage}" data-agent="${name||''}" data-role="${role}">
       ${avatar(role,candidate?.simulation)}<b>${name||role}</b><small>${name?role+' · '+r.scores[name][role]:'Candidates'}</small></button>`
  }).join('')
  const out=r?.result
  const waiting=running&&r.events.at(-1).includes('waiting for local')
  const div=$('result')
  if(out&&stock(r)){
    div.innerHTML=`<h3>${out.flagged.length?'Independent audit completed':'Counts reconciled'}</h3><p></p>
      <table><thead><tr><th>Product</th><th>Expected</th><th>Counted</th><th>Gap</th></tr></thead><tbody>
      ${out.rows.map(row=>`<tr><td>${row.name}</td><td>${row.expected}</td><td>${row.counted}</td><td class="${row.variance?'fail':'pass'}">${row.variance>0?'+':''}${row.variance}</td></tr>`).join('')}</tbody></table>`
    div.querySelector('p').textContent=out.report
  }else if(out){
    div.innerHTML=`<div class="between"><h3>${out.rows[0].name}</h3><h3>${money(out.rows[0].price)}</h3></div><p></p>
      <details><summary>Compare laptops (${out.rows.length})</summary>${out.rows.map(p=>`<div class="between list">${p.name} · ${p.gpu} GB GPU · ${p.ram} GB RAM · ${p.grams} g <b>${money(p.price)}</b></div>`).join('')}</details>`
    div.querySelector('p').textContent=out.report
  }else div.textContent=({failed:r?.events.at(-1),cancelled:'Stopped by operator. Earlier decisions are preserved.',running:waiting?r.events.at(-1)+'…':'Selecting and verifying collaborators…'})[r?.state]||'Select a role to inspect candidates. Agents are assigned when you run a task.'
  if(r?.intent&&out){
    const note=document.createElement('p')
    note.textContent=r.intent.source+' proposed '+r.intent.proposed+' · Applied '+r.intent.applied+' · '+r.intent.basis
    div.append(note)
  }
  const peer=r?.peer_review
  $('peer').hidden=!peer
  if(peer)$('peer').textContent=peer.agent+' reviewed '+peer.target+' · '+peer.stars+'/5 '+(peer.accepted?'accepted':'rejected')+' · Trust '+peer.before+' → '+peer.after
  const calls=r?.decisions?.filter(d=>d.source==='Qwen').length
  $('mode').textContent=r?.fallback?'Rules fallback':waiting?'Qwen working':calls?'Qwen · '+calls:r?.model?'Qwen requested':'Rules'
  const blocked=r?.events.filter(e=>e.includes('Credit withheld'))||[]
  $('evidence').textContent=r?.events.find(e=>/reject/i.test(e))||
    (blocked.length?`${blocked.length} reward(s) withheld. See the timeline for the reason.`:'')
  timeline($('events'),r)
}
function profile(a){
  return `<button class="profile" data-agent="${a.name}"><div class="between">${avatar(a.skill,a.simulation)}<span class="tag">${a.simulation?'Sandbox':a.skill}</span></div>
    <h3>${a.name}</h3><small>Owner · ${a.owner}</small>
    ${Object.entries(a.skills).map(([role,score])=>`<div class="between">${role}<b>${score} / 100</b></div><meter aria-label="${role} trust" value="${score}" max="100"></meter>`).join('')}</button>`
}
function historyViews(){
  $('recent').innerHTML=runs.slice(0,4).map(r=>`<button class="list" data-run="${r.id}">${runName(r)} <small>${r.state} ↗</small></button>`).join('')||'<p>No runs yet.</p>'
  const normal=runs.filter(r=>r.scenario==='normal').reverse()
  const team=agents.filter(a=>!a.simulation).flatMap(a=>
    Object.entries(a.skills).map(([skill,score])=>({...a,skill,score})))
  const avg=Math.round(team.reduce((s,a)=>s+a.score,0)/team.length)
  const stats=[[avg+'/100','Mean skill trust'],[normal.filter(r=>r.state==='completed').length,'Completed normal runs'],[runs.length-normal.length,'Simulation runs']]
  $('analytics').innerHTML='<div class="cards">'+stats.map(([n,t])=>`<article><b class="big">${n}</b>${t}</article>`).join('')+'</div>'+
    '<article><h2>Trust by agent</h2><p>Recorded normal runs in order · Starting trust is seeded</p>'+
    team.map(a=>{
      const values=normal.map(r=>r.scores[a.name][a.skill]).filter(Number.isFinite)
      const points=values.map((v,i)=>[i*150/Math.max(1,values.length-1),36-v*.32])
      const chart=values.length?`<svg class="spark" viewBox="0 0 150 40" role="img" aria-label="Trust scores ${values.join(', ')}"><polyline points="${points.join(' ')}" stroke="#198362" stroke-width="2" fill="none"/>${points.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="2.5" fill="#198362"/>`).join('')}</svg>`:'<small>No runs yet</small>'
      return `<button data-agent="${a.name}" class="list"><div>${a.name}<br><small>${a.skill}</small></div>${chart}<b>${a.score} / 100 ↗</b></button>`
    }).join('')+'</article><article><h2>Run history</h2>'+runs.map(r=>`<button class="list" data-run="${r.id}">${runName(r)} · ${r.id.slice(0,6)}<small>${r.state} ↗</small></button>`).join('')+'</article>'
}
function showProfile(a){
  const credits=runs.filter(r=>r.scenario==='normal').flatMap(r=>(r.credits||[]).filter(c=>c.agent===a.name))
  const simulation=current&&current.scenario!=='normal'
  $('body').innerHTML=`${avatar(a.skill,a.simulation)}<h2>${a.name}</h2><p>${a.skill} · Owned by ${a.owner}</p>
    ${Object.entries(a.skills).map(([role,score])=>`<div class="between list"><div>${role}<br><small>${a.tools[role]}</small></div><b>${score}/100</b></div>
    ${simulation && current.scores[a.name]?.[role]!=null?`<div class="between list">Simulation · ${role}<b>${current.scores[a.name][role]}/100</b></div>`:''}`).join('')}
    <p>Ed25519 public key · ${visitor?'demo server':'saved locally'}</p><code>${a.key}</code>
    <h3>Recent normal credits</h3>${credits.map(c=>`<div class="between list">${c.skill}<b>${c.before} → ${c.after}</b></div>`).join('')||'<p>No recorded credits in this window.</p>'}`
  $('detail').showModal()
}
async function read(url,opts){
  const res=await fetch(url,opts)
  if(!res.ok){
    const detail=(await res.json()).detail
    throw new Error(typeof detail==='string'?detail:'Check your inputs.')
  }
  return res.json()
}
document.addEventListener('click',async e=>{
  const button=e.target.closest('button')
  if(!button)return
  const {agent,role,run,attack}=button.dataset
  if(button.dataset.availability){
    await post('/api/agents/'+button.dataset.availability+'/availability',{available:button.getAttribute('aria-checked')!=='true'})
    $('availability').querySelector('[data-availability="'+button.dataset.availability+'"]')?.focus({preventScroll:true})
  }else if(agent)showProfile(agents.find(a=>a.name===agent))
  else if(role){
    $('body').innerHTML='<h2>'+role+' candidates</h2>'+agents.filter(a=>role in a.skills&&!a.simulation).map(profile).join('')
    $('detail').showModal()
  }else if(run){
    try{
      const r=await read('/api/tasks/'+run)
      $('body').innerHTML='<h2>'+runName(r)+'</h2><p></p><ol></ol>'
      $('body').querySelector('p').textContent=r.brief+' · '+context(r)+' · '+r.state
      timeline($('body').querySelector('ol'),r)
      $('detail').showModal()
    }catch{$('error').textContent='Could not open this run.'}
  }else if(attack){
    await post('/api/tasks',{brief:'Training machine learning models',budget:80000,scenario:attack,model:false})
    document.querySelector('.network').scrollIntoView({block:'start'})
  }
})
function hint(){if(visitor)return;$('hint').textContent=$('model').checked?'Falls back to rules if Qwen is unavailable':'Rules mode · No model required'}
$('model').onchange=hint
for(const [id,label] of Object.entries(scenarios)){
  if(![...$('scenario').options].some(option=>option.value===id))$('scenario').add(new Option('Attack · '+label,id))
}
$('attacks').innerHTML=Object.entries(attacks).map(([id,text])=>`<article><h3>${scenarios[id]}</h3><p>${text}</p><small id="counts-${id}"></small><button class="primary" data-attack="${id}">Run ${scenarios[id].toLowerCase()} →</button></article>`).join('')
function defenceStats(){
  const tested=runs.filter(r=>r.scenario!=='normal'&&['blocked','missed'].includes(r.defence))
  const blocked=tested.filter(r=>r.defence==='blocked')
  const stats=[['Tested',tested.length],['Blocked',blocked.length],['Missed',tested.length-blocked.length],
               ['Completed after block',blocked.filter(r=>r.state==='completed').length]]
  $('metrics').innerHTML=stats.map(([label,value])=>`<div><b>${value}</b><small>${label}</small></div>`).join('')
  for(const id of Object.keys(attacks)){
    const results=tested.filter(r=>r.scenario===id)
    $('counts-'+id).textContent=results.length?`${results.filter(r=>r.defence==='blocked').length} of ${results.length} blocked`:'No recorded verdicts'
  }
}
function hexBytes(hex,length){
  if(typeof hex!=='string'||hex.length!==length*2||!/^[a-f0-9]+$/i.test(hex))throw Error()
  return Uint8Array.from(hex.match(/../g),pair=>parseInt(pair,16))
}
for(const id of ['proof','pinned'])$(id).onchange=()=>{$('verdict').textContent=''}
$('verify').onclick=async()=>{
  const out=$('verdict')
  const file=$('proof').files[0], pin=$('pinned').files[0]
  if(!file||!pin){out.textContent='Select both files.';return}
  try{
    const envelope=JSON.parse(await file.text())
    if(typeof envelope.payload!=='string'||Object.keys(envelope).length!==2)throw Error()
    const key=await crypto.subtle.importKey('raw',hexBytes((await pin.text()).trim(),32),'Ed25519',false,['verify'])
    const ok=await crypto.subtle.verify('Ed25519',key,hexBytes(envelope.signature,64),new TextEncoder().encode(envelope.payload))
    if(!ok)throw Error()
    const {format,run}=JSON.parse(envelope.payload)
    if(format!=='agenttrust.completion.v1'||run.state!=='completed')throw Error()
    out.textContent='Verified completion · '+run.id+' · '+runName(run)+' · '+(stock(run)?run.result.report:run.result.rows[0].name)
    out.className='pass'
  }catch(err){
    out.textContent=err.name==='NotSupportedError'?'Use the offline Python verifier in README.':'Verification failed. Check both files.'
    out.className='fail'
  }
}
let suiteActive=false, suiteRun=null
function lockActions(){
  const busy=current?.state==='running'
  $('stop').hidden=!busy&&!suiteActive
  $('suite').disabled=!!busy||suiteActive
  document.querySelectorAll('#workflow,#run,[data-attack]').forEach(el=>el.disabled=busy||suiteActive)
  showWorkflow()
}
$('suite').onclick=async()=>{
  if(pending||suiteActive)return
  suiteActive=true
  lockActions()
  let completed=0,blocked=0
  try{
    for(const scenario of Object.keys(attacks)){
      if(!suiteActive)break
      $('progress').textContent=`Test ${completed+1} of 7 · ${scenarios[scenario]}`
      suiteRun=await read('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({brief:'Training machine learning models',budget:80000,scenario})})
      if(!suiteActive){
        await post('/api/tasks/'+suiteRun.id+'/cancel')
        break
      }
      while(suiteActive&&suiteRun.state==='running'){
        await new Promise(resolve=>setTimeout(resolve,450))
        suiteRun=await read('/api/tasks/'+suiteRun.id)
      }
      if(suiteRun.state==='cancelled'||!suiteActive)break
      completed++
      if(suiteRun.defence==='blocked')blocked++
      suiteRun=null
    }
    $('progress').textContent=completed===7?`Suite finished · ${blocked} of 7 blocked`:`Suite stopped · ${completed} tests finished`
  }catch{$('progress').textContent='Suite interrupted. Check the latest run before restarting.'}
  finally{suiteActive=false;suiteRun=null;await refresh();lockActions()}
}
let sequence=0
async function refresh(){
  const seq=++sequence
  try{
    const data=await read('/api/state')
    if(seq!==sequence)return
    visitor=!!data.visitor
    $('model').parentElement.hidden=visitor
    if(visitor){
      $('model').checked=false
      $('hint').textContent='Visitor session · Rules mode only'
      $('connection').nextElementSibling.textContent='Temporary · Fictional data'
    }
    $('connection').textContent=visitor?'Visitor session':'Local network'
    $('connection').className='online'
    const r=data.run
    const key=r?.id+'-'+r?.events.length+'-'+data.agents[0].key+'-'+(data.offline||[]).join(',')
    if(key===version)return
    const history=await read('/api/history')
    if(seq!==sequence)return
    if(r&&current?.id!==r.id){
      $('workflow').value=r.workflow||'laptop'
      if(stock(r))counts.forEach((id,i)=>$(id).value=r.counts[i])
      else for(const k of ['brief','budget','scenario'])$(k).value=r[k]
      $('priority').value=r.priority||'Auto'
      $('model').checked=r.model
      hint()
    }
    agents=data.agents
    runs=history
    current=r
    $('profiles').innerHTML=agents.map(profile).join('')
    const busy=r?.state==='running'
    lockActions()
    showAvailability(data.offline||[],busy)
    $('inspect').hidden=!r
    const selected=$('auditRun').value
    $('auditRun').innerHTML='<option value="">Latest run</option>'+history.slice(1).map(x=>`<option value="${x.id}">${runName(x)} · ${x.id.slice(0,8)} · ${x.state}</option>`).join('')
    $('auditRun').value=history.slice(1).some(x=>x.id===selected)?selected:''
    if(page==='investigate'&&!$('auditRun').value)renderAudit(r)
    defenceStats()
    $('penalties').innerHTML=(data.attackers||[]).map(row=>
      `<div class="between list"><b>${row.agent}</b><small>${row.incidents} penalties · −${row.points} pts</small><strong>${row.initial} → ${row.remaining}</strong></div>`
    ).join('')||'<p>No penalties recorded yet.</p>'
    network(r)
    historyViews()
    version=key
  }catch{
    $('connection').textContent='Reconnecting…'
    $('connection').className=''
  }
}
async function post(url,body){
  if(pending)return
  pending=true
  try{
    await read(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
    $('error').textContent=''
    await refresh()
  }catch(err){
    $('error').textContent=err.message
    if(err.message.includes('priority'))$('priority').focus()
  }
  finally{pending=false}
}
$('task').onsubmit=e=>{
  e.preventDefault()
  if($('workflow').value==='inventory'){
    post('/api/tasks',{workflow:'inventory',brief:'Reconcile warehouse counts',counts:counts.map(id=>Number($(id).value))})
    return
  }
  post('/api/tasks',{brief:$('brief').value,priority:$('priority').value,budget:+$('budget').value,scenario:$('scenario').value,model:$('model').checked})
}
$('stop').onclick=()=>{
  const active=suiteActive?suiteRun:current
  suiteActive=false
  if(active?.state==='running')post('/api/tasks/'+active.id+'/cancel')
}
onhashchange=navigate
navigate()
showWorkflow()
async function poll(){
  if(!visitor||!document.hidden||suiteActive)await refresh()
  setTimeout(poll,visitor&&current?.state!=='running'&&!suiteActive?2500:650)
}
poll()
