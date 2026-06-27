import json, uuid

JS = r"""
// Parse Gmail job-alert emails into normalised job rows.
// Input: Gmail messages (subject + snippet). Output: job rows for Sheets append.

const STRONG = ['ai','artificial intelligence','machine learning','llm','rag','python','nlp','generative','automation','data scientist','engineer','developer','software'];
const NEG = ['retail','sales assistant','cashier','warehouse','driver','cleaner','supermarket','seasonal','colleague','waiter','barista','care assistant','security guard'];

const BUCKETS = [
  ['UK', ['united kingdom','uk','england','scotland','wales','london','manchester','birmingham','bristol','reading','cambridge','oxford','leeds','glasgow','edinburgh','wycombe']],
  ['Remote', ['remote','anywhere','work from home']],
  ['Europe', ['ireland','dublin','germany','berlin','netherlands','amsterdam','france','paris','spain','portugal','switzerland','sweden','poland','europe']],
  ['Middle East', ['uae','dubai','abu dhabi','qatar','saudi','riyadh','bahrain','kuwait','oman','middle east']],
];
const bucketOf = (s) => { const l=(s||'').toLowerCase(); for(const[n,k]of BUCKETS) if(k.some(x=>l.includes(x))) return n; return 'Other'; };
const norm = s => (s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();

// Parse "Title at Company" or "Company is hiring for Title" or "Title: ..."
function parse(subject){
  let title='', company='';
  let m = subject.match(/^(.*?)\s+at\s+(.+)$/i);
  if(m){ title=m[1]; company=m[2]; }
  else { m = subject.match(/^(.*?)\s+is hiring(?: for)?\s+(.+)$/i); if(m){ company=m[1]; title=m[2]; } }
  if(!title) title = subject;
  title = title.replace(/\s*\+\s*\d+\s+(new|more).*$/i,'').trim();
  company = company.replace(/\s+and\s+\d+.*$/i,'').replace(/\s+and more.*$/i,'').trim();
  return { title, company };
}

const KNOWN_ALERT_SENDERS = ['linkedin.com','indeed.com','totaljobs','studysmarter','reed.co.uk','glassdoor','cv-library','milkround','prospects','gradcracker','brightnetwork'];

const out = [];
for (const it of $input.all()) {
  const j = it.json || {};
  const subject = j.subject || (j.Subject) || '';
  const sender  = (j.from || j.From || j.sender || '').toLowerCase();
  const snippet = j.snippet || '';
  if (!subject) continue;
  if (!KNOWN_ALERT_SENDERS.some(s => sender.includes(s))) continue;
  const text = (subject + ' ' + snippet).toLowerCase();
  if (!STRONG.some(k => text.includes(k))) continue;
  if (NEG.some(k => text.includes(k))) continue;
  const { title, company } = parse(subject);
  const bucket = bucketOf(subject + ' ' + snippet);
  out.push({ json: {
    title, company, location: bucket==='Other'?'':bucket, location_bucket: bucket,
    url: '', date_posted: (j.date||'').slice(0,10), description: snippet,
    source: 'Gmail (' + (sender.split('@').pop()||'') + ')',
    dedupe_key: norm(company)+'|'+norm(title)+'|'+norm(bucket),
    match_score: 60, status: 'new', first_seen: new Date().toISOString().slice(0,10)
  }});
}
return out;
"""

config_node = {
  "parameters": {
    "assignments": {"assignments": [
      {"id": str(uuid.uuid4()), "name": "JOBS_SHEET_ID", "value": "", "type": "string"},
    ]},
    "options": {}
  },
  "id": str(uuid.uuid4()), "name": "Config", "type": "n8n-nodes-base.set",
  "typeVersion": 3.4, "position": [20, 100],
  "notes": "Paste the same Google Sheet ID you used in the discovery workflow."
}
SHEET_ID_EXPR = "={{ $('Config').first().json.JOBS_SHEET_ID }}"

wf = {
  "name": "Job HUD — Gmail Alert Parser",
  "nodes": [
    {"parameters": {"rule": {"interval": [{"field": "days", "triggerAtHour": 7, "triggerAtMinute": 15}]}},
     "id": str(uuid.uuid4()), "name": "Daily 7:15am", "type": "n8n-nodes-base.scheduleTrigger",
     "typeVersion": 1.2, "position": [-220, 0]},
    {"parameters": {}, "id": str(uuid.uuid4()), "name": "Run manually",
     "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "position": [-220, 200]},
    config_node,
    {"parameters": {
        "resource": "message", "operation": "getAll", "returnAll": False, "limit": 50,
        "filters": {"q": "newer_than:2d (from:linkedin.com OR from:indeed.com OR from:totaljobs OR from:studysmarter OR from:reed.co.uk OR from:milkround OR from:gradcracker)"},
        "options": {}},
     "id": str(uuid.uuid4()), "name": "Search job emails", "type": "n8n-nodes-base.gmail",
     "typeVersion": 2.1, "position": [240, 100],
     "credentials": {"gmailOAuth2": {"id": "REPLACE_GMAIL_CRED", "name": "Gmail account"}}},
    {"parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": JS},
     "id": str(uuid.uuid4()), "name": "Parse alerts", "type": "n8n-nodes-base.code",
     "typeVersion": 2, "position": [460, 100]},
    {"parameters": {
        "operation": "append",
        "documentId": {"__rl": True, "value": SHEET_ID_EXPR, "mode": "id"},
        "sheetName": {"__rl": True, "value": "Jobs", "mode": "name"},
        "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": ["dedupe_key"]},
        "options": {}},
     "id": str(uuid.uuid4()), "name": "Append new jobs", "type": "n8n-nodes-base.googleSheets",
     "typeVersion": 4.5, "position": [680, 100],
     "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}},
  ],
  "connections": {
    "Daily 7:15am": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
    "Run manually": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
    "Config": {"main": [[{"node": "Search job emails", "type": "main", "index": 0}]]},
    "Search job emails": {"main": [[{"node": "Parse alerts", "type": "main", "index": 0}]]},
    "Parse alerts": {"main": [[{"node": "Append new jobs", "type": "main", "index": 0}]]},
  },
  "settings": {"executionOrder": "v1"}, "active": False
}

p = "/sessions/blissful-optimistic-clarke/mnt/Automated Job Applications/n8n_02_gmail.json"
json.dump(wf, open(p,"w"), indent=2)
print("Wrote", p, "| nodes:", len(wf["nodes"]))
