import json, uuid

MASTER_CV = """Abdullah Khan Durrani — AI & Full-Stack Developer
UK | +44 7385 929077 | abdullah.durrani2010@gmail.com | linkedin.com/in/abdullah-khan-durrani-4381162a9

SUMMARY: AI and Full-Stack Developer with hands-on experience building production-grade, locally hosted AI systems for one of Pakistan's largest banks. Skilled in Python, LLMs, RAG pipelines, and end-to-end web development. Currently pursuing BSc Computer Science with AI at Buckinghamshire New University (predicted 2:1), with two AI internships.

EDUCATION: BSc (Hons) Computer Science with Artificial Intelligence, Buckinghamshire New University, UK (2023–present, predicted 2:1). Modules incl. Machine Learning, NLP, Algorithms & Data Structures, Knowledge Based Systems, Autonomous Robotics. A Levels: Maths, Accounting, Business, Physics (Cedar College, Karachi).

SKILLS: Python, C++, JavaScript, HTML5, CSS; LLMs, RAG, Machine Learning, Generative AI, NLP; N8N automation, webhooks, ElevenLabs; Streamlit, API integration, full-stack web, UI/UX; data manipulation, PDF/table extraction.

EXPERIENCE:
- AI Developer Intern, Habib Bank Limited (HBL), Karachi (Mar–Apr 2026), AI & RPA dept. Built a fully local Financial Statements Analysis Chatbot (financial PDFs, text/tables, ratio & trend analysis, custom HTML/CSS UI); a RAG-based PDF Chatbot (upload + natural-language Q&A, search/summarisation); an Excel Product Knowledge Chatbot in Streamlit.
- AI Developer Intern, Avanza Solutions, Karachi (Jun–Jul 2025), Pre-Sales. Built AI agents from scratch: a social-media AI chatbot for a client; N8N automated bots incl. a Calendar AI Bot (ElevenLabs voice) and an internal HR Agent. Translated client requirements into production-ready solutions.
- Intern, Bright Network IEUK, London (2023). Intern, EasyPaisa Digital Bank, Karachi (2022, Treasury & Operations).

PROJECTS: Financial Statements Analysis Chatbot; RAG PDF Chatbot; Excel Product Knowledge Chatbot; RAG HR AI Agent (N8N + HTML UI); Calendar AI Bot (N8N + Google Calendar/Mail + ElevenLabs); Social Media AI Bot (Facebook Messenger, Python); real-time AI Tic-Tac-Toe; supervised/unsupervised ML; multi-level 2D OOP game; full-stack multi-page website.

CERTIFICATIONS: NVIDIA Deep Learning Institute — Generative AI (2024). LANGUAGES: English, Urdu."""

BUILD_JS = r"""
// Build a single prompt asking Claude for fit + tailored CV + cover letter as JSON.
const src = $json.body || $json;            // webhook body or manual sample
const job = {
  dedupe_key: src.dedupe_key || '',
  title: src.title || '',
  company: src.company || '',
  location: src.location || src.location_bucket || '',
  url: src.url || '',
  description: src.description || src.jd || ''
};

const MASTER_CV = __MASTER_CV__;

const prompt = [
  "You are an expert UK graduate-careers CV writer. Tailor the candidate's CV to ONE job.",
  "Candidate is a new graduate who PREFERS visa sponsorship but will apply regardless; do not invent experience.",
  "",
  "=== MASTER CV ===",
  MASTER_CV,
  "",
  "=== JOB ===",
  "Title: " + job.title,
  "Company: " + job.company,
  "Location: " + job.location,
  "Description: " + (job.description || '(no description provided — infer from the title)'),
  "",
  "Return ONLY a JSON object (no markdown fences) with EXACTLY these keys:",
  '{',
  '  "fit_score": <integer 0-100, honest fit of THIS candidate to THIS job>,',
  '  "fit_reason": "<1-2 sentences: why this is or isn\'t a good fit>",',
  '  "tailored_cv": "<the full tailored CV in clean markdown, reordered & keyword-matched to the job, truthful to the master CV>",',
  '  "cover_letter": "<a concise, specific cover letter in markdown, addressed to the company, 3 short paragraphs>"',
  '}'
].join("\n");

return [{ json: { ...job, prompt } }];
""".replace("__MASTER_CV__", json.dumps(MASTER_CV))

PARSE_JS = r"""
// Parse Claude's JSON response into fields.
const raw = $json.content && $json.content[0] && $json.content[0].text ? $json.content[0].text : ($json.text || '');
let clean = raw.trim().replace(/^```(json)?/i,'').replace(/```$/,'').trim();
let data = {};
try { data = JSON.parse(clean); }
catch(e){ const m = clean.match(/\{[\s\S]*\}/); data = m ? JSON.parse(m[0]) : { fit_score:'', fit_reason:'parse_failed', tailored_cv: clean, cover_letter:'' }; }

const job = $('Build application prompt').first().json;
return [{ json: {
  dedupe_key: job.dedupe_key, title: job.title, company: job.company,
  location_bucket: job.location, url: job.url,
  fit_score: data.fit_score, fit_reason: data.fit_reason,
  cv_md: data.tailored_cv || '', cover_md: data.cover_letter || '',
  cv_title: 'CV — ' + (job.title||'Role') + ' — ' + (job.company||''),
  cover_title: 'Cover Letter — ' + (job.title||'Role') + ' — ' + (job.company||''),
  applied_date: new Date().toISOString().slice(0,10),
  status: 'applying'
}}];
"""

def anthropic_node(name, pos):
    return {
        "parameters": {
            "method": "POST", "url": "https://api.anthropic.com/v1/messages",
            "sendHeaders": True, "headerParameters": {"parameters": [
                {"name": "x-api-key", "value": "={{ $('Config').first().json.ANTHROPIC_API_KEY }}"},
                {"name": "anthropic-version", "value": "2023-06-01"},
                {"name": "content-type", "value": "application/json"}
            ]},
            "sendBody": True, "specifyBody": "json",
            "jsonBody": "={{ JSON.stringify({ model: ($('Config').first().json.MODEL || 'claude-sonnet-4-6'), max_tokens: 4000, messages: [ { role: 'user', content: $json.prompt } ] }) }}",
            "options": {}
        },
        "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2, "position": pos
    }

def gdoc_create(name, title_expr, pos):
    return {"parameters": {"operation": "create", "title": title_expr, "folderId": {"__rl": True, "value": "root", "mode": "list", "cachedResultName": "/ (My Drive)"}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleDocs", "typeVersion": 2, "position": pos,
            "credentials": {"googleDocsOAuth2Api": {"id": "REPLACE_GDOCS_CRED", "name": "Google Docs account"}}}

def gdoc_insert(name, doc_expr, text_expr, pos):
    return {"parameters": {"operation": "update", "documentURL": doc_expr,
              "actionsUi": {"actionFields": [{"action": "insert", "text": text_expr}]}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleDocs", "typeVersion": 2, "position": pos,
            "credentials": {"googleDocsOAuth2Api": {"id": "REPLACE_GDOCS_CRED", "name": "Google Docs account"}}}

def drive_share(name, file_expr, pos):
    return {"parameters": {"operation": "share", "fileId": {"__rl": True, "value": file_expr, "mode": "id"},
              "permissionsUi": {"permissionsValues": {"role": "reader", "type": "anyone"}}, "options": {}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleDrive", "typeVersion": 3, "position": pos,
            "credentials": {"googleDriveOAuth2Api": {"id": "REPLACE_GDRIVE_CRED", "name": "Google Drive account"}}}

nodes = [
  {"parameters": {"httpMethod": "POST", "path": "apply-job", "responseMode": "responseNode", "options": {}},
   "id": str(uuid.uuid4()), "name": "Apply webhook", "type": "n8n-nodes-base.webhook", "typeVersion": 2, "position": [-260, -40], "webhookId": str(uuid.uuid4())},
  {"parameters": {}, "id": str(uuid.uuid4()), "name": "Run manually", "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "position": [-260, 220]},
  {"parameters": {"assignments": {"assignments": [
        {"id": str(uuid.uuid4()), "name": "title", "value": "AI Engineer", "type": "string"},
        {"id": str(uuid.uuid4()), "name": "company", "value": "SBS", "type": "string"},
        {"id": str(uuid.uuid4()), "name": "location", "value": "United Kingdom", "type": "string"},
        {"id": str(uuid.uuid4()), "name": "dedupe_key", "value": "sbs|ai engineer|uk", "type": "string"},
        {"id": str(uuid.uuid4()), "name": "description", "value": "Seeking a skilled AI Engineer to build LLM/RAG systems in Python.", "type": "string"}]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Sample job (test)", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [-40, 220]},
  {"parameters": {"assignments": {"assignments": [
        {"id": str(uuid.uuid4()), "name": "ANTHROPIC_API_KEY", "value": "", "type": "string"},
        {"id": str(uuid.uuid4()), "name": "MODEL", "value": "claude-sonnet-4-6", "type": "string"},
        {"id": str(uuid.uuid4()), "name": "JOBS_SHEET_ID", "value": "", "type": "string"}]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Config", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [-40, -40],
   "notes": "Anthropic key + same Google Sheet ID."},
  {"parameters": {"mode": "runOnceForEachItem", "language": "javaScript", "jsCode": BUILD_JS},
   "id": str(uuid.uuid4()), "name": "Build application prompt", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [180, 60]},
  anthropic_node("Claude: tailor", [400, 60]),
  {"parameters": {"mode": "runOnceForEachItem", "language": "javaScript", "jsCode": PARSE_JS},
   "id": str(uuid.uuid4()), "name": "Parse result", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [620, 60]},
  gdoc_create("Create CV doc", "={{ $json.cv_title }}", [840, -80]),
  gdoc_insert("Insert CV text", "={{ $json.id || $json.documentId }}", "={{ $('Parse result').item.json.cv_md }}", [1060, -80]),
  drive_share("Share CV", "={{ $('Create CV doc').item.json.id || $('Create CV doc').item.json.documentId }}", [1280, -80]),
  gdoc_create("Create cover doc", "={{ $('Parse result').item.json.cover_title }}", [840, 200]),
  gdoc_insert("Insert cover text", "={{ $json.id || $json.documentId }}", "={{ $('Parse result').item.json.cover_md }}", [1060, 200]),
  drive_share("Share cover", "={{ $('Create cover doc').item.json.id || $('Create cover doc').item.json.documentId }}", [1280, 200]),
  {"parameters": {"operation": "append",
     "documentId": {"__rl": True, "value": "={{ $('Config').first().json.JOBS_SHEET_ID }}", "mode": "id"},
     "sheetName": {"__rl": True, "value": "Pipeline", "mode": "name"},
     "columns": {"mappingMode": "defineBelow", "value": {
        "dedupe_key": "={{ $('Parse result').item.json.dedupe_key }}",
        "title": "={{ $('Parse result').item.json.title }}",
        "company": "={{ $('Parse result').item.json.company }}",
        "location_bucket": "={{ $('Parse result').item.json.location_bucket }}",
        "url": "={{ $('Parse result').item.json.url }}",
        "status": "applying",
        "tailored_cv": "={{ 'https://docs.google.com/document/d/' + ($('Create CV doc').item.json.id || $('Create CV doc').item.json.documentId) + '/edit' }}",
        "cover_letter": "={{ 'https://docs.google.com/document/d/' + ($('Create cover doc').item.json.id || $('Create cover doc').item.json.documentId) + '/edit' }}",
        "applied_date": "={{ $('Parse result').item.json.applied_date }}",
        "notes": "={{ 'Fit ' + $('Parse result').item.json.fit_score + ': ' + $('Parse result').item.json.fit_reason }}"
     }, "matchingColumns": ["dedupe_key"]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Save to Pipeline", "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.5, "position": [1500, 60],
   "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}},
  {"parameters": {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok:true, fit_score: $('Parse result').item.json.fit_score, cv: 'https://docs.google.com/document/d/' + ($('Create CV doc').item.json.id || $('Create CV doc').item.json.documentId) + '/edit', cover: 'https://docs.google.com/document/d/' + ($('Create cover doc').item.json.id || $('Create cover doc').item.json.documentId) + '/edit' }) }}", "options": {}},
   "id": str(uuid.uuid4()), "name": "Respond", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1, "position": [1720, 60]},
]

connections = {
  "Apply webhook": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
  "Run manually": {"main": [[{"node": "Sample job (test)", "type": "main", "index": 0}]]},
  "Sample job (test)": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
  "Config": {"main": [[{"node": "Build application prompt", "type": "main", "index": 0}]]},
  "Build application prompt": {"main": [[{"node": "Claude: tailor", "type": "main", "index": 0}]]},
  "Claude: tailor": {"main": [[{"node": "Parse result", "type": "main", "index": 0}]]},
  "Parse result": {"main": [[{"node": "Create CV doc", "type": "main", "index": 0}, {"node": "Create cover doc", "type": "main", "index": 0}]]},
  "Create CV doc": {"main": [[{"node": "Insert CV text", "type": "main", "index": 0}]]},
  "Insert CV text": {"main": [[{"node": "Share CV", "type": "main", "index": 0}]]},
  "Create cover doc": {"main": [[{"node": "Insert cover text", "type": "main", "index": 0}]]},
  "Insert cover text": {"main": [[{"node": "Share cover", "type": "main", "index": 0}]]},
  "Share CV": {"main": [[{"node": "Save to Pipeline", "type": "main", "index": 0}]]},
  "Share cover": {"main": [[{"node": "Save to Pipeline", "type": "main", "index": 0}]]},
  "Save to Pipeline": {"main": [[{"node": "Respond", "type": "main", "index": 0}]]},
}

wf = {"name": "Job HUD — Apply (tailor CV + cover letter)", "nodes": nodes,
      "connections": connections, "settings": {"executionOrder": "v1"}, "active": False}

p = "/sessions/blissful-optimistic-clarke/mnt/Automated Job Applications/n8n_03_apply.json"
json.dump(wf, open(p, "w"), indent=2)
print("Wrote", p, "| nodes:", len(nodes))
