import json, uuid, os

HERE = os.path.dirname(os.path.abspath(__file__))
MASTER = json.load(open(os.path.join(HERE, "master_cv.json")))
MASTER_JSON = json.dumps(MASTER)  # embedded verbatim into both code nodes

# ----------------------------------------------------------------------------
# NODE 1 CODE: Build agent prompt
#   Gives the local/Claude model a COMPACT catalog of the candidate's REAL
#   experiences/projects/skills and asks it ONLY to select + prioritise + write
#   a tailored summary and cover letter. Keeps tokens low for llama3.2:3b.
# ----------------------------------------------------------------------------
BUILD_JS = r"""
// === Build the tailoring prompt (selection-based, low-token for llama3.2:3b) ===
const src = $json.body || $json;
const job = {
  dedupe_key: src.dedupe_key || '',
  title: src.title || '',
  company: src.company || '',
  location: src.location || src.location_bucket || '',
  url: src.url || '',
  description: src.description || src.jd || '',
  needs_sponsorship: src.needs_sponsorship || 'Yes',
  engine: (src.engine === 'claude') ? 'claude' : 'local'
};
const CV = __MASTER_CV__;

const expCatalog = CV.experience
  .map(e => `- ${e.title} @ ${e.company} (${e.dates}) | focus: ${(e.tags||[]).join(', ')}`)
  .join("\n");
const projCatalog = []
  .concat((CV.projects || []).map(p => `- ${p.name}${p.meta ? ' (' + p.meta + ')' : ''}`))
  .concat(((CV.other_projects && CV.other_projects.items) || []).map(p => `- ${p.replace(/\s*\([^)]*\)\s*$/, '')}`))
  .join("\n");
const allSkills = CV.skills_flat || [];

const prompt = [
"You are a UK graduate-careers adviser tailoring ONE candidate's CV and cover letter to ONE job.",
"You NEVER invent experience, employers, skills, or qualifications. Use ONLY what is listed below.",
"",
"Output ONLY minified JSON (no commentary, no markdown fences). Produce these fields:",
"1. matched_keywords: the most important skills/tools/keywords from the job posting.",
"2. key_skills: from the candidate's skills list ONLY, the ones most relevant to this job, most-relevant-first. NEVER add a skill that is not in the list.",
"3. summary: a tailored professional summary of 3-4 sentences written in the candidate's own natural voice — like a real human CV summary, NOT buzzword-heavy or obviously AI-written. Tailor it to THIS role's main requirements using the candidate's REAL background. You may mention one flagship project if highly relevant. Use ONLY technologies the candidate actually has; never claim a tool just because the job asks for it.",
"4. cover_letter: the BODY only, 3-4 substantial paragraphs (no greeting, no 'Dear', no sign-off, no signature, no [bracketed placeholders]). Make it sound genuinely HUMAN, confident and specific — never generic, templated or obviously AI-written. Para1: genuine enthusiasm for the EXACT role at " + job.company + " plus the candidate's academic foundation (BSc Computer Science with Artificial Intelligence at Buckinghamshire New University). Para2: the most relevant experience with concrete projects and technologies actually built. Para3: other relevant work and the key skills this role needs that the candidate genuinely has. Confident UK English, specific, no cliches ('passionate','team player','dynamic','synergy'); refer to the company by its real name '" + job.company + "'.",
"5. fit_score (0-100) and fit_reason (one honest line).",
"6. CRITIC: gaps (up to 3 important job requirements the candidate does NOT clearly meet) and suggestions (up to 3 short, truthful ways to strengthen the application).",
"7. missing_keywords: up to 8 important skills/tools/keywords from THIS job posting that are NOT already in the candidate's skills list — the honest ATS gaps to be aware of or upskill in. Only list genuine gaps; NEVER list anything the candidate already has.",
"8. recruiter_msg: a concise LinkedIn/email note (4-6 sentences, under 120 words) to a recruiter or hiring manager for THIS role. Goal: spark interest and earn a reply, NOT ask for a favour. Open with a specific hook tied to the role/company, give the single most relevant proof point from the candidate's REAL background, and end with a light, low-pressure invitation to connect. First person, warm and confident; no greeting line, no signature, no [placeholders] (those are handled separately).",
"",
"This is an entry-level new graduate; never claim senior titles or many years of experience.",
"Candidate needs visa sponsorship: " + job.needs_sponsorship + ". Do not mention sponsorship unless the job explicitly requires it.",
"",
"=== CANDIDATE EXPERIENCE (context) ===",
expCatalog,
"=== CANDIDATE OTHER PROJECTS (context) ===",
projCatalog,
"=== CANDIDATE SKILLS (key_skills must come ONLY from this list) ===",
allSkills.join(", "),
"",
"=== JOB ===",
"Title: " + job.title,
"Company: " + job.company,
"Location: " + job.location,
"Description: " + (job.description || '(no description provided - infer typical requirements from the title)'),
"",
"Fill EVERY field with real, specific content for THIS candidate and job. Do NOT return empty strings and do NOT copy the placeholder shape below. Output ONLY a JSON object with exactly these keys:",
'{"fit_score":<integer 0-100>,"fit_reason":"<one line>","matched_keywords":["..."],"key_skills":["..."],"summary":"<3-4 sentences>","cover_letter":"<3 short paragraphs>","gaps":["..."],"suggestions":["..."],"missing_keywords":["..."],"recruiter_msg":"<4-6 sentences>"}'
].join("\n");

return [{ json: { ...job, prompt } }];
""".replace("__MASTER_CV__", MASTER_JSON)

# ----------------------------------------------------------------------------
# NODE 2 CODE: Parse + assemble CV (deterministic)
#   Parses the model JSON, validates every selection against the REAL master CV
#   (drops anything invented), then assembles the final CV in code. Contact
#   details, dates, employers and bullets always come from master data, so the
#   model can never fabricate them. Summary + cover letter come from the model
#   (with safe fallbacks).
# ----------------------------------------------------------------------------
ASSEMBLE_JS = r"""
// === Parse model output, validate against real data, assemble CV ===
const raw = ($json.message && $json.message.content)
  || ($json.content && $json.content[0] && $json.content[0].text)
  || $json.response || $json.text || '';
let clean = String(raw).trim().replace(/^```(json)?/i, '').replace(/```$/, '').trim();
let d = {};
try { d = JSON.parse(clean); }
catch (e) { const m = clean.match(/\{[\s\S]*\}/); d = m ? (function(){ try { return JSON.parse(m[0]); } catch(_) { return {}; } })() : {}; }
if (!d || typeof d !== 'object' || Array.isArray(d)) d = {};
// --- resilient salvage: recover fields even if the JSON was truncated / malformed (common on llama3.2:3b) ---
const ph = s => !s || /^[\s.<>\-–]*$/.test(String(s)) || String(s).replace(/[^a-z0-9]/gi,'').length < 2;  // empty / placeholder
['summary','cover_letter','recruiter_msg','fit_reason'].forEach(k => { if (typeof d[k] === 'string' && ph(d[k])) d[k] = ''; });
function grabStr(key){ const m = clean.match(new RegExp('"'+key+'"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"')); if(!m) return undefined; const v = m[1].replace(/\\n/g,'\n').replace(/\\t/g,' ').replace(/\\"/g,'"').replace(/\\\\/g,'\\').trim(); return ph(v)?undefined:v; }
function grabArr(key){ const m = clean.match(new RegExp('"'+key+'"\\s*:\\s*\\[([\\s\\S]*?)\\]')); if(!m) return undefined; const out=[]; const re=/"((?:[^"\\]|\\.)*)"/g; let mm; while((mm=re.exec(m[1]))){ const v=mm[1].replace(/\\"/g,'"').trim(); if(!ph(v)) out.push(v); } return out.length?out:undefined; }
['summary','cover_letter','recruiter_msg','fit_reason'].forEach(k => { if (ph(d[k])) { const v = grabStr(k); if (v) d[k] = v; } });
['key_skills','matched_keywords','missing_keywords','gaps','suggestions'].forEach(k => { if (!Array.isArray(d[k]) || !d[k].length) { const a = grabArr(k); if (a) d[k] = a; } });
if (d.fit_score === undefined || d.fit_score === '') { const m = clean.match(/"fit_score"\s*:\s*"?(\d{1,3})/); if (m) d.fit_score = parseInt(m[1],10); }

const CV = __MASTER_CV__;
const job = $('Build agent prompt').first().json;
const c = CV.contact;
const skillsFlat = CV.skills_flat || [];
const skillLc = skillsFlat.map(s => s.toLowerCase());

// validate model's key_skills against the real list, then reorder the flat list (relevant first)
let keySkills = Array.isArray(d.key_skills)
  ? d.key_skills.map(s => skillsFlat[skillLc.indexOf(String(s).toLowerCase())]).filter(Boolean)
  : [];
keySkills = [...new Set(keySkills)];

// --- per-job relevance ordering (deterministic, keeps exact wording, no fabrication) ---
const STOP = new Set(['the','and','for','with','you','your','our','this','that','will','work','team','using','build','role','job','are','was','have','has','from','into','their','they','who','what','which','able','etc','a','an','to','of','in','on','at','as']);
const jdText = ((job.title || '') + ' ' + (job.description || '')).toLowerCase();
const jdTokens = new Set(jdText.split(/[^a-z0-9+#.]+/).filter(w => w.length > 2 && !STOP.has(w)));
function rel(text){ const seen = new Set(); let n = 0; for (const w of String(text||'').toLowerCase().split(/[^a-z0-9+#.]+/)) { if (w.length > 2 && !seen.has(w) && jdTokens.has(w)) { seen.add(w); n++; } } return n; }
function byRel(arr, textOf){ return arr.map((x, i) => ({ x, i, s: rel(textOf(x)) })).sort((a, b) => (b.s - a.s) || (a.i - b.i)).map(o => o.x); }

const restSkills = byRel(skillsFlat.filter(s => !keySkills.includes(s)), s => s);
const orderedSkills = keySkills.concat(restSkills);

let summary = (typeof d.summary === 'string' && d.summary.trim()) ? d.summary.trim() : CV.summary_master;
// guard: never let a thin/weak model summary downgrade the master one
if (summary !== CV.summary_master && summary.replace(/\s+/g,' ').length < Math.max(180, Math.floor(CV.summary_master.length * 0.6))) summary = CV.summary_master;

// --- assemble CV markdown in the candidate's OWN layout (matches their real CV) ---
const L = [];
L.push(`# ${c.name}`);
L.push(`${c.phone} | ${c.email} | ${c.linkedin}`);
if (c.right_to_work) L.push(`*Right to work: ${c.right_to_work}*`);
L.push("");
L.push(summary);                          // summary as the opening paragraph, no heading
L.push("");
L.push("## Technical Skills");
const SK = CV.skills || {};
const skCats = Object.keys(SK);
if (skCats.length) {
  skCats.forEach(cat => { const arr = byRel(SK[cat] || [], s => s); if (arr.length) L.push(`- **${cat}:** ${arr.join(", ")}`); });
} else {
  L.push(orderedSkills.join(", ") + ".");   // fallback to flat list if no categories defined
}
L.push("");
// shared renderer for a rich project entry (name / meta / description / stack)
function pushProject(p){
  L.push(`### ${p.name}`);
  if (p.meta) L.push(`*${p.meta}*`);
  if (p.description) L.push(p.description);
  if (p.stack) L.push(`Stack: ${p.stack}`);
}
L.push("## Education");
CV.education.forEach(ed => {
  L.push(`### ${ed.institution}, ${ed.location} — ${ed.qualification}`);
  L.push(`*${ed.dates}${ed.grade ? '  ·  ' + ed.grade : ''}*`);
  if (ed.dissertation) {
    if (typeof ed.dissertation === 'object') { pushProject(ed.dissertation); }
    else { L.push(`**Dissertation:** ${ed.dissertation}`); if (ed.dissertation_skills) L.push(`Skills: ${ed.dissertation_skills}`); }
  }
  if (ed.subjects) L.push(`Subjects: ${ed.subjects}`);
  (ed.activities || []).forEach(a => L.push(`- ${a}`));
  L.push("");
});
L.push("## Experience");
// condense a role only when it shares NONE of the candidate's skills with this JD, yet other roles do
const skillToks = new Set((skillsFlat||[]).reduce((a,s)=>a.concat(s.toLowerCase().split(/[^a-z0-9+#.]+/)), []).filter(w => w.length > 2));
function strongRel(text){ const t = String(text||'').toLowerCase(); let n=0; const seen=new Set(); for(const w of skillToks){ if(!seen.has(w) && jdTokens.has(w) && t.includes(w)){ seen.add(w); n++; } } return n; }
function expText(e){ return (e.context||'') + ' ' + (e.lead_bullets||[]).join(' ') + ' ' + (e.trail_bullets||[]).join(' ') + ' '
  + (e.projects||[]).map(p => p.name + ' ' + (p.description||'') + ' ' + (p.stack||'')).join(' ') + ' '
  + (Array.isArray(e.groups) ? e.groups.map(g => g.name + ' ' + (g.bullets||[]).join(' ')).join(' ') : (e.bullets||[]).join(' ')); }
const expStrong = CV.experience.map(e => strongRel(expText(e)));
const maxStrong = Math.max(0, ...expStrong);
CV.experience.forEach((e, ei) => {
  L.push(`### ${e.company}, ${e.location} — ${e.title}`);
  L.push(`*${e.dates}*`);
  if (e.context) L.push(e.context);
  // condense an off-topic role (no shared skills with this JD) while other roles are on-topic
  const condense = CV.experience.length > 1 && maxStrong > 0 && expStrong[ei] === 0;
  if (!condense) (e.lead_bullets || []).forEach(b => L.push(`- ${b}`));
  if (Array.isArray(e.projects) && e.projects.length) {
    if (e.projects_intro && !condense) L.push(e.projects_intro);
    const ps = byRel(e.projects, p => p.name + ' ' + (p.description||'') + ' ' + (p.stack||''));
    (condense ? ps.slice(0,1) : ps).forEach(p => pushProject(p));
  }
  if (Array.isArray(e.groups)) {
    if (condense) {
      byRel(e.groups.reduce((a,g)=>a.concat(g.bullets||[]), []), b => b).slice(0,2).forEach(b => L.push(`- ${b}`));
    } else {
      byRel(e.groups, g => g.name + ' ' + (g.bullets||[]).join(' ')).forEach(g => { L.push(`**${g.name}**`); byRel(g.bullets||[], b => b).forEach(b => L.push(`- ${b}`)); });
    }
  } else if (Array.isArray(e.bullets)) {
    const bs = byRel(e.bullets, b => b);
    (condense ? bs.slice(0,2) : bs).forEach(b => L.push(`- ${b}`));
  }
  if (!condense) (e.trail_bullets || []).forEach(b => L.push(`- ${b}`));
  L.push("");
});
// Other Projects: rich entries (e.g. ClipForge) ordered by relevance, then the GitHub one-liners
const op = CV.other_projects || {};
const opProjects = byRel(op.projects || [], p => p.name + ' ' + (p.description||'') + ' ' + (p.stack||''));
if (opProjects.length || (op.items || []).length) {
  L.push("## Other Projects");
  if (op.github) L.push(`GitHub: ${op.github}`);
  opProjects.forEach(p => pushProject(p));
  (op.items || []).forEach(p => L.push(`- ${p}`));
  L.push("");
}
const cv_md = L.join("\n").replace(/\n+$/, "");

// --- cover letter: LLM body + deterministic header/greeting/signature (matches template) ---
let body = (typeof d.cover_letter === 'string' ? d.cover_letter : '').trim();
body = body.replace(/^\s*dear[^\n]*\n+/i, '');                               // strip any greeting the model added
body = body.replace(/\n+\s*(sincerely|kind regards|best regards|yours (sincerely|faithfully)|regards|warm regards)[\s,]*[\s\S]*$/i, ''); // strip sign-off onward
body = body.replace(/\[[^\]]*\]/g, '').trim();                               // remove any [placeholders]
if (!body) {
  body = `I am writing to apply for the ${job.title || 'role'} at ${job.company || 'your organisation'}. ${CV.summary_master}\n\nMy hands-on experience building production AI systems, combined with my BSc in Computer Science with Artificial Intelligence, has prepared me to contribute from day one. I would welcome the chance to discuss how my background fits this role.`;
}
const today = new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
const cover_md = [
  `# ${c.name}`,
  `${c.phone} | ${c.email}`,
  today,
  "",
  `**Subject: Application for ${job.title || 'role'}${job.company ? ' at ' + job.company : ''}**`,
  "",
  "Dear Hiring Team,",
  "",
  body,
  "",
  "Sincerely,",
  c.name
].join("\n");

// clean, markdown-free text for Google Docs (no * or # symbols)
function mdToPlain(s){return String(s||'').split('\n').map(function(raw){
  if(/^### /.test(raw)) return raw.slice(4).replace(/\*\*(.+?)\*\*/g,'$1');
  if(/^## /.test(raw)) return raw.slice(3).toUpperCase();
  if(/^# /.test(raw)) return raw.slice(2);
  if(/^- /.test(raw)) return '• ' + raw.slice(2).replace(/\*\*(.+?)\*\*/g,'$1');
  return raw.replace(/\*\*(.+?)\*\*/g,'$1').replace(/^\*([^*].*?)\*$/,'$1');
}).join('\n');}
const cv_txt = mdToPlain(cv_md);
const cover_txt = mdToPlain(cover_md);

const kw = Array.isArray(d.matched_keywords) ? d.matched_keywords.join(', ') : '';
const gaps = Array.isArray(d.gaps) ? d.gaps.map(x => String(x).trim()).filter(Boolean).slice(0, 3) : [];
const suggestions = Array.isArray(d.suggestions) ? d.suggestions.map(x => String(x).trim()).filter(Boolean).slice(0, 3) : [];
const fit = (typeof d.fit_score === 'number') ? d.fit_score : (/^\d{1,3}$/.test(String(d.fit_score)) ? parseInt(d.fit_score, 10) : '');

// --- missing_keywords = honest ATS gaps: keep ONLY terms the candidate does NOT already have ---
const haveLc = skillLc.slice();
const missingKw = (Array.isArray(d.missing_keywords) ? d.missing_keywords : [])
  .map(x => String(x).trim()).filter(Boolean)
  .filter(x => { const l = x.toLowerCase(); return !haveLc.some(s => s === l || s.includes(l) || l.includes(s)); })
  .filter((x, i, a) => a.findIndex(y => y.toLowerCase() === x.toLowerCase()) === i)
  .slice(0, 8);

// --- recruiter hook message: strip any greeting/sign-off/placeholders the model added; deterministic fallback ---
let recruiterMsg = (typeof d.recruiter_msg === 'string' ? d.recruiter_msg : '').trim();
recruiterMsg = recruiterMsg.replace(/^\s*(hi|hello|hey|dear)\b[^\n]*\n+/i, '');
recruiterMsg = recruiterMsg.replace(/\n+\s*(thanks|thank you|best|kind regards|warm regards|regards|cheers|sincerely)\b[\s,]*[\s\S]*$/i, '');
recruiterMsg = recruiterMsg.replace(/\[[^\]]*\]/g, '').trim();
if (!recruiterMsg) {
  recruiterMsg = `I came across the ${job.title || 'role'}${job.company ? ' at ' + job.company : ''} and it lines up closely with the AI systems I build. Most recently I built a fully local financial-document analysis chatbot during my AI internship at HBL (Pakistan's largest bank), using Python, LLMs and RAG. I'm finishing a BSc in Computer Science with Artificial Intelligence and would genuinely like to learn more about the team. Would you be open to a quick chat?`;
}
// did the model actually return usable tailoring? judge from the FINAL validated values, not raw placeholders.
const modelCover = (typeof d.cover_letter === 'string' && d.cover_letter.trim().length > 40);
const tailored = ((summary && summary !== CV.summary_master) || keySkills.length > 0 || (kw && kw.length > 0) || missingKw.length > 0 || modelCover) ? 'yes' : 'no';
return [{ json: {
  dedupe_key: job.dedupe_key, title: job.title, company: job.company,
  location_bucket: job.location, url: job.url, engine: job.engine,
  fit_score: fit, fit_reason: d.fit_reason || '', matched_keywords: kw,
  key_skills: keySkills.join(', '),
  gaps: gaps.join(' | '), suggestions: suggestions.join(' | '),
  missing_keywords: missingKw.join(', '), recruiter_msg: recruiterMsg, tailored,
  cv_md, cover_md, cv_txt, cover_txt,
  cv_title: 'CV — ' + (job.company || 'Company') + ' — ' + (job.title || 'Role') + ' — Abdullah Khan Durrani',
  cover_title: 'Cover Letter — ' + (job.company || 'Company') + ' — ' + (job.title || 'Role') + ' — Abdullah Khan Durrani',
  applied_date: new Date().toISOString().slice(0, 10), status: 'applying'
} }];
""".replace("__MASTER_CV__", MASTER_JSON)


def gdoc_create(name, title_expr, pos):
    return {"parameters": {"operation": "create", "title": title_expr, "folderId": {"__rl": True, "value": "={{ $('Config').first().json.DRIVE_FOLDER_ID || 'root' }}", "mode": "id"}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleDocs", "typeVersion": 2, "position": pos,
            "onError": "continueRegularOutput",
            "credentials": {"googleDocsOAuth2Api": {"id": "REPLACE_GDOCS_CRED", "name": "Google Docs account"}}}

def gdoc_insert(name, doc_expr, text_expr, pos):
    return {"parameters": {"operation": "update", "documentURL": doc_expr,
              "actionsUi": {"actionFields": [{"action": "insert", "text": text_expr}]}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleDocs", "typeVersion": 2, "position": pos,
            "onError": "continueRegularOutput",
            "credentials": {"googleDocsOAuth2Api": {"id": "REPLACE_GDOCS_CRED", "name": "Google Docs account"}}}

def drive_share(name, file_expr, pos):
    return {"parameters": {"operation": "share", "fileId": {"__rl": True, "value": file_expr, "mode": "id"},
              "permissionsUi": {"permissionsValues": {"role": "reader", "type": "anyone"}}, "options": {}},
            "id": str(uuid.uuid4()), "name": name, "type": "n8n-nodes-base.googleDrive", "typeVersion": 3, "position": pos,
            "onError": "continueRegularOutput",
            "credentials": {"googleDriveOAuth2Api": {"id": "REPLACE_GDRIVE_CRED", "name": "Google Drive account"}}}

ollama_node = {
  "parameters": {"method": "POST",
    "url": "={{ ($('Config').first().json.OLLAMA_URL || 'http://localhost:11434') + '/api/chat' }}",
    "sendBody": True, "specifyBody": "json",
    "jsonBody": "={{ JSON.stringify({ model: ($('Config').first().json.MODEL || 'llama3.2:3b'), stream: false, format: 'json', keep_alive: '5m', options: { temperature: 0.3, top_p: 0.9, repeat_penalty: 1.1, num_ctx: 6144, num_predict: 3200 }, messages: [ { role: 'system', content: 'You are an elite UK graduate-careers adviser and ATS optimisation expert. Follow the user instructions exactly. Output ONLY valid minified JSON matching the requested schema, no commentary or markdown fences. Keep the cover_letter to 3 short paragraphs so the JSON always closes. Never fabricate experience, skills, or qualifications the candidate does not have.' }, { role: 'user', content: $json.prompt } ] }) }}",
    "options": {"timeout": 600000}},
  "onError": "continueRegularOutput",
  "id": str(uuid.uuid4()), "name": "Local: llama3.2:3b", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [620, 200]}

claude_node = {
  "parameters": {"method": "POST", "url": "https://api.anthropic.com/v1/messages",
    "sendHeaders": True, "headerParameters": {"parameters": [
       {"name": "x-api-key", "value": "={{ $('Config').first().json.ANTHROPIC_API_KEY }}"},
       {"name": "anthropic-version", "value": "2023-06-01"},
       {"name": "content-type", "value": "application/json"}]},
    "sendBody": True, "specifyBody": "json",
    "jsonBody": "={{ JSON.stringify({ model: ($('Config').first().json.CLAUDE_MODEL || 'claude-sonnet-4-6'), max_tokens: 3000, messages: [ { role: 'user', content: $json.prompt } ] }) }}",
    "options": {"timeout": 120000}},
  "onError": "continueRegularOutput",
  "id": str(uuid.uuid4()), "name": "Premium: Claude", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [620, -40]}

if_node = {
  "parameters": {"conditions": {"options": {"caseSensitive": True, "typeValidation": "loose"}, "combinator": "and",
     "conditions": [{"id": str(uuid.uuid4()), "leftValue": "={{ $json.engine }}", "rightValue": "claude",
        "operator": {"type": "string", "operation": "equals"}}]}},
  "id": str(uuid.uuid4()), "name": "Premium?", "type": "n8n-nodes-base.if", "typeVersion": 2, "position": [400, 80]}

nodes = [
  {"parameters": {"httpMethod": "POST", "path": "apply-job", "responseMode": "responseNode", "options": {}},
   "id": str(uuid.uuid4()), "name": "Apply webhook", "type": "n8n-nodes-base.webhook", "typeVersion": 2, "position": [-280, -40], "webhookId": str(uuid.uuid4())},
  {"parameters": {}, "id": str(uuid.uuid4()), "name": "Run manually", "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "position": [-280, 240]},
  {"parameters": {"assignments": {"assignments": [
      {"id": str(uuid.uuid4()), "name": "title", "value": "AI Engineer", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "company", "value": "SBS", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "location", "value": "United Kingdom", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "dedupe_key", "value": "sbs|ai engineer|uk", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "engine", "value": "local", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "description", "value": "Seeking an AI Engineer to build LLM/RAG systems in Python; experience with automation, APIs and NLP preferred.", "type": "string"}]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Sample job (test)", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [-60, 240]},
  {"parameters": {"assignments": {"assignments": [
      {"id": str(uuid.uuid4()), "name": "OLLAMA_URL", "value": "http://localhost:11434", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "MODEL", "value": "llama3.2:3b", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "ANTHROPIC_API_KEY", "value": "", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "CLAUDE_MODEL", "value": "claude-sonnet-4-6", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "JOBS_SHEET_ID", "value": "1ptcU1E8rsAIdhd49DiFcCsHZjNmUcD1B_IgRrL0RFaI", "type": "string"},
      {"id": str(uuid.uuid4()), "name": "DRIVE_FOLDER_ID", "value": "1aFsxmh8es_FuMSLztQCjX-1xuY_sgsXQ", "type": "string"}]}, "includeOtherFields": True, "options": {}},
   "id": str(uuid.uuid4()), "name": "Config", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [-60, -40],
   "notes": "n8n runs NATIVELY -> OLLAMA_URL must be http://localhost:11434 (NOT host.docker.internal). MODEL stays llama3.2:3b on 8GB. ANTHROPIC_API_KEY only needed for Premium/Claude path. JOBS_SHEET_ID = Job HUD sheet. DRIVE_FOLDER_ID = paste a Google Drive folder ID (from the folder URL) to save CVs/cover letters there; leave blank for My Drive."},
  {"parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": BUILD_JS},
   "id": str(uuid.uuid4()), "name": "Build agent prompt", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [180, 80]},
  if_node, claude_node, ollama_node,
  {"parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": ASSEMBLE_JS},
   "id": str(uuid.uuid4()), "name": "Parse & assemble CV", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [860, 80]},
  gdoc_create("Create CV doc", "={{ $('Parse & assemble CV').item.json.cv_title }}", [1080, -60]),
  gdoc_insert("Insert CV text", "={{ $json.id || $json.documentId }}", "={{ $('Parse & assemble CV').item.json.cv_txt }}", [1300, -60]),
  drive_share("Share CV", "={{ $('Create CV doc').item.json.id || $('Create CV doc').item.json.documentId }}", [1520, -60]),
  gdoc_create("Create cover doc", "={{ $('Parse & assemble CV').item.json.cover_title }}", [1080, 220]),
  gdoc_insert("Insert cover text", "={{ $json.id || $json.documentId }}", "={{ $('Parse & assemble CV').item.json.cover_txt }}", [1300, 220]),
  drive_share("Share cover", "={{ $('Create cover doc').item.json.id || $('Create cover doc').item.json.documentId }}", [1520, 220]),
  {"parameters": {"operation": "append",
     "documentId": {"__rl": True, "value": "={{ $('Config').first().json.JOBS_SHEET_ID }}", "mode": "id"},
     "sheetName": {"__rl": True, "value": "Pipeline", "mode": "name"},
     "columns": {"mappingMode": "defineBelow", "value": {
        "dedupe_key": "={{ $('Parse & assemble CV').item.json.dedupe_key }}",
        "title": "={{ $('Parse & assemble CV').item.json.title }}",
        "company": "={{ $('Parse & assemble CV').item.json.company }}",
        "location_bucket": "={{ $('Parse & assemble CV').item.json.location_bucket }}",
        "url": "={{ $('Parse & assemble CV').item.json.url }}",
        "status": "cv_ready",
        "tailored_cv": "={{ ($('Create CV doc').item.json.id || $('Create CV doc').item.json.documentId) ? ('https://docs.google.com/document/d/' + ($('Create CV doc').item.json.id || $('Create CV doc').item.json.documentId) + '/edit') : '' }}",
        "cover_letter": "={{ ($('Create cover doc').item.json.id || $('Create cover doc').item.json.documentId) ? ('https://docs.google.com/document/d/' + ($('Create cover doc').item.json.id || $('Create cover doc').item.json.documentId) + '/edit') : '' }}",
        "applied_date": "={{ $('Parse & assemble CV').item.json.applied_date }}",
        "notes": "={{ ($('Parse & assemble CV').item.json.tailored === 'no' ? '⚠ TAILORING FELL BACK (model returned no/invalid JSON — master CV used as-is) | ' : '') + '[' + $('Parse & assemble CV').item.json.engine + '] Fit ' + $('Parse & assemble CV').item.json.fit_score + ': ' + $('Parse & assemble CV').item.json.fit_reason + ' | Keywords: ' + $('Parse & assemble CV').item.json.matched_keywords + ' | Gaps: ' + $('Parse & assemble CV').item.json.gaps + ' | Tips: ' + $('Parse & assemble CV').item.json.suggestions + ' | Missing: ' + $('Parse & assemble CV').item.json.missing_keywords }}",
        "tailored": "={{ $('Parse & assemble CV').item.json.tailored }}",
        "missing_keywords": "={{ $('Parse & assemble CV').item.json.missing_keywords }}",
        "recruiter_msg": "={{ $('Parse & assemble CV').item.json.recruiter_msg }}",
        "cv_md": "={{ $('Parse & assemble CV').item.json.cv_md }}",
        "cover_md": "={{ $('Parse & assemble CV').item.json.cover_md }}"
     }, "matchingColumns": ["dedupe_key"]}, "options": {}},
   "id": str(uuid.uuid4()), "name": "Save to Pipeline", "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.5, "position": [1740, 80],
   "onError": "continueRegularOutput",
   "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}},
  {"parameters": {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok:true, dedupe_key: $('Parse & assemble CV').item.json.dedupe_key, title: $('Parse & assemble CV').item.json.title, company: $('Parse & assemble CV').item.json.company, location_bucket: $('Parse & assemble CV').item.json.location_bucket, url: $('Parse & assemble CV').item.json.url, engine: $('Parse & assemble CV').item.json.engine, fit_score: $('Parse & assemble CV').item.json.fit_score, fit_reason: $('Parse & assemble CV').item.json.fit_reason, matched_keywords: $('Parse & assemble CV').item.json.matched_keywords, gaps: $('Parse & assemble CV').item.json.gaps, suggestions: $('Parse & assemble CV').item.json.suggestions, missing_keywords: $('Parse & assemble CV').item.json.missing_keywords, recruiter_msg: $('Parse & assemble CV').item.json.recruiter_msg, tailored: $('Parse & assemble CV').item.json.tailored, applied_date: $('Parse & assemble CV').item.json.applied_date, status: 'cv_ready', cv_md: $('Parse & assemble CV').item.json.cv_md, cover_md: $('Parse & assemble CV').item.json.cover_md }) }}", "options": {}},
   "id": str(uuid.uuid4()), "name": "Respond", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1, "position": [1080, -260]},
]

connections = {
  "Apply webhook": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
  "Run manually": {"main": [[{"node": "Sample job (test)", "type": "main", "index": 0}]]},
  "Sample job (test)": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
  "Config": {"main": [[{"node": "Build agent prompt", "type": "main", "index": 0}]]},
  "Build agent prompt": {"main": [[{"node": "Premium?", "type": "main", "index": 0}]]},
  "Premium?": {"main": [[{"node": "Premium: Claude", "type": "main", "index": 0}], [{"node": "Local: llama3.2:3b", "type": "main", "index": 0}]]},
  "Premium: Claude": {"main": [[{"node": "Parse & assemble CV", "type": "main", "index": 0}]]},
  "Local: llama3.2:3b": {"main": [[{"node": "Parse & assemble CV", "type": "main", "index": 0}]]},
  "Parse & assemble CV": {"main": [[{"node": "Respond", "type": "main", "index": 0}, {"node": "Create CV doc", "type": "main", "index": 0}, {"node": "Create cover doc", "type": "main", "index": 0}]]},
  "Create CV doc": {"main": [[{"node": "Insert CV text", "type": "main", "index": 0}]]},
  "Insert CV text": {"main": [[{"node": "Share CV", "type": "main", "index": 0}]]},
  "Create cover doc": {"main": [[{"node": "Insert cover text", "type": "main", "index": 0}]]},
  "Insert cover text": {"main": [[{"node": "Share cover", "type": "main", "index": 0}]]},
  "Share CV": {"main": [[{"node": "Save to Pipeline", "type": "main", "index": 0}]]},
  "Share cover": {"main": [[{"node": "Save to Pipeline", "type": "main", "index": 0}]]},
}

wf = {"name": "Job HUD - Apply (Hybrid: llama3.2:3b + Claude)", "nodes": nodes, "connections": connections,
      "settings": {"executionOrder": "v1"}, "active": False}

out_json = os.path.join(HERE, "n8n_03_apply_hybrid.json")
json.dump(wf, open(out_json, "w"), indent=2)

# paste-ready node code (re-import blanks Config+creds; update logic by pasting these)
open(os.path.join(HERE, "apply_build_node_code.js"), "w").write(BUILD_JS)
open(os.path.join(HERE, "apply_assemble_node_code.js"), "w").write(ASSEMBLE_JS)

print("Wrote", out_json, "| nodes:", len(nodes))
print("Wrote apply_build_node_code.js + apply_assemble_node_code.js")
