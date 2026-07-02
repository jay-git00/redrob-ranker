"""
rank.py — Redrob Intelligent Candidate Discovery & Ranking Engine
=================================================================
Main entry point. Produces a top-100 CSV from 100K candidates.

Usage:
    python rank.py --candidates ./candidates.jsonl --out ./submission.csv

Architecture:
    Stage 1: Load & Parse (stream JSONL, build lightweight dicts)
    Stage 2: Hard Filters (remove obviously unfit, cut 100K → ~5K)
    Stage 3: Multi-Dimensional Scoring
        3a. Skill Match Score (0-1)
        3b. Career & Experience Score (0-1)
        3c. Text Similarity Score (0-1)
        3d. Behavioral Signal Score (0-1)
    Stage 4: Honeypot Detection (flag & penalize impossible profiles)
    Stage 5: Composite Ranking + Reasoning Generation
    Stage 6: Output top-100 CSV

Constraints: CPU only, 16 GB RAM, 5 min runtime, no network calls.
"""

import argparse
import csv
import json
import math
import re
import sys
import time
from collections import Counter
from datetime import datetime, date

# ── Local imports ──────────────────────────────────────────────────────────
from src.config import (
    JD_FULL_TEXT, JD_EXPERIENCE_RANGE, JD_EXPERIENCE_HARD_MIN,
    JD_EXPERIENCE_HARD_MAX, JD_LOCATION,
    TIER1_SKILLS, TIER2_SKILLS, TIER3_SKILLS,
    TITLE_EXACT, TITLE_STRONG, TITLE_MODERATE, TITLE_WEAK,
    WEIGHTS, SIGNAL_WEIGHTS, PRODUCTION_KEYWORDS, RESEARCH_ONLY_KEYWORDS,
    HONEYPOT_THRESHOLDS,
)


# ============================================================================
# STAGE 1: DATA LOADING
# ============================================================================

def load_candidates(path: str) -> list[dict]:
    """Stream-load candidates from JSONL. Memory-efficient: ~3 GB for 100K."""
    candidates = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                candidates.append(json.loads(line))
    return candidates


# ============================================================================
# STAGE 2: HARD FILTERS
# ============================================================================

def passes_hard_filters(c: dict) -> bool:
    """Quick reject candidates who have zero chance of being relevant."""
    profile = c.get("profile", {})
    yoe = profile.get("years_of_experience", 0)

    # Too junior (< 3 years) — cannot be "senior"
    if yoe < JD_EXPERIENCE_HARD_MIN:
        return False

    # Too senior (> 20 years) — probably not writing code anymore
    if yoe > JD_EXPERIENCE_HARD_MAX:
        return False

    # Must have at least *some* skills listed
    skills = c.get("skills", [])
    if len(skills) == 0:
        return False

    # Must have been active in the last 6 months
    signals = c.get("redrob_signals", {})
    last_active = signals.get("last_active_date", "")
    if last_active:
        try:
            last_dt = datetime.strptime(last_active, "%Y-%m-%d").date()
            days_since = (date(2026, 6, 1) - last_dt).days
            if days_since > 365:  # inactive for over a year
                return False
        except ValueError:
            pass

    return True


# ============================================================================
# STAGE 3a: SKILL MATCH SCORING
# ============================================================================

def normalize_skill(name: str) -> str:
    """Normalize skill name for fuzzy matching."""
    return re.sub(r'[^a-z0-9\s/+#]', '', name.lower().strip())


def score_skills(c: dict) -> float:
    """
    Score candidate's skills against JD requirements.
    Returns 0.0 to 1.0.

    Strategy:
      - Check each candidate skill against Tier1/Tier2/Tier3 sets
      - Weight by proficiency level AND endorsements AND duration
      - Use skill_assessment_scores as gold-standard override
    """
    skills = c.get("skills", [])
    signals = c.get("redrob_signals", {})
    assessments = signals.get("skill_assessment_scores", {})

    proficiency_weight = {
        "expert": 1.0,
        "advanced": 0.8,
        "intermediate": 0.5,
        "beginner": 0.25,
    }

    tier1_hits = 0
    tier1_total_weight = 0
    tier2_hits = 0
    tier2_total_weight = 0
    tier3_hits = 0

    for skill in skills:
        name = normalize_skill(skill.get("name", ""))
        prof = skill.get("proficiency", "beginner")
        endorsements = skill.get("endorsements", 0)
        duration = skill.get("duration_months", 0)

        pw = proficiency_weight.get(prof, 0.25)

        # Endorsement bonus: logarithmic scaling
        endorsement_bonus = min(math.log2(endorsements + 1) / 6, 0.3)

        # Duration bonus: more months = more credible
        duration_bonus = min(duration / 60, 0.2)  # cap at 5 years

        # Assessment override: if they scored on the platform, that's gold
        assessment_score = 0
        for assess_key, assess_val in assessments.items():
            if normalize_skill(assess_key) == name:
                assessment_score = assess_val / 100.0  # 0-1
                break

        skill_weight = pw + endorsement_bonus + duration_bonus
        if assessment_score > 0:
            skill_weight = max(skill_weight, assessment_score * 1.5)

        # Check which tier this skill belongs to
        matched_tier = None
        for tier1_skill in TIER1_SKILLS:
            if tier1_skill in name or name in tier1_skill:
                matched_tier = 1
                break

        if not matched_tier:
            for tier2_skill in TIER2_SKILLS:
                if tier2_skill in name or name in tier2_skill:
                    matched_tier = 2
                    break

        if not matched_tier:
            for tier3_skill in TIER3_SKILLS:
                if tier3_skill in name or name in tier3_skill:
                    matched_tier = 3
                    break

        if matched_tier == 1:
            tier1_hits += 1
            tier1_total_weight += skill_weight
        elif matched_tier == 2:
            tier2_hits += 1
            tier2_total_weight += skill_weight
        elif matched_tier == 3:
            tier3_hits += 1

    # Normalize scores
    # Tier 1: most important. Max realistic hits ~10-15
    tier1_score = min(tier1_total_weight / 8.0, 1.0)

    # Tier 2: nice to have. Bonus on top
    tier2_score = min(tier2_total_weight / 6.0, 1.0)

    # Tier 3: minor signal
    tier3_score = min(tier3_hits / 5.0, 1.0)

    # Weighted combination: Tier1 dominates
    final = 0.65 * tier1_score + 0.25 * tier2_score + 0.10 * tier3_score

    return min(final, 1.0)


# ============================================================================
# STAGE 3b: CAREER & EXPERIENCE SCORING
# ============================================================================

def score_title(title: str) -> float:
    """Score a job title against JD target titles."""
    t = title.lower().strip()
    for exact in TITLE_EXACT:
        if exact in t or t in exact:
            return 1.0
    for strong in TITLE_STRONG:
        if strong in t or t in strong:
            return 0.85
    for moderate in TITLE_MODERATE:
        if moderate in t or t in moderate:
            return 0.6
    for weak in TITLE_WEAK:
        if weak in t or t in weak:
            return 0.3
    return 0.1


def score_experience_years(yoe: float) -> float:
    """Bell curve scoring centered on the JD sweet spot (5-9 years)."""
    ideal_min, ideal_max = JD_EXPERIENCE_RANGE
    ideal_center = (ideal_min + ideal_max) / 2  # 7

    if ideal_min <= yoe <= ideal_max:
        return 1.0
    elif yoe < ideal_min:
        # Linear decay below minimum
        return max(0.2, 1.0 - (ideal_min - yoe) * 0.2)
    else:
        # Slower decay above maximum
        return max(0.1, 1.0 - (yoe - ideal_max) * 0.1)


def count_production_keywords(text: str) -> int:
    """Count production-related keywords in career descriptions."""
    text_lower = text.lower()
    return sum(1 for kw in PRODUCTION_KEYWORDS if kw in text_lower)


def count_research_keywords(text: str) -> int:
    """Count research-only keywords (negative signal per JD)."""
    text_lower = text.lower()
    return sum(1 for kw in RESEARCH_ONLY_KEYWORDS if kw in text_lower)


def score_career(c: dict) -> float:
    """
    Score candidate's career history against JD requirements.
    Returns 0.0 to 1.0.
    """
    profile = c.get("profile", {})
    career = c.get("career_history", [])
    yoe = profile.get("years_of_experience", 0)

    # 1. Current title match
    current_title = profile.get("current_title", "")
    title_score = score_title(current_title)

    # 2. Best historical title match (career trajectory)
    best_hist_title = 0
    for role in career:
        role_title_score = score_title(role.get("title", ""))
        best_hist_title = max(best_hist_title, role_title_score)

    # 3. Experience years fit
    exp_score = score_experience_years(yoe)

    # 4. Production vs Research signal
    all_descriptions = " ".join(role.get("description", "") for role in career)
    summary = profile.get("summary", "")
    combined_text = summary + " " + all_descriptions

    prod_count = count_production_keywords(combined_text)
    research_count = count_research_keywords(combined_text)

    # Production signal: logarithmic (diminishing returns)
    prod_score = min(math.log2(prod_count + 1) / 4, 1.0)

    # Research penalty: if mostly research and no production, penalize
    research_penalty = 0
    if research_count > 3 and prod_count < 2:
        research_penalty = 0.2

    # 5. Company size/industry bonus
    industry_bonus = 0
    current_industry = profile.get("current_industry", "").lower()
    for ind in ["technology", "software", "ai", "ml", "saas", "internet",
                "hr tech", "recruiting", "marketplace"]:
        if ind in current_industry:
            industry_bonus = 0.05
            break

    # 6. Career progression bonus (went from junior → senior)
    progression_bonus = 0
    if len(career) >= 2:
        first_title_score = score_title(career[-1].get("title", ""))
        last_title_score = score_title(career[0].get("title", ""))
        if last_title_score > first_title_score:
            progression_bonus = 0.05

    # Weighted combination
    final = (
        0.30 * title_score +
        0.10 * best_hist_title +
        0.25 * exp_score +
        0.25 * prod_score +
        0.05 * progression_bonus +
        industry_bonus
        - research_penalty
    )

    return max(0.0, min(final, 1.0))


# ============================================================================
# STAGE 3c: TEXT SIMILARITY (Lightweight TF-IDF)
# ============================================================================

def tokenize(text: str) -> list[str]:
    """Simple tokenizer: lowercase, alphanumeric, remove stopwords."""
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "have", "has", "had", "do", "does", "did", "will", "would", "could",
        "should", "may", "might", "can", "this", "that", "these", "those",
        "i", "we", "you", "he", "she", "it", "they", "me", "us", "my", "our",
        "your", "his", "her", "its", "their", "what", "which", "who", "whom",
        "not", "no", "nor", "so", "if", "then", "than", "too", "very",
        "just", "about", "also", "as", "into",
    }
    tokens = re.findall(r'\b[a-z][a-z0-9+#/.]{1,}\b', text.lower())
    return [t for t in tokens if t not in stopwords]


def build_tf(tokens: list[str]) -> dict[str, float]:
    """Term frequency (normalized)."""
    counts = Counter(tokens)
    total = len(tokens) if tokens else 1
    return {t: c / total for t, c in counts.items()}


def cosine_sim(tf1: dict, tf2: dict) -> float:
    """Cosine similarity between two TF vectors."""
    common = set(tf1.keys()) & set(tf2.keys())
    if not common:
        return 0.0
    dot = sum(tf1[k] * tf2[k] for k in common)
    mag1 = math.sqrt(sum(v**2 for v in tf1.values()))
    mag2 = math.sqrt(sum(v**2 for v in tf2.values()))
    if mag1 == 0 or mag2 == 0:
        return 0.0
    return dot / (mag1 * mag2)


# Pre-compute JD text vector
_jd_tokens = tokenize(JD_FULL_TEXT)
_jd_tf = build_tf(_jd_tokens)


def score_text_similarity(c: dict) -> float:
    """TF-IDF cosine similarity between candidate text and JD."""
    profile = c.get("profile", {})
    career = c.get("career_history", [])

    # Combine all candidate text
    parts = [
        profile.get("headline", ""),
        profile.get("summary", ""),
    ]
    for role in career:
        parts.append(role.get("title", ""))
        parts.append(role.get("description", ""))

    # Add skill names as text tokens
    for skill in c.get("skills", []):
        parts.append(skill.get("name", ""))

    combined = " ".join(parts)
    candidate_tokens = tokenize(combined)
    candidate_tf = build_tf(candidate_tokens)

    return cosine_sim(_jd_tf, candidate_tf)


# ============================================================================
# STAGE 3d: BEHAVIORAL SIGNAL SCORING
# ============================================================================

def score_behavioral(c: dict) -> float:
    """
    Score Redrob platform behavioral signals.
    Returns 0.0 to 1.0.
    """
    signals = c.get("redrob_signals", {})
    score = 0.0

    # 1. Recruiter response rate (0-1) — will they even reply?
    rr = signals.get("recruiter_response_rate", 0)
    score += SIGNAL_WEIGHTS["recruiter_response_rate"] * rr

    # 2. Interview completion rate (0-1) — do they show up?
    icr = signals.get("interview_completion_rate", 0)
    score += SIGNAL_WEIGHTS["interview_completion_rate"] * icr

    # 3. GitHub activity score (0-100, -1=no github)
    github = signals.get("github_activity_score", -1)
    if github >= 0:
        score += SIGNAL_WEIGHTS["github_activity_score"] * (github / 100)
    else:
        score += SIGNAL_WEIGHTS["github_activity_score"] * 0.3  # neutral

    # 4. Profile completeness (0-100)
    pc = signals.get("profile_completeness_score", 0)
    score += SIGNAL_WEIGHTS["profile_completeness_score"] * (pc / 100)

    # 5. Open to work flag
    otw = signals.get("open_to_work_flag", False)
    score += SIGNAL_WEIGHTS["open_to_work_flag"] * (1.0 if otw else 0.3)

    # 6. Last active recency
    last_active = signals.get("last_active_date", "")
    if last_active:
        try:
            last_dt = datetime.strptime(last_active, "%Y-%m-%d").date()
            days_since = (date(2026, 6, 1) - last_dt).days
            recency = max(0, 1.0 - days_since / 180)
            score += SIGNAL_WEIGHTS["last_active_recency"] * recency
        except ValueError:
            score += SIGNAL_WEIGHTS["last_active_recency"] * 0.5

    # 7. Offer acceptance rate (-1 to 1, -1=no history)
    oar = signals.get("offer_acceptance_rate", -1)
    if oar >= 0:
        score += SIGNAL_WEIGHTS["offer_acceptance_rate"] * oar
    else:
        score += SIGNAL_WEIGHTS["offer_acceptance_rate"] * 0.5

    # 8. Notice period (shorter = better, 0-180 days)
    notice = signals.get("notice_period_days", 90)
    notice_score = max(0, 1.0 - notice / 90)  # 0 days = 1.0, 90+ = 0
    score += SIGNAL_WEIGHTS["notice_period"] * notice_score

    # 9. Willing to relocate
    relocate = signals.get("willing_to_relocate", False)
    score += SIGNAL_WEIGHTS["willing_to_relocate"] * (1.0 if relocate else 0.3)

    # 10. Verified signals (email, phone, linkedin)
    verified = 0
    if signals.get("verified_email", False): verified += 1
    if signals.get("verified_phone", False): verified += 1
    if signals.get("linkedin_connected", False): verified += 1
    score += SIGNAL_WEIGHTS["verified_signals"] * (verified / 3)

    # 11. Saved by recruiters
    saved = signals.get("saved_by_recruiters_30d", 0)
    score += SIGNAL_WEIGHTS["saved_by_recruiters"] * min(saved / 10, 1.0)

    # 12. Connection count
    connections = signals.get("connection_count", 0)
    score += SIGNAL_WEIGHTS["connection_count"] * min(connections / 500, 1.0)

    return min(score, 1.0)


# ============================================================================
# STAGE 4: HONEYPOT DETECTION
# ============================================================================

def detect_honeypot(c: dict) -> tuple[bool, str]:
    """
    Detect honeypot candidates with subtly impossible profiles.
    Returns (is_honeypot: bool, reason: str).
    """
    profile = c.get("profile", {})
    skills = c.get("skills", [])
    career = c.get("career_history", [])
    signals = c.get("redrob_signals", {})
    yoe = profile.get("years_of_experience", 0)

    red_flags = 0
    reasons = []

    # 1. Expert skills with 0 duration months
    expert_zero_duration = sum(
        1 for s in skills
        if s.get("proficiency") == "expert" and s.get("duration_months", 0) == 0
    )
    if expert_zero_duration >= HONEYPOT_THRESHOLDS["max_expert_skills_with_zero_duration"]:
        red_flags += 2
        reasons.append(f"{expert_zero_duration} expert skills with 0 months usage")

    # 2. Impossibly long tenure at one company
    for role in career:
        duration = role.get("duration_months", 0)
        if duration > HONEYPOT_THRESHOLDS["max_years_at_single_company"] * 12:
            # Check if this exceeds total experience
            if duration / 12 > yoe * HONEYPOT_THRESHOLDS["impossible_experience_ratio"]:
                red_flags += 2
                reasons.append(f"Role duration {duration}mo exceeds total experience {yoe}yr")

    # 3. Career duration vs claimed experience
    total_career_months = sum(r.get("duration_months", 0) for r in career)
    if total_career_months > 0 and yoe > 0:
        ratio = total_career_months / (yoe * 12)
        if ratio > 2.0:  # Total career > 2x claimed years
            red_flags += 1
            reasons.append(f"Career months {total_career_months} >> claimed {yoe} years")

    # 4. Too many skills (unrealistic breadth)
    if len(skills) > HONEYPOT_THRESHOLDS["max_skills_count"]:
        red_flags += 1
        reasons.append(f"{len(skills)} skills listed (suspiciously many)")

    # 5. Expert in everything with no endorsements
    expert_no_endorsements = sum(
        1 for s in skills
        if s.get("proficiency") == "expert" and s.get("endorsements", 0) == 0
    )
    if expert_no_endorsements >= 5:
        red_flags += 2
        reasons.append(f"{expert_no_endorsements} expert skills with 0 endorsements")

    # 6. Perfect signals but contradictory behavior
    pc = signals.get("profile_completeness_score", 0)
    apps = signals.get("applications_submitted_30d", 0)
    rr = signals.get("recruiter_response_rate", 0)
    if pc > 95 and apps == 0 and rr == 0:
        red_flags += 1
        reasons.append("Perfect profile but zero activity/response")

    # 7. Start date in the future for current role
    for role in career:
        start = role.get("start_date", "")
        if start and role.get("is_current", False):
            try:
                start_dt = datetime.strptime(start, "%Y-%m-%d").date()
                if start_dt > date(2026, 6, 1):
                    red_flags += 3
                    reasons.append(f"Current role starts in the future: {start}")
            except ValueError:
                pass

    # 8. Education end year > current year but very experienced
    for edu in c.get("education", []):
        end_year = edu.get("end_year", 0)
        if end_year > 2026 and yoe > 5:
            red_flags += 2
            reasons.append(f"Still studying (end {end_year}) but {yoe} years experience")

    is_honeypot = red_flags >= 3
    return is_honeypot, "; ".join(reasons) if reasons else ""


# ============================================================================
# STAGE 5: REASONING GENERATION
# ============================================================================

def generate_reasoning(c: dict, scores: dict) -> str:
    """
    Generate a specific, honest, 1-2 sentence reasoning for why this
    candidate was ranked at this position.
    """
    profile = c.get("profile", {})
    signals = c.get("redrob_signals", {})
    skills = c.get("skills", [])

    title = profile.get("current_title", "Unknown")
    company = profile.get("current_company", "Unknown")
    yoe = profile.get("years_of_experience", 0)
    rr = signals.get("recruiter_response_rate", 0)
    github = signals.get("github_activity_score", -1)

    # Count tier-1 skill hits
    tier1_count = 0
    tier1_names = []
    for s in skills:
        name = normalize_skill(s.get("name", ""))
        for t1 in TIER1_SKILLS:
            if t1 in name or name in t1:
                tier1_count += 1
                tier1_names.append(s.get("name", ""))
                break

    # Pick top 3 most relevant skills to mention
    top_skills = tier1_names[:3] if tier1_names else [s.get("name", "") for s in skills[:3]]
    skills_str = ", ".join(top_skills) if top_skills else "general engineering"

    # Build reasoning
    parts = []
    parts.append(f"{title} at {company} with {yoe:.1f} years of experience")
    parts.append(f"core skills include {skills_str} ({tier1_count} JD-aligned skills)")

    if rr >= 0.5:
        parts.append(f"strong recruiter engagement ({rr:.0%} response rate)")
    elif rr > 0:
        parts.append(f"moderate responsiveness ({rr:.0%} response rate)")

    if github >= 60:
        parts.append(f"active GitHub contributor (score {github:.0f}/100)")

    return "; ".join(parts) + "."


# ============================================================================
# STAGE 6: MAIN RANKING PIPELINE
# ============================================================================

def rank_candidates(candidates_path: str, output_path: str):
    """Full ranking pipeline: load → filter → score → rank → output CSV."""

    start_time = time.time()
    print(f"[{time.time()-start_time:.1f}s] Loading candidates from {candidates_path}...")

    candidates = load_candidates(candidates_path)
    print(f"[{time.time()-start_time:.1f}s] Loaded {len(candidates)} candidates")

    # ── Stage 2: Hard Filters ──────────────────────────────────────────────
    print(f"[{time.time()-start_time:.1f}s] Applying hard filters...")
    filtered = [c for c in candidates if passes_hard_filters(c)]
    print(f"[{time.time()-start_time:.1f}s] {len(filtered)} candidates pass hard filters "
          f"({len(candidates) - len(filtered)} eliminated)")

    # ── Stage 3 + 4: Score all filtered candidates ─────────────────────────
    print(f"[{time.time()-start_time:.1f}s] Scoring {len(filtered)} candidates...")

    scored = []
    honeypot_count = 0

    for i, c in enumerate(filtered):
        if (i + 1) % 2000 == 0:
            print(f"[{time.time()-start_time:.1f}s]   ...scored {i+1}/{len(filtered)}")

        # Multi-dimensional scoring
        skill_s = score_skills(c)
        career_s = score_career(c)
        text_s = score_text_similarity(c)
        behavioral_s = score_behavioral(c)

        # Honeypot detection
        is_honeypot, hp_reason = detect_honeypot(c)
        if is_honeypot:
            honeypot_count += 1
            continue  # Skip honeypots entirely

        # Composite score
        composite = (
            WEIGHTS["skill_score"] * skill_s +
            WEIGHTS["career_score"] * career_s +
            WEIGHTS["text_score"] * text_s +
            WEIGHTS["behavioral_score"] * behavioral_s
        )

        scores = {
            "skill": skill_s,
            "career": career_s,
            "text": text_s,
            "behavioral": behavioral_s,
            "composite": composite,
        }

        scored.append((c, scores))

    print(f"[{time.time()-start_time:.1f}s] Scored {len(scored)} candidates, "
          f"flagged {honeypot_count} honeypots")

    # ── Stage 5: Sort & produce top 100 ────────────────────────────────────
    print(f"[{time.time()-start_time:.1f}s] Ranking and generating output...")

    scored.sort(key=lambda x: x[1]["composite"], reverse=True)
    top100 = scored[:100]

    # Generate CSV
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["candidate_id", "rank", "score", "reasoning"])

        for rank, (c, scores) in enumerate(top100, start=1):
            cid = c["candidate_id"]
            score = round(scores["composite"], 4)
            reasoning = generate_reasoning(c, scores)
            writer.writerow([cid, rank, score, reasoning])

    elapsed = time.time() - start_time
    print(f"\n{'='*60}")
    print(f"DONE in {elapsed:.1f}s")
    print(f"Output: {output_path}")
    print(f"Top candidate: {top100[0][0]['candidate_id']} "
          f"(score={top100[0][1]['composite']:.4f})")
    print(f"100th candidate: {top100[-1][0]['candidate_id']} "
          f"(score={top100[-1][1]['composite']:.4f})")
    print(f"Honeypots eliminated: {honeypot_count}")
    print(f"{'='*60}")


# ============================================================================
# CLI ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Redrob Intelligent Candidate Discovery & Ranking Engine"
    )
    parser.add_argument(
        "--candidates", required=True,
        help="Path to candidates.jsonl file"
    )
    parser.add_argument(
        "--out", default="./submission.csv",
        help="Path to output CSV file (default: ./submission.csv)"
    )
    args = parser.parse_args()

    rank_candidates(args.candidates, args.out)
