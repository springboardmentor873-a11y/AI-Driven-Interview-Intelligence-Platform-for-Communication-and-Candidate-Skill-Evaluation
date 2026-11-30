import os
import re
import json
import uuid
import random
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger("smarthire_ai.interview_generator")

# ---------------------------------------------------------------------------
# Dynamic Technical Knowledge Base by Domain
# ---------------------------------------------------------------------------
TECH_DOMAIN_KNOWLEDGE: Dict[str, Dict[str, Any]] = {
    "python": {
        "concepts": ["GIL & Concurrency", "Asyncio / Async-Await", "Memory Profiling & Generators", "Metaclasses & Decorators"],
        "easy": "Can you explain the difference between a list and a tuple in Python, and how memory allocation differs between them?",
        "medium": "In Python, how does the Global Interpreter Lock (GIL) impact multithreaded CPU-bound tasks versus I/O-bound tasks, and how do you achieve true parallelism?",
        "senior": "Walk me through how you would architect a high-throughput async data pipeline in Python (e.g. with Asyncio or Celery), detailing how you prevent event loop blocking and manage memory leaks.",
        "rubric": ["Explains GIL behavior and CPython memory management", "Differentiates multiprocessing vs multithreading vs asyncio", "Addresses backpressure and resource cleanup"]
    },
    "fastapi": {
        "concepts": ["Pydantic Validation", "Dependency Injection", "Async Endpoints", "SQLAlchemy Async Sessions"],
        "easy": "How does FastAPI leverage Python type hints and Pydantic for request validation and OpenAPI documentation?",
        "medium": "How do you structure database session lifecycles using FastAPI's dependency injection system (`Depends`) to prevent connection leaks during concurrent spikes?",
        "senior": "Describe your strategy for scaling a FastAPI microservice handling 10,000 requests/sec. How do you tune Uvicorn worker counts, handle async connection pooling, and implement circuit breakers?",
        "rubric": ["Details `Depends` generator cleanup semantics", "Analyzes async connection pool sizing (e.g. asyncpg/SQLAlchemy)", "Discusses background tasks and offloading CPU work"]
    },
    "react": {
        "concepts": ["Reconciliation & Virtual DOM", "Hooks & State Management", "Server Components", "Performance Profiling"],
        "easy": "What are the rules of React Hooks, and why shouldn't hooks be called conditionally or inside loops?",
        "medium": "How do you prevent unnecessary re-renders in a complex React application? When would you reach for `useMemo`, `useCallback`, or state colocation?",
        "senior": "How would you design a scalable micro-frontend architecture with React that supports independent deployments, shared UI design system tokens, and zero layout shift?",
        "rubric": ["Articulates fiber tree reconciliation & memoization", "Discusses state hoisting and context re-render trade-offs", "Explains module federation or isolated component bundles"]
    },
    "typescript": {
        "concepts": ["Generics & Type Narrowing", "Discriminated Unions", "Mapped Types", "Compiler Optimizations"],
        "easy": "What is the key difference between an `interface` and a `type` alias in TypeScript, and when do you choose one over the other?",
        "medium": "How do discriminated unions and exhaustiveness checking with `never` help guarantee runtime type safety when handling API response variants?",
        "senior": "Describe how you would author advanced conditional and template literal mapped types in TypeScript to enforce strict API contracts across full-stack repositories.",
        "rubric": ["Demonstrates understanding of structural subtyping", "Explains runtime vs compile-time guarantees", "Shows mastery over conditional types and type guards"]
    },
    "docker": {
        "concepts": ["Multi-stage Builds", "Container Networking", "Layer Caching", "Security & Non-root Users"],
        "easy": "What is the difference between a Docker image and a container, and why are multi-stage builds recommended?",
        "medium": "How do you optimize Docker image layer caching in CI/CD pipelines to achieve sub-minute build times for large applications?",
        "senior": "How do you configure secure, rootless Docker containers with cgroup resource limits and health checks to ensure predictable failover under noisy neighbor conditions?",
        "rubric": ["Explains layer caching order and invalidation rules", "Details non-root user execution and security context", "Discusses multi-stage artifact extraction and distroless images"]
    },
    "postgresql": {
        "concepts": ["Index Strategies (B-Tree vs GIN)", "ACID Transactions & Isolation Levels", "Query Optimization (EXPLAIN ANALYZE)", "Connection Pooling"],
        "easy": "What is the purpose of an index in PostgreSQL, and what are the trade-offs of adding too many indexes to a table?",
        "medium": "When troubleshooting a slow query in PostgreSQL, how do you interpret `EXPLAIN (ANALYZE, BUFFERS)` output to identify index scans vs sequential scans and lock contention?",
        "senior": "How would you design zero-downtime database schema migrations for tables with over 50 million rows, taking lock escalation and index creation into account?",
        "rubric": ["Analyzes table bloat and `CREATE INDEX CONCURRENTLY`", "Understands transaction isolation levels (Read Committed vs Serializable)", "Addresses connection poolers like PgBouncer"]
    },
    "aws": {
        "concepts": ["IAM Least Privilege", "VPC & Subnet Architecture", "Serverless vs ECS/EKS", "Cost & Resiliency"],
        "easy": "Can you explain the difference between a Public and Private subnet in an AWS VPC, and how private instances access the internet?",
        "medium": "How do you design a high-availability architecture across multiple Availability Zones in AWS with automated failover for stateful and stateless services?",
        "senior": "Walk me through how you implement least-privilege IAM policies, AWS KMS encryption-at-rest, and automated disaster recovery with multi-region active-passive replication.",
        "rubric": ["Details NAT Gateway vs Internet Gateway routing", "Understands multi-AZ deployment with ALB and Auto Scaling Groups", "Addresses KMS key policies and automated snapshot replication"]
    },
    "kubernetes": {
        "concepts": ["Pod Lifecycle & Probes", "Deployments vs StatefulSets", "Ingress & Service Meshes", "Resource Limits & HPA"],
        "easy": "What is the difference between a Liveness probe and a Readiness probe in Kubernetes?",
        "medium": "How does Kubernetes Horizontal Pod Autoscaler (HPA) determine when to scale workloads, and how do you prevent flapping during sudden traffic spikes?",
        "senior": "How would you design a multi-tenant Kubernetes cluster with strict NetworkPolicies, resource quotas, and GitOps automated deployments using ArgoCD or Flux?",
        "rubric": ["Differentiates liveness vs readiness failure handling", "Understands metrics-server, target utilization, and cooldown periods", "Addresses RBAC, PodSecurityStandards, and NetworkPolicy egress/ingress"]
    }
}

# ---------------------------------------------------------------------------
# Behavioral (STAR) Scenarios Bank
# ---------------------------------------------------------------------------
BEHAVIORAL_SCENARIOS = [
    {
        "topic": "Critical Outage Resolution",
        "related_skill": "Incident Response & Production Debugging",
        "question": "Tell me about a time when a critical production bug or system outage occurred. How did you diagnose the issue, coordinate with the team, and what preventive safeguards did you put in place?",
        "rubric": [
            "Situation: Clearly outlines the incident impact and severity.",
            "Task: Identifies candidate's exact responsibility during the triage.",
            "Action: Explains systematic root-cause diagnosis without panicking.",
            "Result: Quantifies resolution time (MTTR) and post-mortem safeguards."
        ]
    },
    {
        "topic": "Technical Disagreement & Consensus",
        "related_skill": "Technical Leadership & Communication",
        "question": "Describe a scenario where you strongly disagreed with a peer or senior engineer regarding a technical design or architectural choice. How did you evaluate both approaches and reach consensus?",
        "rubric": [
            "Situation: Contextualizes the architectural trade-off and opposing view.",
            "Task: Demonstrates intellectual humility and objective evaluation.",
            "Action: Utilizes data, benchmarks, or proof-of-concept prototypes.",
            "Result: Reached alignment that served project goals without lingering friction."
        ]
    },
    {
        "topic": "High-Pressure Deadline & Scope Negotiation",
        "related_skill": "Prioritization & Stakeholder Management",
        "question": "Can you share an experience where you had to deliver a high-stakes project under an aggressive timeline? How did you prioritize features, manage technical debt, and communicate trade-offs?",
        "rubric": [
            "Situation: Explains the timeline constraint and business stakes.",
            "Task: Owned scope breakdown and sprint commitments.",
            "Action: Negotiated MVP requirements and transparently communicated risks.",
            "Result: Delivered core functionality on time with a plan to pay down tech debt."
        ]
    },
    {
        "topic": "Mentorship & Uplifting Team Quality",
        "related_skill": "Mentorship & Code Quality",
        "question": "Tell me about a time you mentored a junior engineer or championed a code quality/testing standard across your team. What steps did you take and what was the long-term impact?",
        "rubric": [
            "Situation: Identifies the knowledge gap or process deficiency.",
            "Task: Took proactive initiative to improve team capability.",
            "Action: Conducted constructive code reviews, pairing, or documentation.",
            "Result: Measurable lift in junior autonomy or reduced test cycle times."
        ]
    },
    {
        "topic": "Handling Ambiguity",
        "related_skill": "Product Thinking & Problem Solving",
        "question": "Give an example of a project where requirements were vague or rapidly changing. How did you bring clarity to the problem and deliver a working solution?",
        "rubric": [
            "Situation: Outlines the ambiguous business objective.",
            "Task: Structured the problem into iterative deliverables.",
            "Action: Engaged product managers and stakeholders with rapid feedback loops.",
            "Result: Validated assumptions early and delivered a successful outcome."
        ]
    }
]

# ---------------------------------------------------------------------------
# HR & Situational Questions Bank
# ---------------------------------------------------------------------------
HR_SCENARIOS = [
    {
        "topic": "Career Motivations & Alignment",
        "related_skill": "Career Growth & Culture Fit",
        "question": "What specifically excites you about transitioning into this role, and how does this position align with your 2-to-3-year professional trajectory?",
        "rubric": [
            "Demonstrates authentic passion for the company's domain and mission.",
            "Articulates clear, realistic learning and contribution objectives.",
            "Connects past experiences with future growth milestones."
        ]
    },
    {
        "topic": "Working in Distributed / Cross-Functional Environments",
        "related_skill": "Asynchronous Collaboration & Communication",
        "question": "How do you manage your focus, documentation, and communication when working in cross-functional, distributed, or remote engineering teams?",
        "rubric": [
            "Emphasizes clear asynchronous documentation (RFCs, Jira, Slack).",
            "Demonstrates proactive communication and time management.",
            "Fosters inclusivity across different time zones and disciplines."
        ]
    },
    {
        "topic": "Feedback Reception & Continuous Learning",
        "related_skill": "Growth Mindset & Receptiveness",
        "question": "Can you describe a piece of constructive feedback you received from a manager or peer that was difficult to hear? How did you respond and adapt your work?",
        "rubric": [
            "Shows self-awareness and absence of defensiveness.",
            "Outlines specific actions taken to incorporate the feedback.",
            "Demonstrates tangible positive behavioral or output change."
        ]
    },
    {
        "topic": "Navigating Fast-Paced Organizational Change",
        "related_skill": "Adaptability & Resilience",
        "question": "When company or product priorities shift abruptly mid-quarter, how do you handle reprioritizing your backlog while keeping your motivation high?",
        "rubric": [
            "Understands business reality driving strategic pivots.",
            "Shows agility in context-switching without dropping quality.",
            "Focuses on delivering maximum customer impact in the new direction."
        ]
    }
]


class AIInterviewGeneratorService:
    """
    Core AI Interview Generation Engine:
    Blends candidate resume data (extracted skills, projects, experience) with role requirements,
    difficulty levels, and interview tracks to produce personalized, highly relevant interview questions.
    """

    @classmethod
    def generate_interview(
        cls,
        job_role: str,
        required_skills: List[str],
        difficulty: str = "Medium",
        interview_type: str = "mixed",
        number_of_questions: int = 5,
        duration_minutes: int = 30,
        candidate_skills: Optional[List[str]] = None,
        candidate_projects: Optional[List[Dict[str, Any]]] = None,
        candidate_experience_years: float = 0.0,
        candidate_achievements: Optional[List[str]] = None,
        resume_filename: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Generates structured questions and returns:
        (questions_list, ai_provider_name)
        """
        candidate_skills = candidate_skills or []
        candidate_projects = candidate_projects or []
        candidate_achievements = candidate_achievements or []
        required_skills = required_skills or []

        # 1. Check for configured external AI provider (Gemini / OpenAI)
        provider = settings.AI_PROVIDER.lower().strip()
        if provider in ("auto", "gemini") and settings.GEMINI_API_KEY:
            questions, used_provider = cls._try_gemini_generation(
                job_role=job_role,
                required_skills=required_skills,
                difficulty=difficulty,
                interview_type=interview_type,
                number_of_questions=number_of_questions,
                duration_minutes=duration_minutes,
                candidate_skills=candidate_skills,
                candidate_projects=candidate_projects,
                candidate_experience_years=candidate_experience_years,
            )
            if questions:
                return questions, used_provider

        if provider in ("auto", "openai") and settings.OPENAI_API_KEY:
            questions, used_provider = cls._try_openai_generation(
                job_role=job_role,
                required_skills=required_skills,
                difficulty=difficulty,
                interview_type=interview_type,
                number_of_questions=number_of_questions,
                duration_minutes=duration_minutes,
                candidate_skills=candidate_skills,
                candidate_projects=candidate_projects,
                candidate_experience_years=candidate_experience_years,
            )
            if questions:
                return questions, used_provider

        # 2. Execute SmartHire Specialized Heuristic & Domain Engine
        questions = cls._generate_with_smart_engine(
            job_role=job_role,
            required_skills=required_skills,
            difficulty=difficulty,
            interview_type=interview_type,
            number_of_questions=number_of_questions,
            duration_minutes=duration_minutes,
            candidate_skills=candidate_skills,
            candidate_projects=candidate_projects,
            candidate_experience_years=candidate_experience_years,
            candidate_achievements=candidate_achievements,
            resume_filename=resume_filename,
        )
        return questions, "smart_engine"

    @classmethod
    def _generate_with_smart_engine(
        cls,
        job_role: str,
        required_skills: List[str],
        difficulty: str,
        interview_type: str,
        number_of_questions: int,
        duration_minutes: int,
        candidate_skills: List[str],
        candidate_projects: List[Dict[str, Any]],
        candidate_experience_years: float,
        candidate_achievements: List[str],
        resume_filename: Optional[str],
    ) -> List[Dict[str, Any]]:
        """
        Generates deeply personalized questions using the candidate's exact resume attributes,
        targeted job role, and configured interview type.
        """
        all_skills = list(set([s.lower() for s in candidate_skills] + [s.lower() for s in required_skills]))
        normalized_difficulty = cls._normalize_difficulty(difficulty)
        interview_type_norm = interview_type.lower().replace("-", "_").replace(" ", "_")

        # Determine category allocations
        category_plan = cls._plan_categories(interview_type_norm, number_of_questions)

        generated: List[Dict[str, Any]] = []
        used_skills: set = set()

        # Step 1: Technical & Skill-Based Questions
        tech_count = category_plan.get("Technical", 0) + category_plan.get("Skill-Based", 0)
        tech_questions = cls._build_technical_questions(
            tech_count=tech_count,
            all_skills=all_skills,
            candidate_skills=candidate_skills,
            candidate_projects=candidate_projects,
            job_role=job_role,
            difficulty=normalized_difficulty,
            experience_years=candidate_experience_years,
        )
        generated.extend(tech_questions)

        # Step 2: Behavioral (STAR) Questions
        beh_count = category_plan.get("Behavioral", 0)
        beh_questions = cls._build_behavioral_questions(
            beh_count=beh_count,
            job_role=job_role,
            candidate_projects=candidate_projects,
            achievements=candidate_achievements,
            difficulty=normalized_difficulty,
        )
        generated.extend(beh_questions)

        # Step 3: HR & Situational Questions
        hr_count = category_plan.get("HR", 0)
        hr_questions = cls._build_hr_questions(
            hr_count=hr_count,
            job_role=job_role,
            difficulty=normalized_difficulty,
        )
        generated.extend(hr_questions)

        # Ensure exact count (trim or supplement with situational engineering questions)
        if len(generated) > number_of_questions:
            generated = generated[:number_of_questions]
        while len(generated) < number_of_questions:
            idx = len(generated) + 1
            generated.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": f"As a {job_role}, how do you evaluate technology choices when introducing a new tool or framework to an existing codebase?",
                "category": "Technical",
                "difficulty": normalized_difficulty,
                "related_skill": "Software Architecture",
                "expected_answer_points": [
                    "Considers team learning curve and ecosystem maturity.",
                    "Evaluates maintainability, community support, and performance benchmarks.",
                    "Discusses prototyping via proof-of-concept before full rollout."
                ],
                "candidate_context_used": "Role alignment check"
            })

        # Shuffle slightly while preserving balanced start
        random.shuffle(generated)
        return generated

    @staticmethod
    def _normalize_difficulty(difficulty: str) -> str:
        d = difficulty.lower()
        if "easy" in d or "entry" in d or "junior" in d:
            return "Entry"
        elif "hard" in d or "senior" in d or "staff" in d:
            return "Senior"
        elif "lead" in d or "principal" in d:
            return "Lead"
        return "Medium"

    @staticmethod
    def _plan_categories(interview_type: str, total: int) -> Dict[str, int]:
        """
        Determines the quota of questions per category based on interview type.
        """
        if interview_type in ("technical", "technical_interview"):
            return {"Technical": total}
        elif interview_type in ("behavioral", "behavioral_interview"):
            return {"Behavioral": total}
        elif interview_type in ("hr", "hr_interview"):
            return {"HR": total}
        elif interview_type in ("skill_based", "skill_based_interview"):
            return {"Skill-Based": total}
        else:
            # Mixed Interview (Default)
            # Allocate roughly: 50% Technical, 35% Behavioral, 15% HR
            tech = max(1, round(total * 0.5))
            beh = max(1, round(total * 0.35))
            hr = max(0, total - tech - beh)
            if (tech + beh + hr) < total:
                tech += (total - (tech + beh + hr))
            return {"Technical": tech, "Behavioral": beh, "HR": hr}

    @classmethod
    def _build_technical_questions(
        cls,
        tech_count: int,
        all_skills: List[str],
        candidate_skills: List[str],
        candidate_projects: List[Dict[str, Any]],
        job_role: str,
        difficulty: str,
        experience_years: float,
    ) -> List[Dict[str, Any]]:
        questions = []
        diff_key = "senior" if difficulty in ("Senior", "Lead") else ("easy" if difficulty == "Entry" else "medium")

        # Find skills matching our specialized knowledge base
        matched_domains = [domain for domain in TECH_DOMAIN_KNOWLEDGE if any(domain in s for s in all_skills)]
        random.shuffle(matched_domains)

        for domain in matched_domains:
            if len(questions) >= tech_count:
                break
            info = TECH_DOMAIN_KNOWLEDGE[domain]
            q_text = info[diff_key]
            
            # Contextual personalization if candidate has explicit experience
            has_resume_skill = any(domain in s.lower() for s in candidate_skills)
            context_str = f"Targeted toward candidate's {domain.capitalize()} experience" if has_resume_skill else f"Required core skill for {job_role}"
            
            # Incorporate project context if available
            if candidate_projects:
                proj_title = candidate_projects[0].get("title", "")
                if proj_title and random.random() > 0.4:
                    q_text = f"In the context of projects like your work on {proj_title}: {q_text}"

            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": "Technical",
                "difficulty": difficulty,
                "related_skill": domain.capitalize(),
                "expected_answer_points": info["rubric"],
                "candidate_context_used": context_str,
            })

        # If more technical questions are needed, generate role-specific architecture questions
        generic_tech_templates = [
            (
                f"How would you design a resilient REST/GraphQL API for {job_role} that handles idempotency, rate limiting, and graceful degradation during database outages?",
                "API Design & Resilience",
                ["Explains idempotent request headers (Idempotency-Key).", "Details token bucket or leaky bucket rate limiting.", "Discusses circuit breaker patterns and read-through caching."]
            ),
            (
                f"When diagnosing an intermittent latency spike in a microservice application, walk me through your end-to-end debugging methodology.",
                "Observability & Troubleshooting",
                ["Uses distributed tracing (OpenTelemetry, Jaeger) to identify bottlenecks.", "Analyzes memory allocation, GC pauses, or connection pool exhaustion.", "Proposes actionable metrics (P95/P99 latency) to alert in the future."]
            ),
            (
                f"How do you approach automated testing (Unit, Integration, E2E) in {job_role} projects to balance rapid feature velocity with zero regressions?",
                "Software Quality & Testing",
                ["Applies the testing pyramid principles.", "Uses test containers or mock services for deterministic integration tests.", "Ensures CI pipeline automates regression suites on pull requests."]
            ),
        ]
        random.shuffle(generic_tech_templates)

        for template_text, skill_name, rubric in generic_tech_templates:
            if len(questions) >= tech_count:
                break
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": template_text,
                "category": "Technical",
                "difficulty": difficulty,
                "related_skill": skill_name,
                "expected_answer_points": rubric,
                "candidate_context_used": f"Role requirements for {job_role}",
            })

        return questions

    @classmethod
    def _build_behavioral_questions(
        cls,
        beh_count: int,
        job_role: str,
        candidate_projects: List[Dict[str, Any]],
        achievements: List[str],
        difficulty: str,
    ) -> List[Dict[str, Any]]:
        questions = []
        pool = list(BEHAVIORAL_SCENARIOS)
        random.shuffle(pool)

        for item in pool:
            if len(questions) >= beh_count:
                break
            q_text = item["question"]
            
            # Personalize with achievements if available
            context_note = "Behavioral STAR evaluation"
            if achievements and len(questions) == 0:
                snippet = achievements[0]
                q_text = f"Your resume highlights that you '{snippet}'. Can you walk me through the background of that accomplishment, detailing the specific actions you took and how you measured success?"
                context_note = "Derived from resume quantifiable achievement"

            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": "Behavioral",
                "difficulty": difficulty,
                "related_skill": item["related_skill"],
                "expected_answer_points": item["rubric"],
                "candidate_context_used": context_note,
            })

        return questions

    @classmethod
    def _build_hr_questions(
        cls,
        hr_count: int,
        job_role: str,
        difficulty: str,
    ) -> List[Dict[str, Any]]:
        questions = []
        pool = list(HR_SCENARIOS)
        random.shuffle(pool)

        for item in pool:
            if len(questions) >= hr_count:
                break
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": item["question"],
                "category": "HR",
                "difficulty": difficulty,
                "related_skill": item["related_skill"],
                "expected_answer_points": item["rubric"],
                "candidate_context_used": f"Cultural alignment for {job_role}",
            })

        return questions

    @classmethod
    def _try_gemini_generation(
        cls,
        job_role: str,
        required_skills: List[str],
        difficulty: str,
        interview_type: str,
        number_of_questions: int,
        duration_minutes: int,
        candidate_skills: List[str],
        candidate_projects: List[Dict[str, Any]],
        candidate_experience_years: float,
    ) -> Tuple[Optional[List[Dict[str, Any]]], str]:
        """
        Attempts generating questions via Google Gemini API if GEMINI_API_KEY is configured.
        """
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            return None, "smart_engine"

        model = settings.AI_MODEL or "gemini-1.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

        prompt = f"""
You are an expert technical interviewer at SmartHire AI.
Generate a structured, personalized mock interview based on the candidate's profile:
- Target Job Role: {job_role}
- Interview Type: {interview_type} (Technical, Behavioral, HR, Skill-based, or Mixed)
- Difficulty Level: {difficulty}
- Expected Duration: {duration_minutes} minutes
- Number of Questions: {number_of_questions}
- Candidate Extracted Skills: {', '.join(candidate_skills[:20])}
- Candidate Experience: {candidate_experience_years} years
- Required Role Skills: {', '.join(required_skills)}

Return ONLY a valid JSON array of question objects without markdown wrapping.
Schema per item:
{{
  "id": "q-1",
  "question_text": "Detailed question...",
  "category": "Technical | Behavioral | HR | System Design",
  "difficulty": "{difficulty}",
  "related_skill": "Skill name",
  "expected_answer_points": ["Point 1", "Point 2", "Point 3"],
  "candidate_context_used": "Brief note on why this question was selected"
}}
"""
        req_body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048}
        }).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=req_body,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                text_content = res_data["candidates"][0]["content"]["parts"][0]["text"]
                # Clean JSON wrapping if present
                clean_json = re.sub(r"^```json\s*", "", text_content.strip(), flags=re.MULTILINE)
                clean_json = re.sub(r"```$", "", clean_json.strip(), flags=re.MULTILINE)
                parsed = json.loads(clean_json)
                if isinstance(parsed, list) and len(parsed) > 0:
                    for i, q in enumerate(parsed):
                        if "id" not in q:
                            q["id"] = f"q-{uuid.uuid4().hex[:8]}"
                    return parsed[:number_of_questions], f"gemini ({model})"
        except Exception as e:
            logger.warning(f"Gemini API generation failed ({e}). Gracefully falling back to SmartHire Engine.")

        return None, "smart_engine"

    @classmethod
    def _try_openai_generation(
        cls,
        job_role: str,
        required_skills: List[str],
        difficulty: str,
        interview_type: str,
        number_of_questions: int,
        duration_minutes: int,
        candidate_skills: List[str],
        candidate_projects: List[Dict[str, Any]],
        candidate_experience_years: float,
    ) -> Tuple[Optional[List[Dict[str, Any]]], str]:
        """
        Attempts generating questions via OpenAI API if OPENAI_API_KEY is configured.
        """
        api_key = settings.OPENAI_API_KEY
        if not api_key:
            return None, "smart_engine"

        model = settings.AI_MODEL or "gpt-4o-mini"
        url = "https://api.openai.com/v1/chat/completions"

        prompt = f"""
You are an expert technical interviewer at SmartHire AI.
Generate a structured, personalized mock interview:
- Target Job Role: {job_role}
- Interview Type: {interview_type}
- Difficulty: {difficulty}
- Total Questions: {number_of_questions}
- Candidate Skills: {', '.join(candidate_skills[:20])}
- Candidate Experience: {candidate_experience_years} years
- Required Skills: {', '.join(required_skills)}

Return ONLY a JSON array with items:
{{
  "id": "q-1",
  "question_text": "...",
  "category": "Technical | Behavioral | HR",
  "difficulty": "{difficulty}",
  "related_skill": "...",
  "expected_answer_points": ["...", "..."],
  "candidate_context_used": "..."
}}
"""
        req_body = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4
        }).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=req_body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                text_content = res_data["choices"][0]["message"]["content"]
                clean_json = re.sub(r"^```json\s*", "", text_content.strip(), flags=re.MULTILINE)
                clean_json = re.sub(r"```$", "", clean_json.strip(), flags=re.MULTILINE)
                parsed = json.loads(clean_json)
                if isinstance(parsed, list) and len(parsed) > 0:
                    for i, q in enumerate(parsed):
                        if "id" not in q:
                            q["id"] = f"q-{uuid.uuid4().hex[:8]}"
                    return parsed[:number_of_questions], f"openai ({model})"
        except Exception as e:
            logger.warning(f"OpenAI API generation failed ({e}). Gracefully falling back to SmartHire Engine.")

        return None, "smart_engine"

