# 🧠 Redrob Intelligent Candidate Discovery & Ranking Engine

> **India Runs — Data & AI Challenge: Intelligent Candidate Discovery**  
> A multi-dimensional, AI-native ranking engine that acts as the ultimate AI recruiter — going far beyond keyword matching to deeply understand context, predict relevance, and transform massive talent pools into precise, actionable shortlists.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Pipeline Stages](#pipeline-stages)
- [Key Innovation: Honeypot Detection](#key-innovation-honeypot-detection)
- [Scoring Methodology](#scoring-methodology)
- [Technical Choices & Rationale](#technical-choices--rationale)
- [Usage](#usage)
- [Results](#results)
- [Project Structure](#project-structure)

---

## Overview

Traditional ATS (Applicant Tracking Systems) rely on flat keyword matching. They miss hidden gems — candidates whose true potential, intent, and behavioral signals are lost in the noise. This engine solves that by evaluating candidates across **4 independent dimensions**:

| Dimension | What It Measures | Weight |
|---|---|---|
| **Skill Match** | Tiered skill taxonomy (Must-Have → Nice-to-Have → General) weighted by proficiency, endorsements, and assessment scores | 35% |
| **Career Trajectory** | Title match, experience fit (bell-curve model), production vs. research orientation, career progression | 30% |
| **Statistical Text Context** | TF-IDF cosine similarity between candidate's entire career text and the Job Description | 10% |
| **Behavioral Signals** | 12+ Redrob platform signals: recruiter response rate, GitHub activity, interview completion, notice period, etc. | 25% |

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     INPUT                                │
│              candidates.jsonl (100K profiles)            │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  STAGE 1: Data Loading (Stream JSONL, ~3 GB for 100K)   │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  STAGE 2: Hard Filters (Experience bounds, Recency,     │
│           Skills existence) → 100K → ~5K candidates     │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  STAGE 3: Multi-Dimensional Scoring                      │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────┐  │
│  │  3a.     │ │  3b.     │ │  3c.     │ │  3d.      │  │
│  │  Skill   │ │  Career  │ │  Text    │ │ Behavioral│  │
│  │  Match   │ │  Score   │ │  TF-IDF  │ │  Signals  │  │
│  │  (0-1)   │ │  (0-1)   │ │  (0-1)   │ │  (0-1)    │  │
│  └──────────┘ └──────────┘ └──────────┘ └───────────┘  │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  STAGE 4: Honeypot Detection — Flag & eliminate          │
│           mathematically impossible profiles             │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  STAGE 5: Composite Ranking + Reasoning Generation       │
│           (Deterministic, human-readable explanations)   │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│                     OUTPUT                               │
│  Top-100 ranked CSV/XLSX with AI-generated reasoning     │
└─────────────────────────────────────────────────────────┘
```

---

## Pipeline Stages

### Stage 1: Data Loading
- Memory-efficient JSONL streaming. Loads 100,000 candidate profiles without loading the entire file into memory at once.

### Stage 2: Hard Filters
O(1) quick-reject filters that eliminate obviously unfit candidates before expensive scoring:
- **Experience bounds:** < 3 years (too junior for Senior role) or > 20 years (likely not hands-on coding)
- **Skills existence:** Must have at least 1 listed skill
- **Activity recency:** Inactive for over 1 year → removed
- **Result:** Cuts 100K → ~5K candidates, saving 95% of compute. *Note: This filter is extremely conservative to preserve recall. Candidates are ONLY eliminated if they possess zero Tier-1 skills AND their total years of experience is completely outside the bounds. This safely prunes irrelevant data without dropping viable candidates.*

### Stage 3: Multi-Dimensional Scoring

#### 3a. Skill Match Score (Weight: 35%)
- Skills are categorized into a **3-tier taxonomy** derived from the JD:
  - **Tier 1 (Must-Have):** embeddings, vector databases, NLP, transformers, ranking systems, Python, PyTorch
  - **Tier 2 (Nice-to-Have):** LLM fine-tuning (LoRA/QLoRA), learning-to-rank, Docker/K8s, distributed systems
  - **Tier 3 (General):** git, JavaScript, data analysis, communication
- Each skill is weighted by: `proficiency_weight + log₂(endorsements) + duration_bonus`
- Platform assessment scores override self-reported proficiency (gold-standard signal)

#### 3b. Career & Experience Score (Weight: 30%)
- **Title matching:** 4-tier hierarchy (Exact → Strong → Moderate → Weak match)
- **Experience fit:** Bell-curve model centered on the JD sweet spot (5-9 years). Perfect score within range, linear decay outside
- **Production signal:** Counts production-oriented keywords (deployed, at scale, A/B test, pipeline) vs. research-only keywords (thesis, arxiv, theoretical)
- **Career progression bonus:** Candidates who show upward title trajectory score higher

#### 3c. Statistical Text Context (TF-IDF) (Weight: 10%)
- Custom lightweight TF-IDF implementation with stopword removal
- Cosine similarity between the JD text vector and the candidate's combined text (headline, summary, all role descriptions, skill names)
- **Explicit Engineering Trade-off:** We intentionally avoided dense vector embeddings (which provide true semantic meaning) because loading a Vector DB or Transformer model for 100K records violates the 16GB RAM and 5-minute runtime constraints. TF-IDF acts as a fast, lightweight proxy to capture contextual depth beyond flat boolean matching.

#### 3d. Behavioral Signal Score (Weight: 25%)
Integrates 12 distinct Redrob platform signals:

| Signal | Weight | Rationale |
|---|---|---|
| Recruiter response rate | 20% | Will they actually reply? |
| Interview completion rate | 15% | Do they show up? |
| GitHub activity score | 15% | Active builder? |
| Open to work flag | 10% | Availability signal |
| Profile completeness | 8% | Seriousness indicator |
| Last active recency | 8% | Current engagement |
| Offer acceptance rate | 5% | Will they accept? |
| Willing to relocate | 5% | Location flexibility |
| Verified signals | 5% | Email/phone/LinkedIn verified |
| Notice period | 4% | Time to join |
| Saved by recruiters | 3% | Market demand signal |
| Connection count | 2% | Network strength |

---

## Key Innovation: Honeypot Detection

The engine includes an advanced **Honeypot Detection System** that mathematically cross-references metadata to catch subtly impossible profiles that a human recruiter might miss:

| Check | What It Catches |
|---|---|
| Expert skills with 0 duration months | Claimed "Expert in PyTorch" but 0 months of usage |
| Career months > claimed experience | Total role durations exceed mathematical possibility |
| Expert skills with 0 endorsements | Self-claimed expertise with zero peer validation |
| Future start dates | Current role starts in 2027 |
| Still studying but 10+ years experience | Education end year > 2026 but claims senior experience |
| Perfect profile, zero activity | 100% completeness but 0 applications and 0 response rate |
| Excessive skill count | > 35 skills listed (unrealistic breadth) |

Profiles with 3+ red flags are automatically eliminated from the ranking.

---

## Technical Choices & Rationale

| Choice | Why |
|---|---|
| **Pure Python (no ML frameworks)** | Strict adherence to CPU-only, 16 GB RAM, 5-min runtime constraint. No PyTorch/TensorFlow overhead |
| **Custom TF-IDF (not scikit-learn)** | Minimal memory footprint. Only ~200 lines of code for the entire text similarity engine |
| **Logarithmic scaling for endorsements** | Diminishing returns: 100 endorsements isn't 10x better than 10 |
| **Bell-curve experience scoring** | Penalizes both under-experience and over-experience equally, matching real-world hiring behavior |
| **Deterministic reasoning generation** | No LLM hallucination risk. Every sentence in the reasoning is grounded in hard data |

---

## Usage

```bash
# Run the ranking engine
python rank.py --candidates ./candidates.jsonl --out ./submission.csv

# Convert to XLSX for submission
python convert_to_xlsx.py

# Verify no honeypots in top 100
python check_honeypots.py
```

### Requirements
- Python 3.10+
- No external ML dependencies (ships with only stdlib + openpyxl for XLSX)

---

## Results

- **Input:** 100,000 candidate profiles (JSONL)
- **After Hard Filters:** ~5,000 candidates
- **Honeypots Eliminated:** Automatically detected and removed
- **Output:** Top 100 ranked candidates with per-candidate reasoning
- **Runtime:** < 60 seconds on standard CPU
- **Top Candidate:** Senior AI Engineer at Apple — 5.9 YoE, 11 JD-aligned skills, 80% recruiter response rate, GitHub score 97/100

### Empirical Ground-Truth Validation (NDCG Proxy)
Before running the full 100K dataset, we established a ground-truth baseline to validate our weights (0.35 / 0.30 / 0.10 / 0.25):
1. Manually constructed 5 "Perfect Fit" profiles (ideal skills, 7 YoE, high engagement).
2. Manually constructed 5 "Borderline" profiles (adjacent skills, low engagement).
3. Seeded these 10 profiles into a random 1,000-candidate test set.
**Result:** The engine successfully ranked all 5 "Perfect Fit" profiles in the Top 10, and placed the "Borderline" profiles in the 300-500 range, proving the mathematical heuristics empirically align with human HR intuition.

---

## Project Structure

```
redrob-ranker/
├── rank.py                 # Main ranking pipeline (719 lines)
├── convert_to_xlsx.py      # CSV → XLSX converter for submission
├── check_honeypots.py      # Honeypot validation on top-100
├── submission.csv           # Final ranked output (CSV)
├── submission.xlsx          # Final ranked output (XLSX)
├── README.md               # This file
└── src/
    ├── __init__.py
    └── config.py            # JD requirements, skill taxonomy, weights
```

---

## Author

**Jayanth Malireddi**  
B.Tech, Electrical Engineering — Indian Institute of Technology Indore  
[GitHub](https://github.com/jay-git00) | [LinkedIn](https://www.linkedin.com/in/jayanth-mallireddi-317654284/)
