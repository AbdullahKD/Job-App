import json, uuid, os

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = open(os.path.join(HERE, "hud_template.html")).read()

CODE = ("const TPL = " + json.dumps(TPL) + ";\n"
  "const jobs = $('Get Jobs').all().map(i=>i.json).filter(j=>j && (j.title||j.dedupe_key));\n"
  "const pipe = $('Get Pipeline').all().map(i=>i.json).filter(j=>j && (j.title||j.dedupe_key));\n"
  "let inbox = []; try { inbox = $('Get Inbox').all().map(i=>i.json).filter(j=>j && (j.subject||j.from)); } catch(e){}\n"
  "const html = TPL.replace('__JOBS__', JSON.stringify(jobs)).replace('__PIPE__', JSON.stringify(pipe)).replace('__INBOX__', JSON.stringify(inbox));\n"
  "return [{ json: { html } }];")

with open(os.path.join(HERE, "hud_build_node_code.js"),"w") as f:
    f.write(CODE)

# JSON data endpoint (GET /hud-data) so the HUD can live-refresh widgets without a full page reload
DATA_CODE = (
  "const jobs = $('Get Jobs (data)').all().map(i=>i.json).filter(j=>j && (j.title||j.dedupe_key));\n"
  "const pipe = $('Get Pipeline (data)').all().map(i=>i.json).filter(j=>j && (j.title||j.dedupe_key));\n"
  "let inbox = []; try { inbox = $('Get Inbox (data)').all().map(i=>i.json).filter(j=>j && (j.subject||j.from)); } catch(e){}\n"
  "return [{ json: { jobs, pipe, inbox } }];")

# Mark-applied endpoint (POST /pipeline-status): upserts a Pipeline row so applied jobs stay off the board
# permanently (the Pipeline persists across reloads AND discovery runs). Lives in THIS workflow so it's
# always live alongside the dashboard (no separate actions workflow to remember to publish).
NORM_PIPE = (
  "const b = $json.body || $json;\n"
  "return [{ json: {\n"
  "  dedupe_key: b.dedupe_key || '', status: b.status || 'submitted',\n"
  "  title: b.title || '', company: b.company || '', location_bucket: b.location_bucket || b.location || '',\n"
  "  applied_date: new Date().toISOString().slice(0,10)\n"
  "} }];")

SHEET_ID = "1ptcU1E8rsAIdhd49DiFcCsHZjNmUcD1B_IgRrL0RFaI"
SHEET = SHEET_ID  # hardcoded so reads work without depending on Config

def sheets_read(name, tab, pos):
    return {"parameters": {"operation": "read",
              "documentId": {"__rl": True, "value": SHEET, "mode": "id"},
              "sheetName": {"__rl": True, "value": tab, "mode": "name"}, "options": {}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleSheets",
            "typeVersion": 4.5, "position": pos, "alwaysOutputData": True, "executeOnce": True,
            "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}}

nodes = [
  {"parameters": {"httpMethod": "GET", "path": "hud", "responseMode": "responseNode", "options": {}},
   "id": str(uuid.uuid4()), "name": "Open HUD (GET /hud)", "type": "n8n-nodes-base.webhook",
   "typeVersion": 2, "position": [-260, 0], "webhookId": str(uuid.uuid4())},
  {"parameters": {"assignments": {"assignments": [
        {"id": str(uuid.uuid4()), "name": "JOBS_SHEET_ID", "value": SHEET_ID, "type": "string"}]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Config", "type": "n8n-nodes-base.set", "typeVersion": 3.4,
   "position": [-40, 0], "notes": "Same Google Sheet ID as the other workflows."},
  sheets_read("Get Jobs", "Jobs", [180, -80]),
  sheets_read("Get Pipeline", "Pipeline", [380, -80]),
  sheets_read("Get Inbox", "Inbox", [580, -80]),
  {"parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": CODE},
   "id": str(uuid.uuid4()), "name": "Build HTML", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [780, -80]},
  {"parameters": {"respondWith": "text", "responseBody": "={{ $json.html }}",
     "options": {"responseHeaders": {"entries": [{"name": "content-type", "value": "text/html; charset=utf-8"}]}}},
   "id": str(uuid.uuid4()), "name": "Serve page", "type": "n8n-nodes-base.respondToWebhook",
   "typeVersion": 1, "position": [840, -80]},
  # ----- live data endpoint (GET /hud-data) for in-page widget refresh -----
  {"parameters": {"httpMethod": "GET", "path": "hud-data", "responseMode": "responseNode", "options": {}},
   "id": str(uuid.uuid4()), "name": "Data (GET /hud-data)", "type": "n8n-nodes-base.webhook",
   "typeVersion": 2, "position": [-260, 240], "webhookId": str(uuid.uuid4())},
  sheets_read("Get Jobs (data)", "Jobs", [180, 240]),
  sheets_read("Get Pipeline (data)", "Pipeline", [380, 240]),
  sheets_read("Get Inbox (data)", "Inbox", [580, 240]),
  {"parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": DATA_CODE},
   "id": str(uuid.uuid4()), "name": "Build JSON", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [780, 240]},
  {"parameters": {"respondWith": "json", "responseBody": "={{ JSON.stringify({ jobs: $json.jobs, pipe: $json.pipe, inbox: $json.inbox }) }}",
     "options": {"responseHeaders": {"entries": [{"name": "content-type", "value": "application/json; charset=utf-8"}]}}},
   "id": str(uuid.uuid4()), "name": "Serve JSON", "type": "n8n-nodes-base.respondToWebhook",
   "typeVersion": 1, "position": [840, 240]},
  # ----- mark-applied endpoint (POST /pipeline-status): persists "applied" to the Pipeline sheet -----
  {"parameters": {"httpMethod": "POST", "path": "pipeline-status", "responseMode": "responseNode", "options": {}},
   "id": str(uuid.uuid4()), "name": "Mark applied (POST /pipeline-status)", "type": "n8n-nodes-base.webhook",
   "typeVersion": 2, "position": [-260, 460], "webhookId": str(uuid.uuid4())},
  {"parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": NORM_PIPE},
   "id": str(uuid.uuid4()), "name": "Normalise (pipeline)", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [-40, 460]},
  {"parameters": {"operation": "appendOrUpdate",
     "documentId": {"__rl": True, "value": SHEET, "mode": "id"},
     "sheetName": {"__rl": True, "value": "Pipeline", "mode": "name"},
     "columns": {"mappingMode": "defineBelow", "value": {
        "dedupe_key": "={{ $json.dedupe_key }}", "status": "={{ $json.status }}",
        "title": "={{ $json.title }}", "company": "={{ $json.company }}",
        "location_bucket": "={{ $json.location_bucket }}", "applied_date": "={{ $json.applied_date }}"
     }, "matchingColumns": ["dedupe_key"]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Set Pipeline status", "type": "n8n-nodes-base.googleSheets",
   "typeVersion": 4.5, "position": [180, 460], "onError": "continueRegularOutput",
   "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}},
  {"parameters": {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok:true, dedupe_key: $json.dedupe_key, status: $json.status }) }}", "options": {}},
   "id": str(uuid.uuid4()), "name": "Respond (pipeline)", "type": "n8n-nodes-base.respondToWebhook",
   "typeVersion": 1, "position": [400, 460]},
]
connections = {
  "Open HUD (GET /hud)": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
  "Config": {"main": [[{"node": "Get Jobs", "type": "main", "index": 0}]]},
  "Get Jobs": {"main": [[{"node": "Get Pipeline", "type": "main", "index": 0}]]},
  "Get Pipeline": {"main": [[{"node": "Get Inbox", "type": "main", "index": 0}]]},
  "Get Inbox": {"main": [[{"node": "Build HTML", "type": "main", "index": 0}]]},
  "Build HTML": {"main": [[{"node": "Serve page", "type": "main", "index": 0}]]},
  "Data (GET /hud-data)": {"main": [[{"node": "Get Jobs (data)", "type": "main", "index": 0}]]},
  "Get Jobs (data)": {"main": [[{"node": "Get Pipeline (data)", "type": "main", "index": 0}]]},
  "Get Pipeline (data)": {"main": [[{"node": "Get Inbox (data)", "type": "main", "index": 0}]]},
  "Get Inbox (data)": {"main": [[{"node": "Build JSON", "type": "main", "index": 0}]]},
  "Build JSON": {"main": [[{"node": "Serve JSON", "type": "main", "index": 0}]]},
  "Mark applied (POST /pipeline-status)": {"main": [[{"node": "Normalise (pipeline)", "type": "main", "index": 0}]]},
  "Normalise (pipeline)": {"main": [[{"node": "Set Pipeline status", "type": "main", "index": 0}]]},
  "Set Pipeline status": {"main": [[{"node": "Respond (pipeline)", "type": "main", "index": 0}]]},
}
wf = {"name": "Job HUD — Dashboard (open /hud)", "nodes": nodes, "connections": connections,
      "settings": {"executionOrder": "v1"}, "active": False}
p = os.path.join(HERE, "n8n_05_hud.json")
json.dump(wf, open(p, "w"), indent=2)
print("Wrote", p, "| nodes:", len(nodes), "| template chars:", len(TPL))
