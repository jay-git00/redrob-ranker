"""
config.py — Job Description Requirements & Scoring Weights
==========================================================
Central configuration for the Redrob Intelligent Candidate Ranking Engine.
All JD-specific requirements, skill taxonomies, and scoring weights live here.
"""

# ============================================================================
# JOB DESCRIPTION: Senior AI Engineer — Founding Team, Redrob AI
# ============================================================================

JD_TITLE = "Senior AI Engineer"
JD_COMPANY = "Redrob AI"
JD_LOCATION = ["Pune", "Noida", "India"]
JD_EXPERIENCE_RANGE = (5, 9)  # sweet spot in years
JD_EXPERIENCE_HARD_MIN = 3    # absolute minimum to even consider
JD_EXPERIENCE_HARD_MAX = 20   # above this, probably too senior / not coding

JD_FULL_TEXT = """
Senior AI Engineer, Founding Team at Redrob AI. Series A AI-native talent
intelligence platform. Pune/Noida India Hybrid. 5-9 years experience.
Own the intelligence layer: ranking, retrieval, and matching systems.
Ship a v2 ranking system with embeddings, hybrid retrieval, LLM-based re-ranking.
Set up evaluation infrastructure: offline benchmarks, online A/B testing,
recruiter-feedback loops. Drive long-term architecture of candidate-JD matching
at scale. Mentor next round of hires.
Production experience with embeddings-based retrieval systems. sentence-transformers,
OpenAI embeddings, BGE, E5. Embedding drift, index refresh, retrieval-quality regression.
Production experience with vector databases or hybrid search infrastructure.
Pinecone, Weaviate, Qdrant, Milvus, OpenSearch, Elasticsearch, FAISS.
Strong Python. Code quality. Hands-on experience designing evaluation frameworks
for ranking systems. NDCG, MRR, MAP, offline-to-online correlation, A/B test.
LLM fine-tuning LoRA QLoRA PEFT. Learning-to-rank XGBoost neural.
HR-tech recruiting tech marketplace products. Distributed systems large-scale
inference optimization. Open-source contributions AI ML.
Deep technical depth modern ML systems embeddings retrieval ranking LLMs fine-tuning.
Scrappy product-engineering attitude. Ship working ranker. Real users.
"""

# ============================================================================
# SKILL TAXONOMY — Grouped by priority tier
# ============================================================================

# Tier 1: MUST-HAVE skills (from JD "Things you absolutely need")
TIER1_SKILLS = {
    # Embeddings & Retrieval
    "sentence-transformers", "sentence transformers", "embeddings", "embedding",
    "bge", "e5", "openai embeddings", "text embeddings",
    "semantic search", "dense retrieval", "neural retrieval",
    "vector search", "similarity search", "cosine similarity",
    "information retrieval", "retrieval systems",

    # Vector Databases
    "pinecone", "weaviate", "qdrant", "milvus", "faiss",
    "opensearch", "elasticsearch", "elastic search",
    "vector database", "vector db", "annoy", "scann",
    "chromadb", "chroma",

    # Core ML/AI
    "machine learning", "deep learning", "neural networks",
    "nlp", "natural language processing", "transformers",
    "bert", "gpt", "llm", "large language models",
    "ranking", "ranking systems", "learning to rank",
    "recommendation systems", "recommender systems",

    # Python & Engineering
    "python", "pytorch", "tensorflow", "keras",
    "scikit-learn", "sklearn", "numpy", "pandas",
    "huggingface", "hugging face",

    # Evaluation
    "ndcg", "mrr", "map", "precision", "recall", "f1",
    "a/b testing", "ab testing", "evaluation", "benchmarking",
    "mlops", "ml ops",
}

# Tier 2: NICE-TO-HAVE skills (from JD "Things we'd like you to have")
TIER2_SKILLS = {
    # LLM Fine-tuning
    "fine-tuning", "fine tuning", "finetuning",
    "lora", "qlora", "peft", "rlhf", "dpo",
    "instruction tuning", "prompt engineering",
    "langchain", "llamaindex",

    # Learning to Rank
    "xgboost", "lightgbm", "catboost", "gradient boosting",
    "learning-to-rank", "learning to rank", "ltr",
    "lambdamart", "lambdarank",

    # Infrastructure
    "docker", "kubernetes", "k8s", "aws", "gcp", "azure",
    "sagemaker", "vertex ai", "mlflow", "wandb", "weights & biases",
    "ray", "dask", "spark", "pyspark",
    "airflow", "dagster", "prefect",
    "ci/cd", "github actions", "jenkins",
    "redis", "kafka", "rabbitmq",
    "postgresql", "mongodb", "sql",

    # Distributed Systems
    "distributed systems", "microservices", "api design",
    "rest api", "grpc", "graphql",
    "scaling", "load balancing", "caching",
    "model serving", "triton", "tensorrt", "onnx",
    "vllm", "tgi", "inference optimization",

    # HR-tech (domain bonus)
    "hr tech", "hr-tech", "recruiting", "recruitment",
    "talent acquisition", "ats", "applicant tracking",
    "hiring", "job matching", "candidate matching",
    "resume parsing", "resume screening",
}

# Tier 3: GENERAL ENGINEERING skills (minor positive signal)
TIER3_SKILLS = {
    "git", "github", "linux", "bash", "shell",
    "java", "go", "golang", "rust", "c++", "cpp",
    "javascript", "typescript", "react", "node.js",
    "flask", "fastapi", "django",
    "data analysis", "data science", "statistics",
    "data engineering", "etl", "data pipeline",
    "agile", "scrum", "jira",
    "communication", "leadership", "mentoring",
}

# ============================================================================
# TITLE MATCHING — How well does a candidate's title match the role?
# ============================================================================

# Perfect title matches (score = 1.0)
TITLE_EXACT = {
    "ai engineer", "ml engineer", "machine learning engineer",
    "senior ai engineer", "senior ml engineer",
    "senior machine learning engineer", "staff ai engineer",
    "staff ml engineer", "lead ai engineer", "lead ml engineer",
    "principal ai engineer", "principal ml engineer",
    "ai architect", "ml architect",
}

# Strong title matches (score = 0.85)
TITLE_STRONG = {
    "data scientist", "senior data scientist", "lead data scientist",
    "nlp engineer", "senior nlp engineer", "search engineer",
    "applied scientist", "research engineer", "applied ml engineer",
    "ranking engineer", "relevance engineer", "retrieval engineer",
    "recommendation engineer", "personalization engineer",
    "mlops engineer", "ml platform engineer",
}

# Moderate title matches (score = 0.6)
TITLE_MODERATE = {
    "software engineer", "senior software engineer", "backend engineer",
    "senior backend engineer", "full stack engineer", "data engineer",
    "senior data engineer", "analytics engineer", "platform engineer",
    "infrastructure engineer", "devops engineer", "sre",
}

# Weak title matches (score = 0.3)
TITLE_WEAK = {
    "junior ml engineer", "junior data scientist", "intern",
    "ml intern", "data analyst", "business analyst",
    "project manager", "product manager", "tech lead",
    "engineering manager", "cto", "vp engineering",
}

# ============================================================================
# SCORING WEIGHTS — Final composite formula
# ============================================================================

WEIGHTS = {
    "skill_score":     0.35,  # How well skills match JD requirements
    "career_score":    0.30,  # Title match + experience + production keywords
    "text_score":      0.10,  # TF-IDF similarity of summary/descriptions to JD
    "behavioral_score": 0.25, # Redrob signals (response rate, github, etc.)
}

# Behavioral signal weights (within the behavioral_score component)
SIGNAL_WEIGHTS = {
    "recruiter_response_rate":    0.20,
    "interview_completion_rate":  0.15,
    "github_activity_score":      0.15,
    "profile_completeness_score": 0.08,
    "open_to_work_flag":          0.10,
    "last_active_recency":        0.08,
    "offer_acceptance_rate":      0.05,
    "notice_period":              0.04,
    "willing_to_relocate":        0.05,
    "verified_signals":           0.05,
    "saved_by_recruiters":        0.03,
    "connection_count":           0.02,
}

# ============================================================================
# PRODUCTION KEYWORDS — Signals that candidate has shipped real ML systems
# ============================================================================

PRODUCTION_KEYWORDS = [
    "production", "deployed", "deploy", "deployment", "shipped", "ship",
    "live", "real-time", "real time", "at scale", "scale",
    "serving", "inference", "latency", "throughput",
    "a/b test", "ab test", "experiment", "metrics",
    "monitoring", "alerting", "observability",
    "pipeline", "data pipeline", "ml pipeline",
    "etl", "batch processing", "streaming",
    "api", "endpoint", "microservice",
    "users", "customers", "traffic",
    "million", "billion", "terabyte", "petabyte",
]

# Keywords that suggest RESEARCH ONLY (negative signal per JD)
RESEARCH_ONLY_KEYWORDS = [
    "academic", "thesis", "dissertation", "publication",
    "paper", "journal", "conference", "arxiv",
    "theoretical", "proof of concept", "poc only",
]

# ============================================================================
# HONEYPOT DETECTION THRESHOLDS
# ============================================================================

HONEYPOT_THRESHOLDS = {
    "max_expert_skills_with_zero_duration": 3,
    "max_years_at_single_company": 15,
    "min_endorsements_for_expert": 1,
    "max_skills_count": 35,
    "impossible_experience_ratio": 1.5,  # claimed months > possible months
}
