# Candidate Profile & Preferences — Abdullah Khan Durrani
# (Paste this block into the workflow as candidate context — see "How to use" at the bottom.)

=== CANDIDATE PROFILE ===
New-graduate AI / Software Engineer. BSc (Hons) Computer Science with Artificial Intelligence,
Buckinghamshire New University (predicted 2:1). Strengths: LLMs, RAG, multi-agent systems,
Python, automation (n8n), full-stack web. Two AI internships (HBL, Avanza) + dissertation
"Jarvis" (multi-agent AI). Eager generalist and fast learner — open to anything technical.

=== WORK AUTHORISATION (for matching/filtering only — NEVER put in the CV or cover letter unless the job explicitly asks) ===
- Pakistani national, currently in the UK, just graduated.
- Eligible for the UK Graduate visa: can work for ANY UK employer, ANY role, for 2 years with
  NO employer sponsorship and NO salary floor. (Must be secured before the Student visa expires.)
- Therefore: treat EVERY UK role as open — do NOT down-rank UK jobs for "no sponsorship".
- Longer term / after 2 years: would need Skilled Worker sponsorship. New-entrant salary floor
  ~£33,400/yr; standard ~£41,700/yr. There is no UK self-sponsorship route.
- Open to relocation to the Middle East or Europe; outside the UK, sponsorship is required and
  varies by country — flag whether the employer sponsors.

=== TARGET ROLES (priority order) ===
1. AI / LLM Engineer — agentic AI, RAG, LLM-powered products (strongest fit).
2. AI Automation Engineer — n8n / RPA / workflow agents, AI for operations.
3. Software Engineer — full-stack / backend (broadens the funnel; very welcome).
Also open to ML / Data Science / MLOps. Genuinely open to anything AI-adjacent and technical.

=== LOCATION & WORK MODEL ===
- UK: remote, hybrid, or on-site — all acceptable.
- Open to relocation: Middle East, Europe.

=== COMPANY & INDUSTRY ===
- Open to all company types: early-stage startup, scale-up, big tech/enterprise, consultancy.
- Especially keen on: AI-native / tech-product companies, and fintech / banking
  (leverages HBL, EasyPaisa, Avanza banking-AI background). Open to any industry doing real AI.

=== LEVEL & CONSTRAINTS ===
- Entry-level / graduate roles. Prioritise these; avoid senior / lead / principal / 5+ years.
- Prefer hands-on, technical, coding roles; avoid pure-sales / support / non-technical.
- Defence / aerospace often require security clearance or UK/EU nationality — flag as likely
  ineligible for a Pakistani national.
- Salary: UK target ~£33k–£41k+ (sponsorship-dependent), flexible — prioritising the right role
  and the Oct–Dec 2026 timeline over pay. Other regions judged case-by-case (e.g. Gulf tax-free).
- Timeline: actively hunting with urgency; aiming to secure a role by Oct–Dec 2026.

=== JOB-FIT SCORING RUBRIC (use when scoring or deciding whether to apply) ===
Give an honest 0–100 fit score for THIS candidate and a one-line reason, weighting:
- Role relevance: AI/LLM (best) > AI automation > software engineering > ML/data > other.
- Level fit: entry/graduate-friendly = high; "senior/lead/5+ yrs required" = low.
- Location: UK (any model) or Middle East/Europe = good; elsewhere = lower unless remote-global.
- Work authorisation: ANY UK role = good (Graduate-visa eligible for 2 yrs); non-UK roles that
  will not sponsor a Pakistani national = low.
- Blockers: flag security clearance / nationality requirements, senior-only, or non-technical.
Output: score + reason + any blocker flags.

## How to use
1. CV/cover tailoring (apply workflow): paste the CANDIDATE PROFILE, WORK AUTHORISATION, and
   TARGET ROLES sections into the "Build agent prompt" node, just above the JOB block, as extra
   context. It helps the model frame applications (eager new grad, deployment-focused, broad
   interest) without ever fabricating or leaking visa details into the documents.
2. Job-fit scoring / re-ranking: use the JOB-FIT SCORING RUBRIC (plus the profile) in a local
   llama3.2:3b "AI re-rank" step in discovery, or in the apply fit_score, so jobs are ranked
   against YOUR real preferences and constraints — not just keywords.
