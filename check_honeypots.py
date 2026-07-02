"""Quick honeypot scan on our top-100 submission."""
import json, sys
sys.stdout.reconfigure(encoding='utf-8')

# Load the top 100 candidate IDs from our submission
top_ids = set()
with open('submission.csv', 'r') as f:
    next(f)
    for line in f:
        top_ids.add(line.split(',')[0])

# Load full candidate data for those IDs
candidates = []
with open(r'..\India_runs_data_and_ai_challenge\candidates.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        c = json.loads(line.strip())
        if c['candidate_id'] in top_ids:
            candidates.append(c)

print('=== HONEYPOT SCAN ON TOP 100 ===')
suspicious = 0
for c in candidates:
    flags = []
    skills = c.get('skills', [])
    yoe = c['profile']['years_of_experience']
    career = c.get('career_history', [])

    # Expert skills with 0 duration
    exp_zero = sum(1 for s in skills if s.get('proficiency') == 'expert' and s.get('duration_months', 0) == 0)
    if exp_zero >= 3:
        flags.append(f'{exp_zero} expert skills with 0 months')

    # Too many skills
    if len(skills) > 30:
        flags.append(f'{len(skills)} total skills')

    # Career months vs claimed years
    total_months = sum(r.get('duration_months', 0) for r in career)
    if total_months > yoe * 12 * 1.8:
        flags.append(f'career {total_months}mo vs {yoe}yr claimed')

    # Expert with 0 endorsements
    exp_no_end = sum(1 for s in skills if s.get('proficiency') == 'expert' and s.get('endorsements', 0) == 0)
    if exp_no_end >= 5:
        flags.append(f'{exp_no_end} expert skills with 0 endorsements')

    if flags:
        suspicious += 1
        cid = c['candidate_id']
        title = c['profile']['current_title']
        print(f'  WARNING: {cid} ({title}) -> {" | ".join(flags)}')

print(f'\nSuspicious candidates in top 100: {suspicious}/100')
if suspicious == 0:
    print('CLEAN — No honeypots detected in top 100!')
