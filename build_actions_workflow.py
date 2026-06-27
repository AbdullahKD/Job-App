import json, uuid, os

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET_ID = "1ptcU1E8rsAIdhd49DiFcCsHZjNmUcD1B_IgRrL0RFaI"

# Two tiny webhooks the HUD calls:
#   POST /webhook/mark-applied     -> set a Jobs-board row status='applied' (removes it from the board)
#   POST /webhook/pipeline-status  -> set a Pipeline row status (e.g. 'submitted' when you've applied)
# Both persist to Google Sheets so the change survives a HUD refresh (the served page is sandboxed -> no localStorage).

NORM_JOBS = r"""
const b = $json.body || $json;
return [{ json: {
  dedupe_key: b.dedupe_key || '',
  status: b.status || 'applied',
  title: b.title || '', company: b.company || '',
  location_bucket: b.location_bucket || b.location || '', url: b.url || ''
} }];
"""

NORM_PIPE = r"""
const b = $json.body || $json;
return [{ json: {
  dedupe_key: b.dedupe_key || '',
  status: b.status || 'submitted',
  title: b.title || '', company: b.company || '', location_bucket: b.location_bucket || b.location || ''
} }];
"""

def code(name, js, pos):
    return {"parameters":{"mode":"runOnceForAllItems","language":"javaScript","jsCode":js},
            "id":str(uuid.uuid4()),"name":name,"type":"n8n-nodes-base.code","typeVersion":2,"position":pos}

def webhook(name, path, pos):
    return {"parameters":{"httpMethod":"POST","path":path,"responseMode":"responseNode","options":{}},
            "id":str(uuid.uuid4()),"name":name,"type":"n8n-nodes-base.webhook","typeVersion":2,"position":pos,"webhookId":str(uuid.uuid4())}

def sheets_update(name, tab, value_map, pos):
    return {"parameters":{"operation":"appendOrUpdate",
              "documentId":{"__rl":True,"value":SHEET_ID,"mode":"id"},
              "sheetName":{"__rl":True,"value":tab,"mode":"name"},
              "columns":{"mappingMode":"defineBelow","value":value_map,"matchingColumns":["dedupe_key"]},"options":{}},
            "id":str(uuid.uuid4()),"name":name,"type":"n8n-nodes-base.googleSheets","typeVersion":4.5,"position":pos,
            "onError":"continueRegularOutput",
            "credentials":{"googleSheetsOAuth2Api":{"id":"REPLACE_SHEETS_CRED","name":"Google Sheets account"}}}

def respond(name, pos):
    return {"parameters":{"respondWith":"json","responseBody":"={{ JSON.stringify({ ok:true, dedupe_key: $json.dedupe_key, status: $json.status }) }}","options":{}},
            "id":str(uuid.uuid4()),"name":name,"type":"n8n-nodes-base.respondToWebhook","typeVersion":1,"position":pos}

nodes = [
  webhook("Mark applied (POST /mark-applied)", "mark-applied", [-280,-120]),
  code("Normalise (jobs)", NORM_JOBS, [-40,-120]),
  sheets_update("Set Jobs status", "Jobs", {
     "dedupe_key":"={{ $json.dedupe_key }}","status":"={{ $json.status }}",
     "title":"={{ $json.title }}","company":"={{ $json.company }}",
     "location_bucket":"={{ $json.location_bucket }}","url":"={{ $json.url }}"}, [200,-120]),
  respond("Respond (jobs)", [440,-120]),

  webhook("Pipeline status (POST /pipeline-status)", "pipeline-status", [-280,160]),
  code("Normalise (pipeline)", NORM_PIPE, [-40,160]),
  sheets_update("Set Pipeline status", "Pipeline", {
     "dedupe_key":"={{ $json.dedupe_key }}","status":"={{ $json.status }}",
     "title":"={{ $json.title }}","company":"={{ $json.company }}","location_bucket":"={{ $json.location_bucket }}"}, [200,160]),
  respond("Respond (pipeline)", [440,160]),
]

connections = {
  "Mark applied (POST /mark-applied)":{"main":[[{"node":"Normalise (jobs)","type":"main","index":0}]]},
  "Normalise (jobs)":{"main":[[{"node":"Set Jobs status","type":"main","index":0}]]},
  "Set Jobs status":{"main":[[{"node":"Respond (jobs)","type":"main","index":0}]]},
  "Pipeline status (POST /pipeline-status)":{"main":[[{"node":"Normalise (pipeline)","type":"main","index":0}]]},
  "Normalise (pipeline)":{"main":[[{"node":"Set Pipeline status","type":"main","index":0}]]},
  "Set Pipeline status":{"main":[[{"node":"Respond (pipeline)","type":"main","index":0}]]},
}

wf = {"name":"Job HUD — Actions (mark applied / pipeline status)","nodes":nodes,"connections":connections,
      "settings":{"executionOrder":"v1"},"active":False}
p = os.path.join(HERE, "n8n_07_actions.json")
json.dump(wf, open(p,"w"), indent=2)
print("Wrote", p, "| nodes:", len(nodes))
