import json, uuid

NORM_JS = r"""
// Normalise Apify LinkedIn dataset items -> our schema, score, dedupe.
const STRONG=['ai','artificial intelligence','machine learning','llm','rag','python','nlp','generative','automation','deep learning','data scientist','agent'];
const GOOD=['software engineer','developer','full-stack','backend','api','streamlit'];
const GRAD=['graduate','junior','entry','intern','trainee','early career','placement'];
const NEG=['retail','sales assistant','cashier','warehouse','driver','cleaner','supermarket','seasonal','colleague','waiter','barista','care assistant','security guard','senior ','principal','lead ',' lead','head of','director'];
const BUCKETS=[['UK',15,['united kingdom','uk','england','london','manchester','birmingham','bristol','reading','cambridge','oxford','leeds','glasgow','edinburgh','wycombe']],
['Remote',8,['remote','anywhere','work from home']],
['Europe',5,['ireland','germany','netherlands','france','spain','portugal','switzerland','sweden','poland','europe']],
['Middle East',3,['uae','dubai','abu dhabi','qatar','saudi','riyadh','bahrain','kuwait','oman','middle east']]];
const bucketOf=s=>{const l=(s||'').toLowerCase();for(const[n,,k]of BUCKETS)if(k.some(x=>l.includes(x)))return n;return 'Other';};
const locBonus=b=>{const x=BUCKETS.find(y=>y[0]===b);return x?x[1]:0;};
const norm=s=>(s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
function score(j){const t=((j.title||'')+' '+(j.description||'')).toLowerCase();let s=50;STRONG.forEach(k=>{if(t.includes(k))s+=8;});GOOD.forEach(k=>{if(t.includes(k))s+=4;});GRAD.forEach(k=>{if(t.includes(k))s+=6;});s+=locBonus(j.location_bucket);return Math.max(0,Math.min(100,s));}
function spon(j){const t=((j.title||'')+' '+(j.description||'')).toLowerCase();
 if(['no sponsorship','cannot sponsor','unable to sponsor','no visa sponsorship','must already have the right to work','sponsorship is not available'].some(k=>t.includes(k)))return 'no_sponsorship';
 if(['sponsorship available','will sponsor','visa sponsorship','skilled worker visa','tier 2','relocation support'].some(k=>t.includes(k)))return 'sponsorship_available';
 return 'unknown';}

// existing keys for dedupe come from a separate input branch via $('Get existing jobs')
const existing=new Set();
try{ for(const it of $('Get existing jobs').all()){const j=it.json||{}; if(j.dedupe_key)existing.add(j.dedupe_key);} }catch(e){}

const seen=new Set(); const out=[];
for(const it of $input.all()){
  const x=it.json||{};
  const title=x.title||x.jobTitle||x.position||'';
  if(!title)continue;
  const company=x.companyName||x.company||x.employer||'';
  const location=x.location||x.jobLocation||x.place||'';
  const url=x.link||x.jobUrl||x.url||x.applyUrl||'';
  const description=(x.descriptionText||x.description||x.jobDescription||'').toString().replace(/<[^>]+>/g,' ').slice(0,800);
  const date_posted=(x.postedAt||x.publishedAt||x.date||'').toString().slice(0,10);
  const j={title,company,location,url,description,date_posted,source:'LinkedIn (Apify)'};
  j.location_bucket=bucketOf(location+' '+title);
  if(NEG.some(k=>title.toLowerCase().includes(k)))continue;
  const key=norm(company)+'|'+norm(title)+'|'+norm(j.location_bucket);
  if(seen.has(key)||existing.has(key))continue; seen.add(key);
  j.dedupe_key=key; j.match_score=score(j); j.sponsorship_signal=spon(j);
  j.status='new'; j.first_seen=new Date().toISOString().slice(0,10);
  out.push({json:j});
}
out.sort((a,b)=>b.json.match_score-a.json.match_score);
return out;
"""

SHEET="={{ $('Config').first().json.JOBS_SHEET_ID }}"
nodes=[
 {"parameters":{"rule":{"interval":[{"field":"days","triggerAtHour":6,"triggerAtMinute":45}]}},
  "id":str(uuid.uuid4()),"name":"Daily 6:45am","type":"n8n-nodes-base.scheduleTrigger","typeVersion":1.2,"position":[-260,0]},
 {"parameters":{},"id":str(uuid.uuid4()),"name":"Run manually","type":"n8n-nodes-base.manualTrigger","typeVersion":1,"position":[-260,200]},
 {"parameters":{"assignments":{"assignments":[
    {"id":str(uuid.uuid4()),"name":"APIFY_TOKEN","value":"","type":"string"},
    {"id":str(uuid.uuid4()),"name":"APIFY_ACTOR_ID","value":"bebity~linkedin-jobs-scraper","type":"string"},
    {"id":str(uuid.uuid4()),"name":"JOBS_SHEET_ID","value":"","type":"string"}]},"options":{}},
  "id":str(uuid.uuid4()),"name":"Config","type":"n8n-nodes-base.set","typeVersion":3.4,"position":[-40,100],
  "notes":"Apify token + actor id (slug with ~). Pick a LinkedIn jobs actor from the Apify Store; match the body in the next node to its input schema."},
 {"parameters":{"documentId":{"__rl":True,"value":SHEET,"mode":"id"},"sheetName":{"__rl":True,"value":"Jobs","mode":"name"},"options":{}},
  "id":str(uuid.uuid4()),"name":"Get existing jobs","type":"n8n-nodes-base.googleSheets","typeVersion":4.5,"position":[180,-60],
  "credentials":{"googleSheetsOAuth2Api":{"id":"REPLACE_SHEETS_CRED","name":"Google Sheets account"}}},
 {"parameters":{"method":"POST",
    "url":"=https://api.apify.com/v2/acts/{{ $('Config').first().json.APIFY_ACTOR_ID }}/run-sync-get-dataset-items?token={{ $('Config').first().json.APIFY_TOKEN }}",
    "sendBody":True,"specifyBody":"json",
    "jsonBody":"={{ JSON.stringify({ title: 'AI Engineer OR Machine Learning OR Software Engineer', location: 'United Kingdom', rows: 50, proxy: { useApifyProxy: true } }) }}",
    "options":{"response":{"response":{"responseFormat":"json"}}}},
  "id":str(uuid.uuid4()),"name":"Apify: run LinkedIn scraper","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[180,200]},
 {"parameters":{"mode":"runOnceForAllItems","language":"javaScript","jsCode":NORM_JS},
  "id":str(uuid.uuid4()),"name":"Normalise • Score • Dedupe","type":"n8n-nodes-base.code","typeVersion":2,"position":[420,200]},
 {"parameters":{"operation":"append","documentId":{"__rl":True,"value":SHEET,"mode":"id"},
    "sheetName":{"__rl":True,"value":"Jobs","mode":"name"},
    "columns":{"mappingMode":"autoMapInputData","value":{},"matchingColumns":["dedupe_key"]},"options":{}},
  "id":str(uuid.uuid4()),"name":"Append new jobs","type":"n8n-nodes-base.googleSheets","typeVersion":4.5,"position":[660,200],
  "credentials":{"googleSheetsOAuth2Api":{"id":"REPLACE_SHEETS_CRED","name":"Google Sheets account"}}},
]
connections={
 "Daily 6:45am":{"main":[[{"node":"Config","type":"main","index":0}]]},
 "Run manually":{"main":[[{"node":"Config","type":"main","index":0}]]},
 "Config":{"main":[[{"node":"Get existing jobs","type":"main","index":0}]]},
 "Get existing jobs":{"main":[[{"node":"Apify: run LinkedIn scraper","type":"main","index":0}]]},
 "Apify: run LinkedIn scraper":{"main":[[{"node":"Normalise • Score • Dedupe","type":"main","index":0}]]},
 "Normalise • Score • Dedupe":{"main":[[{"node":"Append new jobs","type":"main","index":0}]]},
}
wf={"name":"Job HUD — Apify LinkedIn (optional)","nodes":nodes,"connections":connections,"settings":{"executionOrder":"v1"},"active":False}
p="/sessions/blissful-optimistic-clarke/mnt/Automated Job Applications/n8n_04_apify.json"
json.dump(wf,open(p,"w"),indent=2)
print("Wrote",p,"| nodes:",len(nodes))
