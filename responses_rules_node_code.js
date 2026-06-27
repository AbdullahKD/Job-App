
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
