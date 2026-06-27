import json, uuid

# ---- The Code node JS: fetch every API source, normalise, score, dedupe ----
JS = r"""
// ============================================================
// Job Discovery Engine - fetch, normalise, score, dedupe
// Runs once for all items. Input = existing rows from Google Sheets (for dedupe).
// API keys read from the "Config" node in this workflow (edit it in the n8n UI).
// One try/catch per source: a single source failing never kills the run.
// ============================================================

// Keys + sheet ID come from the "Config" node (edit it in the n8n UI - no env file needed).
const $cfg = $('Config').first().json;

const http = async (opts) => {
  try { return await this.helpers.httpRequest(opts); }
  catch (e) { console.log('Fetch failed: ' + (opts.url||opts.method) + ' -> ' + e.message); return null; }
};

// ---------- profile / scoring config ----------
const STRONG = ['ai','artificial intelligence','machine learning',' ml ','llm','rag','python','nlp','generative','automation','deep learning','data scientist','agent'];
const GOOD   = ['software engineer','developer','full-stack','fullstack','backend','back-end','api','streamlit'];
const GRAD   = ['graduate','junior','entry','intern','trainee','early career','placement'];
const NEG    = ['retail','sales assistant','cashier','warehouse','driver','cleaner','supermarket','seasonal','colleague','waiter','barista','care assistant','security guard','senior','sr ','sr.','staff ','staff engineer','staff software','principal','lead ',' lead','manager','head of','director','vp ','vice president','architect','5+ years','6+ years','7+ years','8+ years','10+ years','expert','specialist iii','iii)','iv)'];
// Entry-level signals - we boost these and require at least a soft entry signal where possible
const ENTRY  = ['graduate','grad ','junior','jr ','entry','entry-level','entry level','intern','internship','trainee','placement','early career','no experience','associate','new grad','0-2 years','1-2 years'];

const QUERIES = ['AI engineer','machine learning engineer','software engineer','AI automation engineer','graduate software engineer','data scientist','LLM engineer','generative AI engineer','Python developer','backend developer','data analyst','AI solutions engineer'];

// ---- upgraded rating inputs ----
// Candidate's REAL skills (lowercase concept terms) for overlap scoring
const SKILLS = ['python','java','c++','sql','javascript','typescript','llm','large language model','rag','multi-agent','multi agent','langchain','pytorch','tensorflow','machine learning','deep learning','generative ai','nlp','natural language','n8n','fastapi','flask','docker','git','rest api','vector database','vector db','pinecone','chroma','faiss','embeddings','postgres','mysql','sqlite','pandas','numpy','streamlit','webhook','automation','full-stack','full stack','front-end','back-end','oop','object-oriented','html','css','prompt engineering','agent'];
// Training programmes / bootcamps / cert schemes / "no experience" recruiter ads -> DROP (title match; not real jobs)
const TRAIN_DROP = ['no experience needed','no experience required','no experience necessary','career switch','career change','career changer','kickstart','bootcamp','boot camp','skills bootcamp','retrain','reskill','trainee','traineeship','apprentice','apprenticeship','academy','guaranteed interview','guaranteed job','course','certification','certificate','diploma','learn to code','earn while you learn','work-based learning','study programme','study program'];
// strong seniority markers (zero-out level score)
const SENIOR = ['senior','lead','principal','staff ','head of','manager','director','architect','expert','5+ years','6+ years','7+ years','8+ years','10+ years','sr.','sr '];
function daysOld(d){const t=Date.parse(d);return isNaN(t)?999:Math.floor((Date.now()-t)/86400000);}
function isTrainingScheme(job){const t=(job.title||'').toLowerCase();return TRAIN_DROP.some(k=>t.includes(k));}

// ---- entry-level enforcement (candidate has internships only, ~<1yr) ----
// Largest "N years (of experience)" figure mentioned in the text. 0 = none stated.
function yearsRequired(text){
  let max = 0; let m;
  const re = /(\d{1,2})\s*(?:\+|-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b/g;
  while ((m = re.exec(text))) {
    const a = parseInt(m[1], 10), b = m[2] ? parseInt(m[2], 10) : a, v = Math.max(a, b);
    if (v > max && v <= 20) max = v;
  }
  return max;
}
// Seniority / "must already be experienced" language that screens out a fresh grad.
const EXP_DROP = ['extensive experience','proven experience','proven track record','demonstrable experience','significant experience','solid experience','years of professional','years of commercial','years of industry','years of relevant','seasoned','highly experienced','deep expertise','expert-level','minimum of 3 year','minimum of 4 year','minimum of 5 year','at least 3 year','at least 4 year','at least 5 year','3-5 years','3+ years','4+ years','5+ years','6+ years','7+ years','8+ years','10+ years'];
function needsRealExperience(job){
  const text = ((job.title||'') + ' ' + (job.description||'')).toLowerCase();
  if (yearsRequired(text) >= 3) return true;            // 3+ years stated anywhere
  if (EXP_DROP.some(k => text.includes(k))) return true; // experienced-hire language
  return false;
}

const BUCKETS = [
  ['UK', 15, ['united kingdom','uk','england','scotland','wales','london','manchester','birmingham','bristol','reading','cambridge','oxford','leeds','glasgow','edinburgh','high wycombe']],
  ['Remote', 8, ['remote','anywhere','work from home','wfh','worldwide','world wide','global','fully remote','anywhere in the world','distributed']],
  ['Europe', 5, ['ireland','dublin','germany','berlin','munich','netherlands','amsterdam','france','paris','spain','madrid','portugal','lisbon','switzerland','zurich','sweden','poland','warsaw','europe','eu']],
  ['Middle East', 3, ['uae','dubai','abu dhabi','qatar','doha','saudi','riyadh','bahrain','kuwait','oman','muscat','middle east']],
];

function bucketOf(loc) {
  const l = (loc||'').toLowerCase();
  for (const [name, , kws] of BUCKETS) if (kws.some(k => l.includes(k))) return name;
  return 'Other';
}
function locBonus(bucket) {
  const b = BUCKETS.find(x => x[0] === bucket); return b ? b[1] : 0;
}
// Scope = UK + Europe + Remote. A 'Remote' role explicitly locked to a region Abdullah can't work is dropped.
const KEEP_BUCKETS = ['UK', 'Remote', 'Europe'];
function remoteEligible(j){
  if (j.location_bucket !== 'Remote') return true;
  const l = (j.location || '').toLowerCase();
  const OK   = ['worldwide','anywhere','global','europe','emea','uk','united kingdom','ireland','eu ','any location'];
  if (OK.some(k => l.includes(k))) return true;
  const LOCK = ['usa','u.s.','united states','us only','us-based','us based','americas','latam','latin america','mexico','brazil','argentina','colombia','canada','india','pakistan','philippines','indonesia','vietnam','australia','new zealand','apac','africa','nigeria','singapore','japan','korea'];
  if (LOCK.some(k => l.includes(k))) return false;
  return true;   // generic "Remote" with no stated region -> keep
}
// ---- upgraded weighted rating (0-100), tuned to Abdullah's profile ----
function roleScore(t){            // 0-34: target-role priority (AI > automation > SWE > data)
  if (/\b(ai|ml)\b/.test(t) || t.includes('artificial intelligence') || t.includes('machine learning') || t.includes('llm') || t.includes('genai') || t.includes('generative') || t.includes('deep learning') || t.includes('nlp')) return 34;
  if (t.includes('automation') || t.includes('rpa')) return 31;
  if (/\b(software|developer|swe|sde|backend|back-end|full-?stack|frontend|front-end|programmer)\b/.test(t) || t.includes('web develop') || t.includes('platform engineer') || t.includes('cloud engineer')) return 27;
  if (t.includes('data scien') || t.includes('data engineer') || t.includes('data analyst') || t.includes('analytics') || t.includes('research engineer')) return 22;
  return 14;
}
function skillsScore(text){       // 0-26: overlap with candidate's REAL skills
  const seen = new Set();
  for (const k of SKILLS) if (!seen.has(k) && text.includes(k)) seen.add(k);
  return Math.min(26, seen.size * 3);
}
function levelScore(title, text){ // 0-20: entry-level fit (senior is filtered, but double-guard)
  if (SENIOR.some(k => title.includes(k))) return 0;
  if (ENTRY.some(k => title.includes(k)))  return 20;
  if (SENIOR.some(k => text.includes(k)))  return 5;
  if (ENTRY.some(k => text.includes(k)))   return 13;
  return 8;
}
function locScore(b){ return ({UK:12, Remote:10, Europe:8, 'Middle East':7})[b] || 3; }   // 0-12
function recencyScore(d){ const n=daysOld(d); if(n<=2)return 8; if(n<=7)return 6; if(n<=14)return 4; if(n<=30)return 2; return 0; }  // 0-8
function score(job) {
  const title = (job.title||'').toLowerCase();
  const text  = (title + ' ' + (job.description||'')).toLowerCase();
  let s = roleScore(title) + skillsScore(text) + levelScore(title, text) + locScore(job.location_bucket) + recencyScore(job.date_posted);
  // entry-level bias: reward grad/junior/intern, gently penalise any stated years of experience (1-2yrs survive but rank lower)
  if (isEntryFriendly(job)) s += 8;
  const yrs = yearsRequired(text); if (yrs >= 1) s -= yrs * 4;
  // sponsorship realism: needing sponsorship ABROAD is a real blocker (UK/Remote are fine via the Graduate route)
  if (job.sponsorship_signal === 'no_sponsorship' && job.location_bucket !== 'UK' && job.location_bucket !== 'Remote') s -= 10;
  if (job.sponsorship_signal === 'sponsorship_available') s += 4;
  return Math.max(0, Math.min(100, Math.round(s)));
}
function isEntryFriendly(job){
  const t = ((job.title||'')+' '+(job.description||'')).toLowerCase();
  return ENTRY.some(k=>t.includes(k));
}
// ---- salary + seniority level ----
function salaryStr(min,max,sym){min=Number(min)||0;max=Number(max)||0;sym=sym||'';const f=n=>sym+Math.round(n).toLocaleString('en-GB');if(min&&max&&Math.round(min)!==Math.round(max))return f(min)+'–'+f(max);if(max)return f(max);if(min)return f(min);return '';}
function yearsReq(text){let mx=0,m;const re=/(\d{1,2})\s*\+?\s*(?:-|to|–)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)/g;while((m=re.exec(text))){const a=+m[1],b=m[2]?+m[2]:a,v=Math.max(a,b);if(v<=25&&v>mx)mx=v;}return mx;}
function levelize(job){            // Entry / Mid / Senior from title + full JD + years + (UK) salary
  const title=(job.title||'').toLowerCase();
  const text=(title+' '+(job.description||'')).toLowerCase();
  const yrs=yearsReq(text);
  const top=Math.max(Number(job.salary_max)||0, Number(job.salary_min)||0);
  const gbp=(job.location_bucket==='UK');                       // only trust salary as GBP for UK
  if (SENIOR.some(k=>title.includes(k)) || yrs>=5 || (gbp && top>=70000)) return 'Senior';
  if (ENTRY.some(k=>title.includes(k)) || (gbp && top>0 && top<38000 && yrs<=1)) return 'Entry';
  if (yrs>=3 || (gbp && top>=48000)) return 'Mid';
  if (yrs>=1) return 'Mid';
  if (ENTRY.some(k=>text.includes(k))) return 'Entry';
  if (gbp && top>=42000) return 'Mid';
  return 'Entry';
}
// English-only: drop postings whose title is clearly German/French/Dutch
function isEnglish(job){
  const t = (job.title||'').toLowerCase();
  if (/[äöüßàâçéèêëîïôûùœñ]/.test(t)) return false;            // accented chars
  const NON = ['(m/w/d)','(w/m/d)','(m/w/x)','(m/f/d)','quereinstieg','mitarbeiter','ingenieur','vertrieb','werkstudent','praktikum',' und ',' für ',' mit ',' der ',' die ',' das ',' bei ',' im ',' zur ',' alternance',' stage',' f/h',' pour ',' dans ',' avec ',' des ',' aux ',' afstudeer','medewerker','stagiair'];
  return !NON.some(k => t.includes(k));
}
// Relevance gate: the TITLE must contain a real tech / target-role keyword
function isRelevant(job){
  const t = (job.title||'').toLowerCase();
  const wordy = /\b(ai|ml|swe|sde|nlp|qa)\b/;
  const subs = ['artificial intelligence','machine learning','data scien','data analyst','data engineer','analytics','software','developer','full stack','full-stack','backend','back-end','frontend','front-end','python','java ','automation','llm','computer vision','devops','programmer','web develop','platform engineer','cloud engineer','ml engineer','ai engineer','research engineer','software engineer','data analytics','data science'];
  return wordy.test(t) || subs.some(k => t.includes(k));
}
function isNegative(job) {
  const t = ((job.title||'')).toLowerCase();
  return NEG.some(k => t.includes(k));
}
// Detect visa-sponsorship signal in the posting. Never used to filter - just flags.
function sponsorshipSignal(job) {
  const t = ((job.title||'') + ' ' + (job.description||'')).toLowerCase();
  const NO = ['no sponsorship','cannot sponsor','can not sponsor','unable to sponsor','not able to sponsor',
    'no visa sponsorship','without sponsorship','must already have the right to work','must have the right to work',
    'right to work in the uk without','no relocation','sponsorship is not available','not provide sponsorship'];
  const YES = ['sponsorship available','will sponsor','visa sponsorship','can sponsor','sponsorship provided',
    'skilled worker visa','tier 2','offer sponsorship','relocation support','visa support'];
  if (NO.some(k => t.includes(k)))  return 'no_sponsorship';
  if (YES.some(k => t.includes(k))) return 'sponsorship_available';
  return 'unknown';
}
const norm = s => (s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const keyOf = j => norm(j.company) + '|' + norm(j.title) + '|' + norm(j.location_bucket);

// ---------- collect raw normalised jobs ----------
let jobs = [];
const add = (j) => { if (j && j.title) { j.location_bucket = bucketOf(j.location); j.description = String(j.description||'').slice(0,4000); if (j.salary_display === undefined) j.salary_display = ''; jobs.push(j); } };

// ===== Adzuna (UK + EU) =====
const AD_ID = $cfg.ADZUNA_APP_ID, AD_KEY = $cfg.ADZUNA_APP_KEY;
if (AD_ID && AD_KEY) {
  const countries = ['gb','ie','de','nl','fr','es','it','se','ch','pl'];   // UK first, then Europe
  const adQ = ['AI engineer','machine learning','software engineer graduate','python developer','data analyst','automation engineer'];
  for (const c of countries) {
    // UK gets more queries + pages; other countries get a lighter sweep to control API volume
    const qs = (c === 'gb') ? adQ : adQ.slice(0, 3);
    const pages = (c === 'gb') ? [1, 2] : [1];
    for (const q of qs) {
      for (const page of pages) {
        const r = await http({ method:'GET', url:`https://api.adzuna.com/v1/api/jobs/${c}/search/${page}`,
          qs:{ app_id:AD_ID, app_key:AD_KEY, what:q, results_per_page:50, max_days_old:14, sort_by:'date', 'content-type':'application/json' }, json:true });
        (r && r.results || []).forEach(x => add({ title:x.title, company:(x.company||{}).display_name||'', location:(x.location||{}).display_name||'',
          url:x.redirect_url, date_posted:(x.created||'').slice(0,10), description:x.description||'', source:'Adzuna',
          salary_min:x.salary_min||'', salary_max:x.salary_max||'', salary_display:salaryStr(x.salary_min, x.salary_max, c==='gb'?'£':'€') }));
      }
    }
  }
}

// ===== Reed (UK) =====
const REED = $cfg.REED_API_KEY;
if (REED) {
  const auth = 'Basic ' + Buffer.from(REED + ':').toString('base64');
  for (const q of QUERIES) {
    const r = await http({ method:'GET', url:'https://www.reed.co.uk/api/1.0/search',
      qs:{ keywords:q, resultsToTake:100 }, headers:{ Authorization:auth }, json:true });
    (r && r.results || []).forEach(x => add({ title:x.jobTitle, company:x.employerName||'', location:x.locationName||'',
      url:x.jobUrl, date_posted:x.date||'', description:x.jobDescription||'', source:'Reed',
      salary_min:x.minimumSalary||'', salary_max:x.maximumSalary||'', salary_display:salaryStr(x.minimumSalary, x.maximumSalary, '£') }));
  }
}

// ===== Arbeitnow (Europe + Remote, no key) =====
{
  const r = await http({ method:'GET', url:'https://www.arbeitnow.com/api/job-board-api', json:true });
  (r && r.data || []).forEach(x => {
    const t = ((x.title||'')+' '+(x.description||'')).toLowerCase();
    if (STRONG.concat(GOOD).some(k => t.includes(k))) add({ title:x.title, company:x.company_name||'', location:x.location||(x.remote?'Remote':''),
      url:x.url, date_posted:x.created_at ? new Date(x.created_at*1000).toISOString().slice(0,10):'', description:x.description||'', source:'Arbeitnow' });
  });
}

// ===== Jobicy (Remote, no key) =====
{
  for (const tag of ['ai','python','software','data','machine-learning']) {
    const r = await http({ method:'GET', url:'https://jobicy.com/api/v2/remote-jobs', qs:{ count:50, tag }, json:true });
    (r && r.jobs || []).forEach(x => add({ title:x.jobTitle, company:x.companyName||'', location:x.jobGeo||'Remote',
      url:x.url, date_posted:(x.pubDate||'').slice(0,10), description:x.jobExcerpt||'', source:'Jobicy' }));
  }
}

// ===== Remotive (Remote, no key) =====
{
  for (const s of ['AI','machine learning','python','software engineer','data']) {
    const r = await http({ method:'GET', url:'https://remotive.com/api/remote-jobs', qs:{ search:s, limit:50 }, json:true });
    (r && r.jobs || []).forEach(x => add({ title:x.title, company:x.company_name||'', location:x.candidate_required_location||'Remote',
      url:x.url, date_posted:(x.publication_date||'').slice(0,10), description:x.description||'', source:'Remotive' }));
  }
}

// ===== The Muse (no key) - entry-level, targeted at UK + key Euro/ME cities =====
{
  const cats = ['Software Engineering','Data Science','Computer and IT'];
  const locs = ['London, United Kingdom','Manchester, United Kingdom','Cambridge, United Kingdom','Edinburgh, United Kingdom','Dublin, Ireland','Berlin, Germany','Amsterdam, Netherlands','Paris, France','Remote'];
  for (const page of [1,2,3]) {
    const r = await http({ method:'GET', url:'https://www.themuse.com/api/public/jobs',
      qs:{ category: cats, level: ['Entry Level','Internship'], location: locs, page }, json:true });
    (r && r.results || []).forEach(x => add({ title:x.name, company:(x.company||{}).name||'',
      location:((x.locations||[])[0]||{}).name||'', url:((x.refs||{}).landing_page)||'',
      date_posted:(x.publication_date||'').slice(0,10), description:(x.contents||'').replace(/<[^>]+>/g,' '), source:'The Muse' }));
  }
}

// ===== Jooble (Global incl. Middle East) =====
const JOOBLE = $cfg.JOOBLE_API_KEY;
if (JOOBLE) {
  for (const loc of ['London','Manchester','United Kingdom','Remote','Dublin','Berlin','Amsterdam']) {
    const r = await http({ method:'POST', url:`https://jooble.org/api/${JOOBLE}`,
      body:{ keywords:'AI engineer OR machine learning OR software engineer OR python developer OR data analyst', location:loc }, json:true });
    (r && r.jobs || []).forEach(x => add({ title:x.title, company:x.company||'', location:x.location||loc,
      url:x.link, date_posted:(x.updated||'').slice(0,10), description:(x.snippet||'').replace(/<[^>]+>/g,' '), source:'Jooble',
      salary_display:(x.salary||'') }));
  }
}

// ---------- filter, score, dedupe ----------
const existing = new Set();
for (const it of $input.all()) {
  const j = it.json || {};
  if (j.dedupe_key) existing.add(j.dedupe_key);
  else if (j.company && j.title) existing.add(keyOf(j));
}

const seen = new Set();
const cand = [];
for (const j of jobs) {
  if (isNegative(j)) continue;                 // drop senior roles
  if (isTrainingScheme(j)) continue;           // drop bootcamps / courses / "no experience" recruiter ads
  if (!isEnglish(j)) continue;                 // English postings only
  if (!isRelevant(j)) continue;                // title must be a real tech/target role
  if (!KEEP_BUCKETS.includes(j.location_bucket)) continue;   // scope: UK + Europe + Remote only (drop Middle East / Other / LATAM)
  if (!remoteEligible(j)) continue;            // drop region-locked remote (US/LATAM/APAC-only)
  if (needsRealExperience(j)) continue;        // drop roles needing 3+ yrs / experienced-hire language
  const k = keyOf(j);
  if (seen.has(k) || existing.has(k)) continue; // dedupe vs each other + sheet
  seen.add(k);
  j.dedupe_key = k;
  j.sponsorship_signal = sponsorshipSignal(j); // before score (it factors in)
  j.entry_level = isEntryFriendly(j) ? 'yes' : 'maybe';
  j.match_score = score(j);
  j.level = levelize(j);                       // Entry / Mid / Senior
  j.status = 'new';
  j.first_seen = new Date().toISOString().slice(0,10);
  cand.push(j);
}

// rank by the upgraded score (it already weights level/role/skills), then recency
cand.sort((a,b) =>
  (b.match_score - a.match_score) ||
  ((b.date_posted||'').localeCompare(a.date_posted||'')));

// variety: cap each company to 6 roles so one employer can't flood the board
const perCompany = {};
const out = [];
for (const j of cand) {
  const c = norm(j.company) || '?';
  perCompany[c] = (perCompany[c] || 0) + 1;
  if (perCompany[c] > 6) continue;
  out.push({ json: j });
}
return out;
"""

def cfg_field(name, val=""):
    return {"id": str(uuid.uuid4()), "name": name, "value": val, "type": "string"}

config_node = {
  "parameters": {
    "assignments": {"assignments": [
      cfg_field("JOBS_SHEET_ID", "1ptcU1E8rsAIdhd49DiFcCsHZjNmUcD1B_IgRrL0RFaI"),
      cfg_field("ADZUNA_APP_ID", "5a9346fc"),
      cfg_field("ADZUNA_APP_KEY", "3e00bfd19472cf9626c8bbb75d4b0187"),
      cfg_field("REED_API_KEY", "f781e1ab-d5dd-4904-91b8-a1c5148deec4"),
      cfg_field("JOOBLE_API_KEY", "9bd410c5-59a0-42f8-a2e3-b1b317f673b2"),
    ]},
    "options": {}
  },
  "id": str(uuid.uuid4()), "name": "Config", "type": "n8n-nodes-base.set",
  "typeVersion": 3.4, "position": [40, 100],
  "notes": "Paste your keys + Google Sheet ID here. Arbeitnow/Jobicy/Remotive/The Muse need no key."
}

SHEET_ID_EXPR = "={{ $('Config').first().json.JOBS_SHEET_ID }}"

wf = {
  "name": "Job HUD — Multi-Source Discovery",
  "nodes": [
    {
      "parameters": {"rule": {"interval": [{"field": "days", "triggerAtHour": 7}]}},
      "id": str(uuid.uuid4()), "name": "Daily 7am", "type": "n8n-nodes-base.scheduleTrigger",
      "typeVersion": 1.2, "position": [-240, 0]
    },
    {
      "parameters": {}, "id": str(uuid.uuid4()), "name": "Run manually",
      "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "position": [-240, 200]
    },
    config_node,
    {
      "parameters": {
        "operation": "clear",
        "documentId": {"__rl": True, "value": SHEET_ID_EXPR, "mode": "id"},
        "sheetName": {"__rl": True, "value": "Jobs", "mode": "name"},
        "clear": "specificRange", "keysRow": 1, "rowsToDelete": 10000,
        "startIndex": 2, "range": "A2:N10000", "keepFirstRow": True,
        "options": {}
      },
      "id": str(uuid.uuid4()), "name": "Clear old jobs", "type": "n8n-nodes-base.googleSheets",
      "typeVersion": 4.5, "position": [180, 100], "alwaysOutputData": True,
      "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}
    },
    {
      "parameters": {
        "documentId": {"__rl": True, "value": SHEET_ID_EXPR, "mode": "id"},
        "sheetName": {"__rl": True, "value": "Jobs", "mode": "name"},
        "options": {}
      },
      "id": str(uuid.uuid4()), "name": "Get existing jobs", "type": "n8n-nodes-base.googleSheets",
      "typeVersion": 4.5, "position": [380, 100], "alwaysOutputData": True,
      "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}
    },
    {
      "parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": JS},
      "id": str(uuid.uuid4()), "name": "Fetch • Normalise • Score • Dedupe",
      "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [480, 100]
    },
    {
      "parameters": {
        "operation": "append",
        "documentId": {"__rl": True, "value": SHEET_ID_EXPR, "mode": "id"},
        "sheetName": {"__rl": True, "value": "Jobs", "mode": "name"},
        "columns": {
          "mappingMode": "autoMapInputData",
          "value": {}, "matchingColumns": ["dedupe_key"]
        },
        "options": {}
      },
      "id": str(uuid.uuid4()), "name": "Append new jobs", "type": "n8n-nodes-base.googleSheets",
      "typeVersion": 4.5, "position": [700, 100],
      "credentials": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS_CRED", "name": "Google Sheets account"}}
    }
  ],
  "connections": {
    "Daily 7am": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
    "Run manually": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
    "Config": {"main": [[{"node": "Clear old jobs", "type": "main", "index": 0}]]},
    "Clear old jobs": {"main": [[{"node": "Get existing jobs", "type": "main", "index": 0}]]},
    "Get existing jobs": {"main": [[{"node": "Fetch • Normalise • Score • Dedupe", "type": "main", "index": 0}]]},
    "Fetch • Normalise • Score • Dedupe": {"main": [[{"node": "Append new jobs", "type": "main", "index": 0}]]}
  },
  "settings": {"executionOrder": "v1"},
  "active": False
}

import os
HERE = os.path.dirname(os.path.abspath(__file__))
out_path = os.path.join(HERE, "n8n_01_discovery.json")
with open(out_path, "w") as f:
    json.dump(wf, f, indent=2)
# paste-ready node code (paste into the "Fetch • Normalise • Score • Dedupe" node)
with open(os.path.join(HERE, "discovery_fetch_node_code.js"), "w") as f:
    f.write(JS)
print("Wrote", out_path, "+ discovery_fetch_node_code.js")
print("Valid JSON, nodes:", len(wf["nodes"]))
