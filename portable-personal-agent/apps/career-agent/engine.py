"""Offline career workflows. Scores are explainable heuristics, not hiring predictions."""
import re
from datetime import date

SKILLS = {
    'Python': ['python'], 'JavaScript': ['javascript', 'js'], 'TypeScript': ['typescript'],
    'SQL': ['sql', 'postgresql', 'mysql', 'sqlite'], 'React': ['react', 'reactjs'],
    'Node.js': ['node.js', 'nodejs'], 'Java': ['java'], 'C++': ['c++'],
    'Git': ['git', 'github'], 'Docker': ['docker'], 'AWS': ['aws', 'amazon web services'],
    'REST APIs': ['rest', 'restful', 'api', 'apis'], 'Testing': ['testing', 'pytest', 'jest', 'unit tests'],
    'Data structures': ['data structures', 'dsa'], 'Algorithms': ['algorithms', 'algorithm'],
    'Machine learning': ['machine learning', 'scikit-learn', 'pytorch', 'tensorflow'],
    'Excel': ['excel'], 'Power BI': ['power bi'], 'Communication': ['communication', 'stakeholder'],
    'Linux': ['linux'], 'System design': ['system design', 'distributed systems'],
    'HTML/CSS': ['html', 'css'], 'FastAPI': ['fastapi'], 'Django': ['django'],
}

QUESTIONS = [
    {'id':'intro','track':'Behavioral','question':'Tell me about yourself and why this role is your next step.','concepts':['experience','project','role'], 'guide':'Present focus → one relevant project with evidence → why this role. Keep it to 60–90 seconds.'},
    {'id':'ownership','track':'Behavioral','question':'Tell me about a difficult project where you took ownership. What changed because of your work?','concepts':['problem','action','result'], 'guide':'Use STAR: situation, task, your specific actions, and a measured result. Explain your own contribution.'},
    {'id':'conflict','track':'Behavioral','question':'Describe a disagreement with a teammate. How did you resolve it and what did you learn?','concepts':['listen','decision','learn'], 'guide':'Explain both perspectives fairly, the evidence used to decide, and what you would repeat or change.'},
    {'id':'hash','track':'Technical','question':'How would you find two numbers in an array that sum to a target? Explain complexity and edge cases.','concepts':['hash','complement','time','space','duplicate'], 'guide':'Compare a quadratic scan with a hash-map solution. Discuss O(n) expected time, O(n) space, duplicate values and avoiding reuse of an index.'},
    {'id':'api','track':'Technical','question':'Design an API for a job application tracker. How would you handle ownership, validation, and retries?','concepts':['auth','valid','idempot','status','test'], 'guide':'Describe resources and methods, per-user authorization, validation errors, idempotent requests, and tests for cross-user access.'},
    {'id':'sql','track':'Technical','question':'How would you find the second-highest distinct salary in SQL, including ties and missing values?','concepts':['distinct','null','rank','order'], 'guide':'Discuss DISTINCT with ordering or DENSE_RANK, ties, NULL filtering, and what happens when only one distinct salary exists.'},
    {'id':'debug','track':'Technical','question':'A service became slow after a release. How do you investigate and safely recover?','concepts':['metric','log','rollback','query','test'], 'guide':'Establish impact, compare latency and errors, inspect traces and database queries, mitigate safely, then verify and prevent regression.'},
    {'id':'tradeoff','track':'Project defense','question':'Walk me through the architecture of your strongest project. Which trade-off would you reconsider at ten times the traffic?','concepts':['architecture','database','trade','scale','test'], 'guide':'Follow one request through the system. Defend a concrete trade-off, identify a bottleneck, and explain how you would measure it.'},
    {'id':'failure','track':'Project defense','question':'Show how your project handles a failure. What have you tested, and what is still unverified?','concepts':['failure','test','error','recover','limit'], 'guide':'Name a reproducible failure, expected behavior, test evidence, recovery path, and an honest limitation.'},
]

def skills_in(text):
    return [skill for skill, aliases in SKILLS.items() if any(re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', text, re.I) for alias in aliases)]

def match_resume(resume, job):
    required, present = skills_in(job), skills_in(resume)
    matched = [s for s in required if s in present]
    missing = [s for s in required if s not in present]
    quantified = [line.strip() for line in resume.splitlines() if re.search(r'\d', line) and len(line.strip()) > 25]
    return {'score':round(100 * len(matched) / len(required)) if required else None,
            'matched':matched, 'missing':missing, 'recognized':required,
            'evidence':quantified[:6],
            'actions': [f'If you have used {s}, add a truthful project bullet demonstrating it; otherwise build a small exercise.' for s in missing[:4]] +
                       ([] if quantified else ['Add a measured outcome to a project bullet using numbers you can substantiate.']),
            'method':'Keyword coverage over a small curated skill vocabulary; not an ATS score or a prediction of selection. Context, negation, seniority, and proficiency are not evaluated.'}

def feedback(question_id, answer):
    q = next((q for q in QUESTIONS if q['id'] == question_id), None)
    if not q: raise ValueError('Unknown question')
    words = answer.split()
    coverage = [c for c in q['concepts'] if c in answer.lower()]
    checks = {
        'Enough detail to discuss': len(words) >= 60,
        'Concise enough to rehearse': 30 <= len(words) <= 300,
        'Addresses key concepts': len(coverage) >= 2,
        'Includes concrete evidence or an example': bool(re.search(r'\d|for example|for instance|in my|i built|i implemented', answer, re.I)),
    }
    return {'score':sum(checks.values()) * 25, 'checks':checks, 'covered':coverage,
            'missing':[c for c in q['concepts'] if c not in coverage], 'word_count':len(words),
            'guide':q['guide'], 'next_question':'What specific evidence supports your answer, and what would you do differently?',
            'method':'Offline structure checklist only. This does not verify technical correctness or predict interview performance.'}

def weakest_recent(interviews):
    latest = {}
    for attempt in interviews:
        latest.setdefault(attempt['question_id'], attempt)
    return min(latest.values(), key=lambda x:x['feedback']['score']) if latest else None

def make_plan(profile, applications, interviews):
    today = date.today()
    resume = profile.get('resume', '')
    active = [a for a in applications if a['status'] not in ('Rejected', 'Offer')]
    active.sort(key=lambda a: a.get('deadline') or '9999-12-31')
    tasks=[]
    if not resume.strip(): tasks.append(('profile', 'Add your résumé and target role', 'Profile', 15, 'The agent needs your actual experience to personalize the next steps.'))
    if active:
        a=active[0]; gaps=match_resume(resume,a.get('description',''))['missing']
        tasks.append(('tailor:'+a['id'], f"Prepare evidence for {a['company']}", 'Resume lab', 20, 'Practice ' + ', '.join(gaps[:3]) if gaps else 'Check your strongest project against the job description.'))
        if a.get('deadline'):
            tasks.append(('deadline:'+a['id'], f"Review {a['company']} deadline: {a['deadline']}", 'Applications', 10, 'Confirm the next step and record the outcome.'))
    else: tasks.append(('target','Add one real target opportunity','Applications',15,'Paste the job description so preparation is tied to a real role.'))
    weak=weakest_recent(interviews)
    tasks.append(('practice', 'Rehearse your weakest answer' if weak else 'Complete one mock interview answer', 'Interview studio', 15, next((q['question'] for q in QUESTIONS if weak and q['id']==weak['question_id']), 'Start with an introduction, then explain one technical decision.')))
    tasks.append(('proof','Create one piece of project evidence','Coach',25,'Record a working demo, a meaningful test, or a measured improvement. Never invent an outcome.'))
    if profile.get('skills'):
        tasks.append(('learning','Practice a skill you chose','Profile',20,'Build a small exercise in '+profile['skills']+'. Save a working example and explain one trade-off.'))
    return [{'id':f'{today}:{key}', 'title':title,'area':area,'minutes':minutes,'why':why,'date':str(today)} for key,title,area,minutes,why in tasks]

def coach_reply(message, state):
    profile=state['profile']; apps=state['applications']; history=state['interviews']
    lower=message.lower()
    if any(w in lower for w in ['resume','résumé','match']):
        if not profile.get('resume'): return 'Add your real résumé in Profile, then paste a target job in Resume lab. I will identify recognized skill gaps and evidence to strengthen without inventing experience.'
        if not apps: return 'Your résumé is saved. Add a target job description in Applications or Resume lab to compare it with actual role requirements.'
        m=match_resume(profile['resume'], apps[0]['description'])
        return 'For '+apps[0]['company']+':\n'+('\n'.join(m['actions']) or 'Recognized skills are covered. Rehearse an example proving each skill and check requirements outside the keyword vocabulary.')+'\n\n'+m['method']
    if any(w in lower for w in ['interview','practice','weak']):
        if history:
            weak=weakest_recent(history)
            return 'Your lowest saved structure score is '+str(weak['feedback']['score'])+'/100. Rehearse this guidance:\n'+weak['feedback']['guide']+'\n\nUse Interview studio to save a revision. Scores measure structure, not correctness.'
        return 'Start in Interview studio. Answer the introduction question aloud, then type your answer. I will check structure and evidence, save the attempt, and suggest a follow-up.'
    if any(w in lower for w in ['sell','money','monetiz','pricing']):
        return 'Start with a paid preparation service using this tool: a résumé evidence review, a mock interview, and a personalized seven-day plan. Validate willingness to pay with a small pilot. Sell your coaching and deliverables; automated billing, licensing, and multi-user hosting are not implemented in this local edition.'
    plan=make_plan(profile,apps,history)
    return 'Here is your next useful work'+(' for '+profile['role'] if profile.get('role') else '')+':\n\n'+'\n'.join(f"• {t['title']} ({t['minutes']} min) — {t['why']}" for t in plan)+'\n\nI used your saved profile, applications, and practice history. Offline mode supports preparation, résumé, interview, and monetization intents; choose local AI in Settings for open-ended conversation.'
