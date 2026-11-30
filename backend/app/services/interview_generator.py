import json
import logging
from typing import List, Dict, Any, Optional
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

# Curated high-yield question bank for smart offline fallback or dynamic generation
QUESTION_BANK: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "technical": {
        "entry": [
            {
                "question": "Can you explain the difference between synchronous and asynchronous programming, and how you have used async in your projects?",
                "category": "Core Fundamentals",
                "difficulty": "entry",
                "expected_keywords": ["event loop", "non-blocking", "async/await", "concurrency", "promise", "callback"],
                "tips": "Mention real-world examples such as handling API calls or database operations without freezing the main thread."
            },
            {
                "question": "What are RESTful APIs, and what are the key differences between GET, POST, PUT, and DELETE methods?",
                "category": "Web APIs",
                "difficulty": "entry",
                "expected_keywords": ["http verbs", "idempotent", "stateless", "status codes", "request body"],
                "tips": "Explain idempotency and state clearly which methods are idempotent."
            },
            {
                "question": "Explain how indexing works in relational databases and when you should or shouldn't add an index.",
                "category": "Databases",
                "difficulty": "entry",
                "expected_keywords": ["b-tree", "lookup time", "read performance", "write overhead", "primary key"],
                "tips": "Discuss the trade-off between faster read queries and slower write operations."
            },
            {
                "question": "How does Git handle branch merging, and what is the difference between git merge and git rebase?",
                "category": "DevOps & Version Control",
                "difficulty": "entry",
                "expected_keywords": ["commit history", "fast-forward", "merge commit", "linear history", "conflict"],
                "tips": "Highlight team workflow conventions when choosing between merge and rebase."
            }
        ],
        "mid": [
            {
                "question": "Describe how you design a scalable relational database schema for high-throughput transactional applications.",
                "category": "System Design & Databases",
                "difficulty": "mid",
                "expected_keywords": ["normalization", "indexing", "foreign keys", "connection pooling", "sharding", "acid"],
                "tips": "Address indexing strategy, connection pooling, and appropriate normalization levels."
            },
            {
                "question": "How do you manage application state and optimize rendering performance in modern Single Page Applications (e.g. React)?",
                "category": "Frontend Architecture",
                "difficulty": "mid",
                "expected_keywords": ["memoization", "virtual dom", "state management", "re-render", "bundle splitting"],
                "tips": "Discuss component re-rendering triggers, hooks like useMemo/useCallback, and state colocation."
            },
            {
                "question": "Explain how you implement secure JWT authentication with refresh tokens and guard against XSS and CSRF attacks.",
                "category": "Security & Architecture",
                "difficulty": "mid",
                "expected_keywords": ["http-only cookies", "token expiry", "refresh token rotation", "cors", "csrf token"],
                "tips": "Discuss storage trade-offs between localStorage and httpOnly secure cookies."
            },
            {
                "question": "Walk us through how you would diagnose and resolve a severe performance bottleneck or memory leak in a backend service.",
                "category": "Performance & Debugging",
                "difficulty": "mid",
                "expected_keywords": ["profiling", "logs", "metrics", "flamegraph", "heap dump", "garbage collection"],
                "tips": "Structure your answer: identify, measure/profile, isolate root cause, test fix, and monitor."
            }
        ],
        "senior": [
            {
                "question": "How would you design a distributed cache invalidation strategy for a microservice architecture processing millions of requests per minute?",
                "category": "Distributed Systems",
                "difficulty": "senior",
                "expected_keywords": ["cache stampede", "write-through", "ttl", "event-driven", "redis", "consistency model"],
                "tips": "Discuss eventual consistency, race conditions, cache warming, and thundering herd mitigations."
            },
            {
                "question": "Discuss your approach to CI/CD pipeline design, zero-downtime deployments, and automated rollback strategies in cloud environments.",
                "category": "Cloud & DevOps",
                "difficulty": "senior",
                "expected_keywords": ["blue-green", "canary", "health check", "automated rollback", "docker", "kubernetes"],
                "tips": "Detail canary analysis metrics, database migration backwards compatibility, and orchestration."
            },
            {
                "question": "How do you enforce architectural consistency, test coverage, and security compliance across multiple autonomous engineering squads?",
                "category": "Engineering Leadership",
                "difficulty": "senior",
                "expected_keywords": ["design patterns", "static analysis", "architecture decision records", "rfc process", "slas"],
                "tips": "Focus on ADRs (Architecture Decision Records), linting/SAST automation, and collaborative RFCs."
            }
        ],
        "lead": [
            {
                "question": "How do you make technology adoption trade-offs between proven legacy infrastructure and modern paradigms when architecting multi-year platforms?",
                "category": "Strategic Architecture",
                "difficulty": "lead",
                "expected_keywords": ["total cost of ownership", "developer velocity", "vendor lock-in", "scalability", "maintenance"],
                "tips": "Weigh maintenance overhead, hiring talent pool, migration risk, and business value delivery."
            },
            {
                "question": "Describe an instance where you resolved conflicting technical visions among senior staff members or business stakeholders.",
                "category": "Technical Governance",
                "difficulty": "lead",
                "expected_keywords": ["consensus", "objective criteria", "benchmarking", "stakeholder alignment", "risk mitigation"],
                "tips": "Emphasize data-backed prototyping, benchmark matrices, and alignment to business KPIs."
            }
        ]
    },
    "behavioral": {
        "all": [
            {
                "question": "Tell me about a challenging technical project you delivered. What obstacles did you encounter, and how did you navigate them?",
                "category": "Problem Solving & Delivery",
                "difficulty": "all",
                "expected_keywords": ["star method", "challenge", "ownership", "resolution", "impact"],
                "tips": "Structure using the STAR framework: Situation, Task, Action, Result."
            },
            {
                "question": "Describe a scenario where you had a strong disagreement with a colleague or product manager regarding technical priorities or deadlines. How did you handle it?",
                "category": "Collaboration & Conflict",
                "difficulty": "all",
                "expected_keywords": ["empathy", "communication", "compromise", "data-driven", "alignment"],
                "tips": "Focus on constructive conflict resolution and keeping the customer/project goal primary."
            },
            {
                "question": "Can you share an experience where a production deployment or deliverable failed? What went wrong and what post-mortem actions did you lead?",
                "category": "Accountability & Resilience",
                "difficulty": "all",
                "expected_keywords": ["incident response", "blameless post-mortem", "root cause", "prevention", "learning"],
                "tips": "Show personal accountability, calmness under pressure, and systemic preventive measures."
            }
        ]
    },
    "hr": {
        "all": [
            {
                "question": "What motivated you to apply for this role, and how does this position align with your short-term and long-term career aspirations?",
                "category": "Motivation & Alignment",
                "difficulty": "all",
                "expected_keywords": ["career growth", "company mission", "skill contribution", "long term goals"],
                "tips": "Tie your specific technical skills and ambitions directly to company challenges."
            },
            {
                "question": "How do you manage your time and prioritize when faced with multiple competing high-priority deadlines?",
                "category": "Time Management",
                "difficulty": "all",
                "expected_keywords": ["prioritization", "communication", "time blocking", "eisenhower matrix", "delegation"],
                "tips": "Explain concrete prioritization frameworks and proactive stakeholder communication."
            },
            {
                "question": "What kind of work environment and team culture brings out your best performance and creativity?",
                "category": "Culture & Values",
                "difficulty": "all",
                "expected_keywords": ["collaboration", "transparency", "autonomy", "continuous learning", "feedback"],
                "tips": "Highlight appreciation for psychological safety, feedback loops, and shared goals."
            }
        ]
    },
    "aptitude": {
        "all": [
            {
                "question": "If a server cluster's capacity scales linearly with nodes, but network overhead increases quadratically O(N^2), at what point does adding more nodes degrade net throughput?",
                "category": "Quantitative & Logical Reasoning",
                "difficulty": "all",
                "expected_keywords": ["vertex/edge", "graph complexity", "diminishing returns", "bottleneck", "mathematical model"],
                "tips": "Model the net throughput formula T(N) = a*N - b*N^2 and differentiate with respect to N."
            },
            {
                "question": "A service has 99.9% availability per month. What is the maximum acceptable downtime in minutes, and how do you calculate composite SLA across three interdependent services?",
                "category": "Analytical & Reliability Estimation",
                "difficulty": "all",
                "expected_keywords": ["three nines", "43.2 minutes", "multiplication rule", "cascading availability", "composite sla"],
                "tips": "Show the math: 30 days * 24h * 60m = 43,200 min * 0.001 = 43.2 min. Interdependent SLAs multiply."
            },
            {
                "question": "How would you estimate the storage and bandwidth requirements for an image sharing platform handling 50 million daily active uploads?",
                "category": "Estimation & Fermi Problem",
                "difficulty": "all",
                "expected_keywords": ["fermi estimation", "compression", "throughput per second", "peak vs average", "storage tiering"],
                "tips": "State realistic assumptions (e.g., 2MB compressed per image, 3 replicas, peak multiplier 2x-3x)."
            }
        ]
    }
}

SKILL_SPECIFIC_QUESTIONS: Dict[str, List[Dict[str, Any]]] = {
    "python": [
        {
            "question": "How does Python's Global Interpreter Lock (GIL) affect multithreaded CPU-bound tasks versus I/O-bound tasks, and how do you achieve true parallelism in Python?",
            "category": "Python Deep Dive",
            "expected_keywords": ["gil", "multiprocessing", "asyncio", "cpu-bound", "i/o-bound", "concurrency"],
            "tips": "Differentiate between threading for I/O vs multiprocessing / subinterpreters for CPU workloads."
        },
        {
            "question": "Can you explain how Python generators and memory iterators work, and how yield helps manage memory with massive datasets?",
            "category": "Python Internals",
            "expected_keywords": ["yield", "iterator protocol", "lazy evaluation", "memory efficiency", "generator expression"],
            "tips": "Explain generator state suspension and the lazy evaluation pipeline."
        }
    ],
    "fastapi": [
        {
            "question": "What mechanisms does FastAPI utilize under the hood (e.g. Pydantic, Starlette) to achieve high performance and automatic OpenAPI generation?",
            "category": "FastAPI Architecture",
            "expected_keywords": ["starlette", "pydantic", "type hints", "dependency injection", "async def"],
            "tips": "Mention async event loop execution, serialization speeds, and dependency injection graph."
        }
    ],
    "react": [
        {
            "question": "Explain React's reconciliation algorithm (Fiber) and how state updates trigger virtual DOM diffing and component lifecycle effects.",
            "category": "React Internals",
            "expected_keywords": ["reconciliation", "fiber architecture", "virtual dom", "diffing", "useeffect", "batching"],
            "tips": "Walk through how concurrent features schedule and pause rendering priorities."
        }
    ],
    "docker": [
        {
            "question": "How do Docker multi-stage builds work, and what security and image-size benefits do they deliver in production deployments?",
            "category": "Docker & Containers",
            "expected_keywords": ["multi-stage", "attack surface", "layer caching", "minimal base image", "alpine/distroless"],
            "tips": "Explain leaving build tools, compilers, and dev dependencies out of the final runtime image."
        }
    ],
    "postgresql": [
        {
            "question": "Explain the difference between clustered and non-clustered indexing, and how PostgreSQL's MVCC (Multi-Version Concurrency Control) prevents dirty reads.",
            "category": "PostgreSQL Architecture",
            "expected_keywords": ["mvcc", "isolation levels", "vacuuming", "write amplification", "transaction id"],
            "tips": "Discuss snapshot isolation, dead tuples, and the role of VACUUM."
        }
    ],
    "machine learning": [
        {
            "question": "How do you detect and mitigate data leakage and overfitting when training machine learning models on tabular or sequential data?",
            "category": "Machine Learning",
            "expected_keywords": ["cross-validation", "train/test split", "feature engineering", "regularization", "data leakage"],
            "tips": "Emphasize fitting transformers strictly on training folds and using temporal splits for time-series."
        }
    ]
}

def generate_questions_with_gemini(
    interview_type: str,
    difficulty: str,
    domain: str,
    skills: Optional[List[str]] = None,
    candidate_summary: Optional[str] = None,
    num_questions: int = 5,
) -> Optional[List[Dict[str, Any]]]:
    """
    Generate tailored interview questions using the Google Gemini REST API.
    Returns None if GEMINI_API_KEY is not configured or if the API call fails.
    """
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        return None

    skills_str = ", ".join(skills) if skills else "General Software Engineering"
    summary_str = candidate_summary or "Not provided"

    prompt = (
        f"You are an expert technical interviewer. Generate exactly {num_questions} "
        f"interview questions for a '{interview_type}' interview at '{difficulty}' difficulty "
        f"in the domain '{domain}'.\n"
        f"Candidate skills: {skills_str}\n"
        f"Candidate summary: {summary_str}\n\n"
        "Return a JSON array of objects, where each object has:\n"
        '- "question": string (the interview question)\n'
        '- "category": string (short topic category)\n'
        '- "difficulty": string\n'
        '- "expected_keywords": array of 4-6 short lowercase strings\n'
        '- "tips": string (brief guidance for the candidate)\n'
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.7,
        },
    }

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        parsed = json.loads(raw_text)
        if not isinstance(parsed, list) or not parsed:
            return None

        results: List[Dict[str, Any]] = []
        for idx, item in enumerate(parsed[:num_questions], start=1):
            if not isinstance(item, dict) or "question" not in item:
                continue
            results.append({
                "id": idx,
                "question": item["question"],
                "category": item.get("category", interview_type.title()),
                "difficulty": item.get("difficulty", difficulty),
                "expected_keywords": item.get("expected_keywords", []),
                "tips": item.get("tips", ""),
                "source": f"Gemini AI ({settings.GEMINI_MODEL})",
                "time_limit_seconds": 120,
            })
        return results if results else None
    except Exception as exc:
        logger.warning("Gemini question generation failed, falling back to bank: %s", exc)
        return None


def generate_interview_questions(
    interview_type: str = "technical",
    difficulty: str = "mid",
    domain: str = "Software Engineering",
    skills: Optional[List[str]] = None,
    candidate_summary: Optional[str] = None,
    num_questions: int = 5
) -> List[Dict[str, Any]]:
    """
    Intelligently generates targeted interview questions matching interview type,
    difficulty level, domain, and candidate's extracted skills from resume.
    Uses Google Gemini API when GEMINI_API_KEY is configured, with curated bank fallback.
    """
    gemini_questions = generate_questions_with_gemini(
        interview_type=interview_type,
        difficulty=difficulty,
        domain=domain,
        skills=skills,
        candidate_summary=candidate_summary,
        num_questions=num_questions,
    )
    if gemini_questions:
        return gemini_questions

    selected_questions: List[Dict[str, Any]] = []
    seen_questions = set()

    # 1. First: If candidate skills are provided, insert skill-tailored technical questions
    if skills and interview_type in ["technical", "comprehensive"]:
        cleaned_skills = [s.strip().lower() for s in skills if isinstance(s, str)]
        for skill_key, questions_pool in SKILL_SPECIFIC_QUESTIONS.items():
            if any(skill_key in s for s in cleaned_skills):
                for q in questions_pool:
                    if q["question"] not in seen_questions:
                        q_copy = dict(q)
                        q_copy["source"] = f"Tailored from Resume Skill ({skill_key.title()})"
                        q_copy["difficulty"] = difficulty
                        selected_questions.append(q_copy)
                        seen_questions.add(q["question"])
                        if len(selected_questions) >= 2:
                            break
            if len(selected_questions) >= 2:
                break

    # 2. Add domain/type specific questions from bank
    type_key = interview_type.lower()
    if type_key == "comprehensive":
        # Pull 2 technical, 1 behavioral, 1 hr, 1 aptitude
        sub_types = [("technical", difficulty), ("behavioral", "all"), ("hr", "all"), ("aptitude", "all")]
        for st, diff in sub_types:
            pool = QUESTION_BANK.get(st, {}).get(diff, [])
            for item in pool:
                if item["question"] not in seen_questions:
                    q_copy = dict(item)
                    q_copy["source"] = f"{st.title()} Assessment Bank"
                    selected_questions.append(q_copy)
                    seen_questions.add(item["question"])
                    break
    else:
        bank_pool = QUESTION_BANK.get(type_key, {})
        questions_pool = bank_pool.get(difficulty.lower()) or bank_pool.get("all") or []
        for item in questions_pool:
            if item["question"] not in seen_questions:
                q_copy = dict(item)
                q_copy["source"] = f"{type_key.title()} Assessment Bank"
                selected_questions.append(q_copy)
                seen_questions.add(item["question"])

    # 3. If still under requested count, supplement with general high quality questions
    if len(selected_questions) < num_questions:
        fallback_types = ["technical", "behavioral", "hr", "aptitude"]
        for ft in fallback_types:
            for d in [difficulty, "all", "mid", "entry"]:
                pool = QUESTION_BANK.get(ft, {}).get(d, [])
                for item in pool:
                    if item["question"] not in seen_questions:
                        q_copy = dict(item)
                        q_copy["source"] = f"{ft.title()} Assessment Bank"
                        selected_questions.append(q_copy)
                        seen_questions.add(item["question"])
                        if len(selected_questions) >= num_questions:
                            break
                if len(selected_questions) >= num_questions:
                    break
            if len(selected_questions) >= num_questions:
                break

    # Assign sequential question IDs and time allocation
    result = []
    for idx, q in enumerate(selected_questions[:num_questions], start=1):
        q["id"] = idx
        q["time_limit_seconds"] = 120  # 2 minutes per question
        result.append(q)

    return result
