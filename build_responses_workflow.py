import json, uuid, os

HERE = os.path.dirname(os.path.abspath(__file__))

RULES_JS = r"""
// Read Gmail + Pipeline; drop noise (digests/networking/newsletters); tag personal; match applied companies; classify.
const norm = s => (s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const field = (j,names) => { for(const n of names){ if(j[n]) return j[n]; if(j.headers && j.headers[n]) return j.headers[n]; } return ''; };

// applied companies from Pipeline (keep a compact form for from-domain matching)
const pipe = [];
try { for (const it of $('Get Pipeline').all()) { const j=it.json||{}; if(j.company){ const c=norm(j.company); pipe.push({ c, cc:c.replace(/ /g,''), key:j.dedupe_key||'', title:j.title||'' }); } } } catch(e){}

// NOISE -> drop entirely: job-board digests, LinkedIn networking nudges, newsletters, social, marketing.
const NOISE_FROM = ['jobalerts-noreply','jobs-noreply@linkedin','jobs-listings@linkedin','messages-noreply@linkedin','notifications-noreply@linkedin','updates-noreply@linkedin','invitations@linkedin','inmail-hit-reply','member@linkedin','noreply@linkedin','jobalert.indeed','alert@indeed','donotreply@jobalert.indeed','totaljobsmail','cv-library','jobsite.co.uk','reed.co.uk','glassdoor','ziprecruiter','welcometothejungle','noreply@medium.com','newsletter','no-reply@google','noreply@google','mailer-daemon','calendar-notification','notify@','digest@','marketing@'];
const NOISE_SUBJECT = ['is hiring','get connected','see who you know','people you may know','jobs for you','new jobs','recommended for you','job alert','jobs you may','your job alert','complete your profile','add to your network','invitation to connect','trending in','weekly digest','newsletter','% off',' sale '];

// Personal: clearly non-recruiting mail from a personal mailbox -> KEEP but tag 'personal'.
const PERSONAL_FROM = ['gmail.com','outlook.com','hotmail.com','yahoo.com','yahoo.co.uk','icloud.com','live.com','proton.me','protonmail.com'];

const JOB_KW = ['application','applied','interview','recruiter','hiring manager','hiring team','vacancy','the position','the role','candidate','assessment','screening','next step','next steps','move forward','moving forward','unfortunately','regret','job offer','offer of employment','thank you for your interest','thank you for applying','we have received','received your application','shortlist','schedule a','your availability','talent team','talent acquisition','recruitment'];

function isNoise(from, subject, snippet){
  if (NOISE_FROM.some(s => from.includes(s))) return true;
  const s = (subject + ' ' + snippet).toLowerCase();
  if (NOISE_SUBJECT.some(k => s.includes(k))) return true;
  return false;
}

// Most specific first. Returns [category, confident]. Unconfident -> sent to the local model.
function classify(t){
  if(/(pleased to offer|delighted to offer|happy to offer|offer of employment|formal offer|offer letter|we would like to offer|job offer)/.test(t)) return ['offer',true];
  if(/(unfortunately|not (be )?moving forward|not (to )?proceed|won'?t be proceeding|unsuccessful|regret to inform|we regret|decided not to|other candidates|will not be progressing|not (been )?(selected|successful)|decided to proceed with other)/.test(t)) return ['rejected',true];
  if(/(interview|schedule a (call|time|chat)|book a (call|time|slot)|your availability|next steps|like to invite|invite you|invitation to|assessment|technical (test|screen|challenge|interview)|coding (test|challenge)|phone screen|video call|meet with the team|first stage|hiring manager would like|set up a (call|time|chat))/.test(t)) return ['interview',true];
  if(/(we(’| ha)?ve received|thank you for applying|thank you for your application|application (has been )?received|received your application|application received|successfully applied|we got your application)/.test(t)) return ['acknowledged',true];
  if(/(came across your profile|saw your profile|i'?m a recruiter|opportunity that|exciting (role|opportunity)|reaching out (about|regarding)|would you be (interested|open)|new opportunity|role that (might|may)|i have a (role|position)|currently hiring for|think you'?d be a (great|good) fit)/.test(t)) return ['recruiter',false];
  return ['update',false]; // unclear -> AI
}

const rows = []; const unclear = [];
for (const it of $('Search job emails').all()) {
  const j = it.json || {};
  const from = String(field(j,['from','From'])).toLowerCase();
  const subject = field(j,['subject','Subject']);
  const snippet = j.snippet || '';
  const id = j.id || j.threadId || '';
  const threadId = j.threadId || id;
  let rawd = field(j,['date','Date']) || '';
  if (!rawd && j.internalDate) { try { rawd = new Date(parseInt(j.internalDate,10)).toISOString(); } catch(e){} }
  const date = String(rawd).slice(0,10);
  if (!subject && !snippet) continue;
  if (isNoise(from, subject, snippet)) continue;            // drop digests / networking / newsletters

  const blob = (subject + ' ' + snippet).toLowerCase();

  // match to an applied company (token must be >=4 chars to avoid spurious hits)
  let company='', key='';
  for (const p of pipe){ if(p.c && p.c.length>=4 && (blob.includes(p.c) || from.replace(/[^a-z0-9]/g,'').includes(p.cc))){ company=p.c; key=p.key; break; } }

  const hasJobSignal = JOB_KW.some(k => blob.includes(k));
  const fromDomain = ((from.split('@')[1]||'').match(/[a-z0-9.\-]+/)||[''])[0];
  const fromPersonal = PERSONAL_FROM.some(d => fromDomain === d || fromDomain.endsWith('.'+d));

  const r0 = classify(blob);
  const jobByClass = ['interview','offer','rejected','acknowledged','recruiter'].indexOf(r0[0]) >= 0;
  let is_job, cat, conf;
  if (company || hasJobSignal || jobByClass) { is_job='yes'; cat=r0[0]; conf=r0[1]; }
  else if (fromPersonal)       { is_job='no';  cat='personal'; conf=true; }   // personal mail -> tagged, not a job
  else { continue; }           // neither job-related nor clearly personal -> skip

  rows.push({ id, date, from, company, dedupe_key:key, category:cat, is_job,
    subject, snippet:String(snippet).slice(0,240),
    link: threadId ? ('https://mail.google.com/mail/u/0/#inbox/'+threadId) : '',
    confident: conf });
  if(!conf) unclear.push({ id, subject, snippet:String(snippet).slice(0,200) });
}

const ai_prompt = unclear.length
  ? ('You classify emails for a job seeker. For EACH email below choose exactly one category: '
     + 'interview, rejected, offer, acknowledged, recruiter (a recruiter reaching out about a NEW role), '
     + 'update (job-related but none of the above), or personal (not job related at all). '
     + 'Return ONLY a JSON object mapping each id to its category, nothing else.\n\n'
     + unclear.map(u => 'id '+u.id+': "'+u.subject+'" - '+u.snippet).join('\n'))
  : 'Return only {}';

return [{ json: { rows, ai_prompt } }];
"""

MERGE_JS = r"""
// Apply model categories to unclear rows, then emit one item per email for the sheets.
const base = $('Rules + match').first().json;
const rows = base.rows || [];
let ai = {};
try { const raw = ($json.message && $json.message.content) || $json.text || '{}';
  ai = JSON.parse(String(raw).trim().replace(/^```(json)?/i,'').replace(/```$/,'')); } catch(e){ ai = {}; }
const out = [];
for (const r of rows) {
  if (!r.confident && ai[r.id]) r.category = String(ai[r.id]).toLowerCase().trim();
  if (r.category === 'personal') { r.is_job = 'no'; r.dedupe_key = ''; }   // never let personal touch the pipeline
  delete r.confident;
  out.push({ json: r });
}
return out;
"""

def code(name, js, pos):
    return {"parameters":{"mode":"runOnceForAllItems","language":"javaScript","jsCode":js},
            "id":str(uuid.uuid4()),"name":name,"type":"n8n-nodes-base.code","typeVersion":2,"position":pos}

SHEET_ID = "1ptcU1E8rsAIdhd49DiFcCsHZjNmUcD1B_IgRrL0RFaI"
SHEET = SHEET_ID  # hardcoded so the sheet nodes work without depending on Config

GMAIL_Q = ("newer_than:14d in:inbox "
  "(interview OR \"your application\" OR \"application for\" OR \"application to\" OR recruiter OR \"hiring manager\" OR "
  "\"the role\" OR \"the position\" OR \"next steps\" OR \"thank you for applying\" OR \"we received\" OR \"we have received\" OR "
  "\"unfortunately\" OR candidate OR \"job offer\" OR \"offer of employment\" OR assessment OR shortlist OR \"thank you for your interest\") "
  "-from:jobalerts-noreply@linkedin.com -from:jobs-noreply@linkedin.com -from:jobs-listings@linkedin.com "
  "-from:messages-noreply@linkedin.com -from:notifications-noreply@linkedin.com -from:updates-noreply@linkedin.com "
  "-from:invitations@linkedin.com -from:donotreply@jobalert.indeed.com -from:alert@indeed.com "
  "-from:info@jobs.totaljobsmail.com -from:noreply@medium.com -from:no-reply@glassdoor.com "
  "-subject:(\"is hiring\") -subject:(\"get connected\") -subject:(\"see who you know\") -subject:(\"job alert\")")

nodes = [
  {"parameters":{"rule":{"interval":[{"field":"hours","hoursInterval":2}]}},
   "id":str(uuid.uuid4()),"name":"Every 2 hours","type":"n8n-nodes-base.scheduleTrigger","typeVersion":1.2,"position":[-300,-40]},
  {"parameters":{},"id":str(uuid.uuid4()),"name":"Run manually","type":"n8n-nodes-base.manualTrigger","typeVersion":1,"position":[-300,200]},
  {"parameters":{"assignments":{"assignments":[
      {"id":str(uuid.uuid4()),"name":"JOBS_SHEET_ID","value":SHEET_ID,"type":"string"},
      {"id":str(uuid.uuid4()),"name":"OLLAMA_URL","value":"http://localhost:11434","type":"string"},
      {"id":str(uuid.uuid4()),"name":"MODEL","value":"llama3.2:3b","type":"string"}]},"options":{}},
   "id":str(uuid.uuid4()),"name":"Config","type":"n8n-nodes-base.set","typeVersion":3.4,"position":[-80,-40],
   "notes":"n8n runs NATIVELY -> OLLAMA_URL must be http://localhost:11434. Local model only classifies ambiguous replies."},
  {"parameters":{"resource":"message","operation":"getAll","returnAll":False,"limit":60,"simple":True,
     "filters":{"q":GMAIL_Q},
     "options":{}},
   "id":str(uuid.uuid4()),"name":"Search job emails","type":"n8n-nodes-base.gmail","typeVersion":2.1,"position":[140,-40],
   "credentials":{"gmailOAuth2":{"id":"REPLACE_GMAIL_CRED","name":"Gmail account"}}},
  {"parameters":{"documentId":{"__rl":True,"value":SHEET,"mode":"id"},"sheetName":{"__rl":True,"value":"Pipeline","mode":"name"},"options":{}},
   "id":str(uuid.uuid4()),"name":"Get Pipeline","type":"n8n-nodes-base.googleSheets","typeVersion":4.5,"position":[360,-40],
   "alwaysOutputData":True,"executeOnce":True,
   "credentials":{"googleSheetsOAuth2Api":{"id":"REPLACE_SHEETS_CRED","name":"Google Sheets account"}}},
  code("Rules + match", RULES_JS, [580,-40]),
  {"parameters":{"method":"POST",
     "url":"={{ ($('Config').first().json.OLLAMA_URL || 'http://localhost:11434') + '/api/chat' }}",
     "sendBody":True,"specifyBody":"json",
     "jsonBody":"={{ JSON.stringify({ model: ($('Config').first().json.MODEL || 'llama3.2:3b'), stream:false, format:'json', keep_alive:'0', options:{ temperature:0.1, num_ctx:2048, num_predict:600 }, messages:[ { role:'user', content: $json.ai_prompt } ] }) }}",
     "options":{"timeout":300000}},
   "id":str(uuid.uuid4()),"name":"Local: classify unclear","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[800,-40],
   "onError":"continueRegularOutput"},
  code("Merge AI + emit", MERGE_JS, [1020,-40]),
  {"parameters":{"operation":"appendOrUpdate",
     "documentId":{"__rl":True,"value":SHEET,"mode":"id"},"sheetName":{"__rl":True,"value":"Inbox","mode":"name"},
     "columns":{"mappingMode":"autoMapInputData","value":{},"matchingColumns":["id"]},"options":{}},
   "id":str(uuid.uuid4()),"name":"Write Inbox","type":"n8n-nodes-base.googleSheets","typeVersion":4.5,"position":[1260,-140],
   "onError":"continueRegularOutput",
   "credentials":{"googleSheetsOAuth2Api":{"id":"REPLACE_SHEETS_CRED","name":"Google Sheets account"}}},
  {"parameters":{"conditions":{"options":{"caseSensitive":True,"typeValidation":"loose"},"combinator":"and","conditions":[
       {"id":str(uuid.uuid4()),"leftValue":"={{ $json.dedupe_key }}","rightValue":"","operator":{"type":"string","operation":"notEmpty"}},
       {"id":str(uuid.uuid4()),"leftValue":"={{ $json.category }}","rightValue":"update","operator":{"type":"string","operation":"notEquals"}},
       {"id":str(uuid.uuid4()),"leftValue":"={{ $json.category }}","rightValue":"personal","operator":{"type":"string","operation":"notEquals"}}]}},
   "id":str(uuid.uuid4()),"name":"Only tracked replies","type":"n8n-nodes-base.if","typeVersion":2,"position":[1260,80]},
  {"parameters":{"operation":"appendOrUpdate",
     "documentId":{"__rl":True,"value":SHEET,"mode":"id"},"sheetName":{"__rl":True,"value":"Pipeline","mode":"name"},
     "columns":{"mappingMode":"defineBelow","value":{
        "dedupe_key":"={{ $json.dedupe_key }}",
        "reply_status":"={{ $json.category }}",
        "last_reply":"={{ $json.date + ' · ' + $json.subject }}"
     },"matchingColumns":["dedupe_key"]},"options":{}},
   "id":str(uuid.uuid4()),"name":"Update Pipeline","type":"n8n-nodes-base.googleSheets","typeVersion":4.5,"position":[1480,80],
   "onError":"continueRegularOutput",
   "credentials":{"googleSheetsOAuth2Api":{"id":"REPLACE_SHEETS_CRED","name":"Google Sheets account"}}},
]

connections = {
  "Every 2 hours":{"main":[[{"node":"Config","type":"main","index":0}]]},
  "Run manually":{"main":[[{"node":"Config","type":"main","index":0}]]},
  "Config":{"main":[[{"node":"Search job emails","type":"main","index":0}]]},
  "Search job emails":{"main":[[{"node":"Get Pipeline","type":"main","index":0}]]},
  "Get Pipeline":{"main":[[{"node":"Rules + match","type":"main","index":0}]]},
  "Rules + match":{"main":[[{"node":"Local: classify unclear","type":"main","index":0}]]},
  "Local: classify unclear":{"main":[[{"node":"Merge AI + emit","type":"main","index":0}]]},
  "Merge AI + emit":{"main":[[{"node":"Write Inbox","type":"main","index":0},{"node":"Only tracked replies","type":"main","index":0}]]},
  "Only tracked replies":{"main":[[{"node":"Update Pipeline","type":"main","index":0}],[]]},
}
wf = {"name":"Job HUD — Responses (Gmail → Inbox + Pipeline)","nodes":nodes,"connections":connections,
      "settings":{"executionOrder":"v1"},"active":False}

p = os.path.join(HERE, "n8n_06_responses.json")
json.dump(wf, open(p,"w"), indent=2)
# paste-ready node code
open(os.path.join(HERE, "responses_rules_node_code.js"), "w").write(RULES_JS)
print("Wrote", p, "| nodes:", len(nodes))
print("Wrote responses_rules_node_code.js")
