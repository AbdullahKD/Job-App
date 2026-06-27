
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

const CV = {"contact": {"name": "Abdullah Khan Durrani", "phone": "(+44) 07385 929077", "email": "Abdullah.Durrani2010@gmail.com", "linkedin": "linkedin.com/in/abdullah-khan-durrani-4381162a9", "github": "github.com/abdullah-durrani", "location": "United Kingdom", "right_to_work": "Eligible to work in the UK via the Graduate Route (2-year post-study work visa); open to roles with or without visa sponsorship \u2014 not limited to sponsoring employers."}, "headline": "AI & Full-Stack Developer", "summary_master": "AI and Full-Stack Developer with hands-on experience building production-grade, locally hosted AI systems for one of Pakistan's largest banks. Skilled in Python, LLMs, RAG pipelines, and end-to-end web development \u2014 with a track record of turning complex requirements into working AI tools from the ground up. Currently pursuing a BSc in Computer Science with Artificial Intelligence at Buckinghamshire New University, complemented by two AI internships and a growing portfolio of deployed projects. Driven by a genuine passion for building intelligent systems that solve real problems.", "skills": {"Languages": ["Python", "C++", "JavaScript", "TypeScript", "SQL", "HTML5", "CSS3", "Bash"], "AI & LLMs": ["Large Language Models (LLMs)", "RAG pipelines", "Multi-agent architectures", "Prompt engineering", "Ollama", "llama3.2", "whisper.cpp", "ChromaDB", "sentence-transformers", "Anthropic API", "OpenAI API", "ElevenLabs TTS", "Supervised & unsupervised ML"], "Backend & Data": ["FastAPI", "REST API design & integration", "Streamlit", "PostgreSQL", "SQLite", "ffmpeg", "yt-dlp", "pdfplumber", "OAuth2 (Gmail / Spotify / Google APIs)", "Web scraping (BeautifulSoup4 / lxml)"], "Frontend": ["React", "Vite", "Tailwind CSS", "UI/UX development", "Dashboard / HUD design", "Website design", "Data manipulation and presentation"], "Automation & Tooling": ["n8n workflow automation", "AI automation", "Git/GitHub", "Homebrew", "Ruff", "launchd / cron scheduling", "Claude in Chrome", "Local LLM inference on Apple Silicon (MPS)"]}, "skills_flat": ["Python", "C++", "JavaScript", "TypeScript", "SQL", "HTML5", "CSS3", "Bash", "Large Language Models (LLMs)", "RAG pipelines", "Multi-agent architectures", "Prompt engineering", "Ollama", "llama3.2", "whisper.cpp", "ChromaDB", "sentence-transformers", "Anthropic API", "OpenAI API", "ElevenLabs TTS", "Supervised & unsupervised ML", "FastAPI", "REST API design & integration", "Streamlit", "PostgreSQL", "SQLite", "ffmpeg", "yt-dlp", "pdfplumber", "OAuth2 (Gmail / Spotify / Google APIs)", "Web scraping (BeautifulSoup4 / lxml)", "React", "Vite", "Tailwind CSS", "UI/UX development", "Dashboard / HUD design", "Website design", "Data manipulation and presentation", "n8n workflow automation", "AI automation", "Git/GitHub", "Homebrew", "Ruff", "launchd / cron scheduling", "Claude in Chrome", "Local LLM inference on Apple Silicon (MPS)"], "education": [{"id": "bnu", "institution": "Buckinghamshire New University", "location": "UK", "qualification": "BSc (Hons) Computer Science with Artificial Intelligence", "dates": "2023 - Present", "grade": "Predicted Grade: 2:1", "dissertation": {"name": "JARVIS \u2014 Conversational AI Multi-Agent System", "meta": "Dissertation, 2026", "description": "A locally-run AI executive assistant using nine specialised agents to understand and execute natural language tasks, with a benchmark comparing open-source and commercial LLMs across planning, execution, and latency. Features query-tiering latency optimisation, a DAG planner, ChromaDB/HNSW memory, an Evaluator scoring system, a financial expert sub-agent (FinEx), file-manager tooling, and Gmail/Spotify OAuth2 integration.", "stack": "Python, FastAPI, ChromaDB (HNSW), Ollama / llama3.2, multi-agent architecture, REST APIs, OAuth2 (Gmail / Spotify), SQLite, ElevenLabs TTS, benchmarking & data analysis."}, "activities": ["Treasurer of the BNU Basketball Society. (2023-2026)", "Cricketer of the Year 25/26 for the BNU Cricket Team."]}, {"id": "cedar", "institution": "Cedar College", "location": "Karachi, Pakistan", "qualification": "A Levels", "dates": "2020 - 2022", "subjects": "Mathematics, Accounting, Business, Physics", "activities": ["House Captain for Lancelot (2022)."]}], "experience": [{"id": "hbl", "company": "Habib Bank Limited (HBL)", "location": "Karachi, Pakistan", "title": "Artificial Intelligence Developer Intern", "dates": "March 2026 - April 2026", "tags": ["ai", "llm", "rag", "python", "nlp", "data", "fintech", "ui", "automation"], "context": "HBL (Habib Bank Limited) is Pakistan's largest bank, with presence spanning over 25 countries. Member of the A.I & R.P.A department. Worked on AI development, automation, and data workflows to deliver practical business solutions. Collaborated with stakeholders to turn requirements into scalable AI prototypes.", "projects": [{"name": "Financial Statements Analysis Chatbot", "meta": "HBL, 2026", "description": "A fully local chatbot for secure internal use that processes financial PDFs (text, tables, mixed-format) and enables ratio analysis, trend analysis, analytical reasoning, investor insights, and strategic reasoning, with a custom HTML/CSS UI.", "stack": "Python, LLM integration, PDF parsing (text / tables), HTML/CSS UI."}, {"name": "RAG PDF Chatbot", "meta": "HBL, 2026", "description": "A RAG-based chatbot allowing users to upload documents and ask natural language questions, delivering intelligent search, summarisation, and context-aware responses across internal documents.", "stack": "Python, RAG pipeline, vector embeddings / retrieval, LLM integration."}, {"name": "Excel Product Knowledge Chatbot", "meta": "HBL, 2026", "description": "A chatbot built on spreadsheet data covering HBL products, features, and services, enabling natural language queries for efficient internal product knowledge retrieval.", "stack": "Python, Streamlit, spreadsheet data processing, LLM integration."}]}, {"id": "avanza", "company": "Avanza Solutions (Pvt) Ltd", "location": "Karachi, Pakistan", "title": "Artificial Intelligence Developer Intern", "dates": "June 2025 - July 2025", "tags": ["ai", "automation", "n8n", "python", "agents", "voice", "api"], "context": "Avanza Solutions \u2014 a global provider of digital banking and enterprise technology solutions serving 350+ clients across 45 countries. Member of the Pre-Sales team. Designed and built AI agents from scratch for both client projects and internal company operations.", "lead_bullets": ["Developed a social media AI chatbot tailored to a client's requirements, leveraging coding and automation to improve customer engagement."], "projects_intro": "Created and deployed multiple automated AI bots using n8n, including:", "projects": [{"name": "Calendar AI Bot", "meta": "Avanza, 2025", "description": "An automated calendar bot integrated with ElevenLabs for natural voice capabilities.", "stack": "n8n, ElevenLabs (TTS / voice), API integration, AI automation."}, {"name": "HR Agent", "meta": "Avanza, 2025", "description": "An internal AI agent deployed to streamline HR operations and employee support.", "stack": "n8n, LLM integration, AI automation."}, {"name": "Social Media AI Chatbot", "meta": "Avanza, 2025", "description": "A client-tailored chatbot leveraging coding and automation to improve customer engagement.", "stack": "LLM integration, automation, API integration."}], "trail_bullets": ["Contributed to both coding and automation workflows, ensuring solutions were production-ready and aligned with client business goals.", "Collaborated with cross-functional teams (pre-sales, technical, and client-facing) to translate client requirements into AI-driven solutions."]}, {"id": "easypaisa", "company": "EasyPaisa Digital Bank (formerly Telenor MicroFinance Bank)", "location": "Karachi, Pakistan", "title": "Intern", "dates": "July 2022 - August 2022", "tags": ["fintech", "finance", "operations"], "context": "Specific focus on developing an understanding of the microfinance industry. Placements in two departments: Treasury and Operations.", "groups": [{"name": "Treasury", "bullets": ["Developed an understanding towards treasury operations, money market placements.", "Developed an understanding towards financial forecasting & reporting covering cash management operations, including transactions, funding, and investment management.", "Provided support to the manager on daily interbank surveys on overnight money market placements."]}, {"name": "Operations", "bullets": ["Developed an understanding of Banking Operations \u2014 end to end solution & processes through review of SOPs & other documents.", "Developed an understanding towards KPIs defining and monitoring performance measures for success.", "Developed an understanding towards BRDs \u2014 business required documents & CRs \u2014 Change requests and associated impact of change & implementation on process improvements / user customer journey.", "Developed an understanding towards ORM \u2014 Operational Risk Management frameworks & associated tools \u2014 ARCS & IRCR and related compliance.", "Developed an understanding towards data management strategy for internal / external reporting."]}]}], "other_projects": {"github": "github.com/abdullah-durrani", "projects": [{"name": "ClipForge \u2014 AI Video Clipping Pipeline", "meta": "2026", "description": "A local, zero subscription pipeline that turns long form video into short form clips for social content programs, with transcription, LLM-based virality scoring, and automated cutting under memory safety constraints tuned for 8GB Apple Silicon.", "stack": "Python, ffmpeg, whisper.cpp, yt-dlp, Ollama (local LLM virality scoring), YouTube Data API."}, {"name": "Job Application Management System", "meta": "2026", "description": "An automated job-application pipeline that ingests job-alert emails, parses and de-duplicates listings, scores each role against a candidate profile, and auto-tailors CVs and cover letters. n8n orchestrates Gmail ingestion, scheduling, and LLM scoring into PostgreSQL; a cockpit-style HUD tracks the pipeline; Claude in Chrome handles submission.", "stack": "n8n, FastAPI, PostgreSQL, React + Vite + TypeScript + Tailwind, Anthropic API, python-docx, LibreOffice headless, Gmail OAuth2, Claude in Chrome."}], "items": ["Tic-Tac-Toe game with a real-time automated A.I opponent. (Python, game logic / minimax)", "Training of supervised and unsupervised machine learning algorithms. (Python, scikit-learn, data analysis)", "Multi-level 2D game built with Object-Oriented Programming. (C++/Python, OOP, game frameworks)", "Front-end and back-end development of a multi-page website. (HTML5, CSS3, JavaScript)"]}};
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
