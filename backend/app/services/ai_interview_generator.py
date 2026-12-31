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
    },
    "java": {
        "concepts": ["OOP & Collections", "JVM Memory & GC", "Multithreading & Streams"],
        "easy": "What are the four pillars of Object-Oriented Programming in Java, and how do interfaces differ from abstract classes?",
        "medium": "How does Java's HashMap work internally, and how are hash collisions handled in Java 8 and later?",
        "senior": "How would you tune JVM garbage collection (G1GC vs ZGC) and diagnose memory leaks in a high-throughput Java backend service?",
        "rubric": ["Explains OOP/collections internals clearly", "Understands heap/stack and GC pause trade-offs", "Discusses concurrency and profiling tools"]
    },
    "c++": {
        "concepts": ["Pointers & RAII", "STL Containers", "Smart Pointers & Move Semantics"],
        "easy": "What is the difference between a pointer and a reference in C++, and when should you use each?",
        "medium": "Explain RAII and the differences between `std::unique_ptr`, `std::shared_ptr`, and `std::weak_ptr` in modern C++.",
        "senior": "How do move semantics, perfect forwarding, and cache-friendly data layouts improve performance in latency-critical C++ systems?",
        "rubric": ["Addresses memory ownership and lifetime safety", "Explains STL performance characteristics", "Discusses avoiding leaks and dangling references"]
    },
    "c": {
        "concepts": ["Pointers & Memory Layout", "Stack vs Heap", "Undefined Behavior"],
        "easy": "What is the difference between stack memory and heap memory in C, and how do `malloc` and `free` work?",
        "medium": "What causes dangling pointers, buffer overflows, and memory leaks in C, and how do you prevent and debug them?",
        "senior": "How do you design thread-safe, low-overhead data structures in C while respecting alignment, strict aliasing, and memory barriers?",
        "rubric": ["Explains manual memory management accurately", "Identifies safety pitfalls and tools like Valgrind/ASan", "Demonstrates systems-level clarity"]
    },
    "javascript": {
        "concepts": ["Closures & Scope", "Event Loop & Promises", "Async/Await & Prototypes"],
        "easy": "Explain the difference between `let`, `const`, and `var` in JavaScript, and what hoisting means.",
        "medium": "How does the JavaScript Event Loop prioritize the call stack, microtask queue (Promises), and macrotask queue (`setTimeout`)?",
        "senior": "How do you diagnose and prevent memory leaks (detached DOM nodes, lingering closures, event listeners) in large JavaScript applications?",
        "rubric": ["Understands lexical scope and closures", "Explains async execution order accurately", "Addresses runtime debugging and performance"]
    },
    "html": {
        "concepts": ["Semantic HTML", "Accessibility (ARIA)", "Forms & SEO"],
        "easy": "What is semantic HTML, and why is it important for accessibility and SEO?",
        "medium": "How do you build an accessible modal dialog or form in HTML using proper labels, ARIA attributes, and keyboard navigation?",
        "senior": "How do HTML document structure, resource hints (`preload`, `preconnect`), and script loading (`defer` vs `async`) impact Core Web Vitals?",
        "rubric": ["Explains semantic tags and accessibility standards", "Connects markup decisions to browser rendering performance", "Addresses keyboard focus and screen-reader UX"]
    },
    "css": {
        "concepts": ["Flexbox & Grid", "Specificity & Cascade", "Responsive Design"],
        "easy": "What is the difference between CSS Flexbox and CSS Grid, and when would you use each?",
        "medium": "Explain the CSS Box Model, specificity rules, and how you design responsive layouts without fragile media query overrides.",
        "senior": "How do you prevent layout thrashing, minimize Cumulative Layout Shift (CLS), and organize scalable design tokens across a large web app?",
        "rubric": ["Demonstrates layout mastery (Flex/Grid)", "Explains cascade/specificity clearly", "Addresses rendering performance and maintainability"]
    },
    "django": {
        "concepts": ["MVT Architecture", "ORM & N+1 Queries", "Middleware & Auth"],
        "easy": "Explain Django's MVT (Model-View-Template) architecture and how the ORM simplifies database operations.",
        "medium": "What is the N+1 query problem in Django ORM, and how do `select_related` and `prefetch_related` solve it?",
        "senior": "How would you scale a Django application to handle heavy traffic using caching, database read replicas, Gunicorn workers, and Celery?",
        "rubric": ["Explains ORM query optimization", "Details middleware/auth lifecycle", "Addresses horizontal scaling and async offloading"]
    },
    "flask": {
        "concepts": ["Blueprints", "Application Context", "Extensions & REST APIs"],
        "easy": "What is Flask, and how does it differ from a full-featured framework like Django?",
        "medium": "How do Flask Blueprints and application/request contexts help structure modular, testable REST APIs?",
        "senior": "How do you deploy and harden a production Flask API behind WSGI/Nginx with connection pooling, structured logging, and rate limiting?",
        "rubric": ["Articulates micro-framework trade-offs", "Explains context lifecycle cleanly", "Addresses production deployment and security"]
    },
    "node.js": {
        "concepts": ["Non-blocking I/O", "Event Loop", "Streams & Clustering"],
        "easy": "Why is Node.js well suited for I/O-intensive applications, and how does single-threaded non-blocking I/O work?",
        "medium": "How do Node.js Streams and Backpressure help process large files or network payloads without exhausting memory?",
        "senior": "How do you prevent event loop blocking in Node.js and scale CPU-bound work across multiple cores using Worker Threads or Clustering?",
        "rubric": ["Explains libuv event loop and async I/O", "Addresses memory safety via streams", "Separates CPU-bound vs I/O-bound scaling strategies"]
    },
    "mysql": {
        "concepts": ["Indexes & InnoDB", "Joins & Normalization", "Transactions & Locks"],
        "easy": "What is the difference between INNER JOIN, LEFT JOIN, and RIGHT JOIN in SQL/MySQL?",
        "medium": "How do clustered vs secondary indexes work in MySQL InnoDB, and how does `EXPLAIN` help optimize slow queries?",
        "senior": "How do you prevent deadlocks and optimize write-heavy MySQL tables using partitioning, replication, and careful transaction scoping?",
        "rubric": ["Demonstrates SQL join and indexing fundamentals", "Explains transaction isolation and lock behavior", "Discusses schema scaling strategies"]
    },
    "mongodb": {
        "concepts": ["Document Modeling", "Aggregation Pipeline", "Indexing & Sharding"],
        "easy": "What is the difference between SQL (relational) databases and NoSQL databases like MongoDB?",
        "medium": "When should you embed subdocuments versus reference them in MongoDB, and how does the aggregation pipeline work?",
        "senior": "How would you design a shard key and compound indexing strategy in MongoDB to prevent hot partitions at high write scale?",
        "rubric": ["Explains relational vs document trade-offs", "Shows sound schema modeling decisions", "Addresses indexing, replication, and sharding"]
    },
    "sqlite": {
        "concepts": ["Embedded ACID Storage", "WAL Mode", "Concurrency Limits"],
        "easy": "What is SQLite, and when is it a good choice compared to PostgreSQL or MySQL?",
        "medium": "How does SQLite's Write-Ahead Logging (WAL) mode improve concurrent read/write performance?",
        "senior": "What are the limitations of SQLite in multi-process or distributed web deployments, and how do you plan a smooth migration to PostgreSQL?",
        "rubric": ["Explains embedded DB use cases", "Understands locking and WAL mode", "Articulates migration criteria cleanly"]
    },
    "machine learning": {
        "concepts": ["Supervised vs Unsupervised", "Bias-Variance Tradeoff", "Model Evaluation"],
        "easy": "Explain the basic working of a Machine Learning model and the difference between supervised and unsupervised learning.",
        "medium": "What is overfitting vs underfitting, and how do cross-validation and regularization help manage the bias-variance trade-off?",
        "senior": "How do you design an end-to-end ML pipeline addressing feature drift, imbalanced evaluation metrics, model versioning, and A/B deployment?",
        "rubric": ["Explains training/inference workflow clearly", "Applies proper evaluation metrics beyond accuracy", "Addresses generalization and production monitoring"]
    },
    "deep learning": {
        "concepts": ["Neural Networks", "Backpropagation", "Regularization & GPUs"],
        "easy": "How does a neural network learn from data using forward propagation, loss functions, and backpropagation?",
        "medium": "What causes vanishing or exploding gradients in deep networks, and how do normalization, activation functions, and residual connections help?",
        "senior": "How would you optimize training and inference latency for a large deep learning model using mixed precision, quantization, or batching?",
        "rubric": ["Explains gradient-based optimization accurately", "Identifies practical training instabilities", "Discusses deployment/inference optimization"]
    },
    "nlp": {
        "concepts": ["Tokenization & Embeddings", "Transformers & Attention", "RAG & Evaluation"],
        "easy": "What are text preprocessing steps in NLP (tokenization, stop-words, lemmatization) and why are word embeddings useful?",
        "medium": "How does the self-attention mechanism in Transformer models improve upon RNNs/LSTMs for long-range context?",
        "senior": "How would you build and evaluate a Retrieval-Augmented Generation (RAG) system to minimize hallucinations and ensure grounded citations?",
        "rubric": ["Explains embeddings/attention fundamentals", "Addresses practical retrieval and evaluation metrics", "Shows awareness of hallucination mitigation"]
    },
    "computer vision": {
        "concepts": ["CNNs & Feature Maps", "Object Detection", "Augmentation & Metrics"],
        "easy": "How do Convolutional Neural Networks (CNNs) extract spatial features from images compared to standard dense layers?",
        "medium": "What is the difference between image classification, object detection, and semantic segmentation, and which metrics (IoU, mAP) evaluate them?",
        "senior": "How do you design a real-time computer vision pipeline handling lighting variance, latency budgets, and edge-device optimization?",
        "rubric": ["Explains convolutions and spatial hierarchies", "Selects appropriate vision metrics (IoU/mAP)", "Addresses real-world robustness and latency"]
    },
    "git": {
        "concepts": ["Branching & Merging", "Rebase vs Merge", "Conflict Resolution"],
        "easy": "What is the difference between `git merge` and `git rebase`, and when do you prefer each?",
        "medium": "How do you safely recover from a mistaken commit or revert a bad merge on a shared team branch?",
        "senior": "How do you structure Git branching workflows, commit conventions, and automated hooks to keep releases safe in a large engineering team?",
        "rubric": ["Explains history rewriting vs merge commits", "Knows safe recovery (`revert`, `reflog`)", "Aligns workflow with CI/CD quality gates"]
    },
    "github": {
        "concepts": ["Pull Requests", "Code Reviews", "GitHub Actions CI/CD"],
        "easy": "How do you organize a clear Pull Request on GitHub to make code reviews fast and effective?",
        "medium": "How do you configure GitHub Actions to run linting, automated tests, and security checks on every PR?",
        "senior": "How do you enforce branch protection rules, secret scanning, and zero-downtime deployment pipelines in GitHub?",
        "rubric": ["Demonstrates collaborative PR hygiene", "Explains automated CI workflows", "Addresses repo security and governance"]
    },
    "sql": {
        "concepts": ["Joins & Aggregations", "Window Functions", "Indexing"],
        "easy": "What is the difference between `WHERE` and `HAVING` clauses in SQL, and how are primary and foreign keys used?",
        "medium": "How do SQL window functions (`ROW_NUMBER`, `RANK`, `LAG`, `LEAD`) differ from `GROUP BY` aggregations?",
        "senior": "How do you optimize complex analytical SQL queries using CTEs, composite indexes, and query execution plans?",
        "rubric": ["Demonstrates clear relational query mastery", "Differentiates filtering/grouping/windowing", "Optimizes queries using execution plans"]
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
        candidate_work_experience: Optional[List[Dict[str, Any]]] = None,
        candidate_internships: Optional[List[Dict[str, Any]]] = None,
        candidate_domain: Optional[str] = None,
        resume_filename: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Generates structured questions and returns:
        (questions_list, ai_provider_name)
        """
        candidate_skills = candidate_skills or []
        candidate_projects = candidate_projects or []
        candidate_achievements = candidate_achievements or []
        candidate_work_experience = candidate_work_experience or []
        candidate_internships = candidate_internships or []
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
                candidate_work_experience=candidate_work_experience,
                candidate_internships=candidate_internships,
                candidate_domain=candidate_domain,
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
                candidate_work_experience=candidate_work_experience,
                candidate_internships=candidate_internships,
                candidate_domain=candidate_domain,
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
            candidate_work_experience=candidate_work_experience,
            candidate_internships=candidate_internships,
            candidate_domain=candidate_domain,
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
        candidate_work_experience: Optional[List[Dict[str, Any]]] = None,
        candidate_internships: Optional[List[Dict[str, Any]]] = None,
        candidate_domain: Optional[str] = None,
        resume_filename: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generates deeply personalized questions using the candidate's exact resume attributes
        (skills, projects, internships, work experience, domain), targeted job role, and interview type.
        """
        candidate_work_experience = candidate_work_experience or []
        candidate_internships = candidate_internships or []
        # Prioritize candidate's actual resume skills ahead of generic required skills
        ordered_skills: List[str] = []
        seen_s = set()
        for s in list(candidate_skills) + list(required_skills):
            sl = str(s).strip().lower()
            if sl and sl not in seen_s:
                seen_s.add(sl)
                ordered_skills.append(sl)

        normalized_difficulty = cls._normalize_difficulty(difficulty)
        interview_type_norm = interview_type.lower().replace("-", "_").replace(" ", "_")

        # Determine category allocations
        category_plan = cls._plan_categories(interview_type_norm, number_of_questions)

        generated: List[Dict[str, Any]] = []

        # Step 1: Project-Based & Experience Questions directly grounded in candidate's resume
        proj_count = category_plan.get("Project-Based", 0)
        if proj_count > 0:
            generated.extend(cls._build_project_questions(
                proj_count=proj_count,
                candidate_projects=candidate_projects,
                candidate_work_experience=candidate_work_experience,
                candidate_internships=candidate_internships,
                candidate_skills=candidate_skills,
                job_role=job_role,
                difficulty=normalized_difficulty,
                resume_filename=resume_filename,
            ))

        # Step 2: Technical & Skill-Based Questions
        tech_count = category_plan.get("Technical", 0) + category_plan.get("Skill-Based", 0)
        if tech_count > 0:
            tech_questions = cls._build_technical_questions(
                tech_count=tech_count,
                all_skills=ordered_skills,
                candidate_skills=candidate_skills,
                candidate_projects=candidate_projects,
                job_role=job_role,
                difficulty=normalized_difficulty,
                experience_years=candidate_experience_years,
                category_label="Skill-Based" if interview_type_norm in ("skill_based", "skill_based_interview") else "Technical",
            )
            generated.extend(tech_questions)

        # Step 3: Behavioral (STAR) Questions
        beh_count = category_plan.get("Behavioral", 0)
        if beh_count > 0:
            beh_questions = cls._build_behavioral_questions(
                beh_count=beh_count,
                job_role=job_role,
                candidate_projects=candidate_projects,
                achievements=candidate_achievements,
                difficulty=normalized_difficulty,
            )
            generated.extend(beh_questions)

        # Step 4: HR & Situational Questions
        hr_count = category_plan.get("HR", 0)
        if hr_count > 0:
            hr_questions = cls._build_hr_questions(
                hr_count=hr_count,
                job_role=job_role,
                difficulty=normalized_difficulty,
            )
            generated.extend(hr_questions)

        # Ensure exact count (trim or supplement with resume-aware questions)
        if len(generated) > number_of_questions:
            generated = generated[:number_of_questions]
        while len(generated) < number_of_questions:
            domain_label = candidate_domain or job_role
            generated.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": f"As a {domain_label}, how do you evaluate technology choices when introducing a new tool or framework into an existing project?",
                "category": "Technical",
                "difficulty": normalized_difficulty,
                "related_skill": domain_label,
                "expected_answer_points": [
                    "Considers team learning curve and ecosystem maturity.",
                    "Evaluates maintainability, community support, and performance benchmarks.",
                    "Discusses prototyping via proof-of-concept before full rollout."
                ],
                "candidate_context_used": f"Tailored to candidate domain: {domain_label}"
            })

        return generated

    @staticmethod
    def _normalize_difficulty(difficulty: str) -> str:
        d = difficulty.lower().strip()
        if any(tok in d for tok in ("beginner", "easy", "entry", "junior", "fresher")):
            return "Beginner"
        elif any(tok in d for tok in ("advanced", "hard", "senior", "staff", "lead", "principal")):
            return "Advanced"
        return "Intermediate"

    @staticmethod
    def _plan_categories(interview_type: str, total: int) -> Dict[str, int]:
        """
        Determines the quota of questions per category based on all 5 interview tracks + mixed.
        """
        if interview_type in ("technical", "technical_interview"):
            return {"Technical": total}
        elif interview_type in ("behavioral", "behavioral_interview"):
            return {"Behavioral": total}
        elif interview_type in ("hr", "hr_interview"):
            return {"HR": total}
        elif interview_type in ("skill_based", "skill_based_interview"):
            return {"Skill-Based": total}
        elif interview_type in ("project_based", "project_based_interview", "project"):
            return {"Project-Based": total}
        else:
            # Mixed Interview (Default): blend Technical, Project-Based, Behavioral, and HR
            if total >= 5:
                proj = 1
                hr = 1
                beh = 1
                tech = total - proj - hr - beh
                return {"Technical": tech, "Project-Based": proj, "Behavioral": beh, "HR": hr}
            tech = max(1, round(total * 0.5))
            beh = max(1, total - tech)
            return {"Technical": tech, "Behavioral": beh}

    @classmethod
    def _build_project_questions(
        cls,
        proj_count: int,
        candidate_projects: List[Dict[str, Any]],
        candidate_work_experience: List[Dict[str, Any]],
        candidate_internships: List[Dict[str, Any]],
        candidate_skills: List[str],
        job_role: str,
        difficulty: str,
        resume_filename: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        questions: List[Dict[str, Any]] = []
        source_note = f"Resume ({resume_filename})" if resume_filename else "Candidate resume"

        # 1. Generate questions from actual candidate projects
        for proj in candidate_projects:
            if len(questions) >= proj_count:
                break
            title = (proj.get("title") or "your recent project").strip()
            techs = proj.get("technologies") or []
            tech_str = ", ".join(techs[:4]) if techs else (", ".join(candidate_skills[:3]) or "the technologies used")
            if difficulty == "Beginner":
                q_text = f"Walk me through your project '{title}'. What problem did it solve, and what role did {tech_str} play in your implementation?"
            elif difficulty == "Advanced":
                q_text = f"For your project '{title}' built with {tech_str}, what architectural trade-offs did you make, where were the main bottlenecks, and how would you scale it for 10x traffic?"
            else:
                q_text = f"In your project '{title}', how did you design the core architecture using {tech_str}, and what was the toughest technical bug you resolved?"
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": "Project-Based",
                "difficulty": difficulty,
                "related_skill": techs[0] if techs else "Project Architecture",
                "expected_answer_points": [
                    f"Clearly explains the goal and scope of '{title}'.",
                    f"Justifies technical decisions around {tech_str}.",
                    "Describes concrete challenges, debugging steps, and outcomes."
                ],
                "candidate_context_used": f"Derived from project '{title}' in {source_note}",
            })

        # 2. Generate questions from actual internships
        for intern in candidate_internships:
            if len(questions) >= proj_count:
                break
            title = (intern.get("title") or "your internship").strip()
            q_text = f"During your internship ({title}), what was your most impactful technical contribution, and what did you learn about collaborating on production code?"
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": "Project-Based",
                "difficulty": difficulty,
                "related_skill": "Internship Experience",
                "expected_answer_points": [
                    "Details specific deliverables owned during the internship.",
                    "Explains code review, testing, or deployment habits learned.",
                    "Highlights measurable impact or key engineering takeaway."
                ],
                "candidate_context_used": f"Derived from internship '{title}' in {source_note}",
            })

        # 3. Generate questions from actual work experience
        for exp in candidate_work_experience:
            if len(questions) >= proj_count:
                break
            title = (exp.get("title") or "your previous role").strip()
            q_text = f"In your role as '{title}', describe a key system or feature you built end-to-end. How did you measure its reliability and performance?"
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": "Project-Based",
                "difficulty": difficulty,
                "related_skill": "Work Experience",
                "expected_answer_points": [
                    "Walks through end-to-end architecture and ownership.",
                    "Discusses monitoring, error handling, or performance tuning.",
                    "Connects engineering work to measurable team/user impact."
                ],
                "candidate_context_used": f"Derived from experience '{title}' in {source_note}",
            })

        # 4. Fallback if candidate has no parsed projects/experience yet
        while len(questions) < proj_count:
            skill_hint = candidate_skills[0] if candidate_skills else job_role
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": f"Describe a technical project you built using {skill_hint}. Walk through the requirements, architecture, and one improvement you would make today.",
                "category": "Project-Based",
                "difficulty": difficulty,
                "related_skill": skill_hint,
                "expected_answer_points": [
                    "Frames problem statement and requirements clearly.",
                    "Details component design and tech stack rationale.",
                    "Reflects on lessons learned and concrete improvements."
                ],
                "candidate_context_used": f"Targeted to {skill_hint} for {job_role}",
            })

        return questions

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
        category_label: str = "Technical",
    ) -> List[Dict[str, Any]]:
        questions = []
        diff_key = "senior" if difficulty in ("Advanced", "Senior", "Lead") else ("easy" if difficulty in ("Beginner", "Entry") else "medium")

        # Prioritize skills matching the candidate's actual resume skills (preserve order, avoid duplicate topics)
        matched_domains = []
        for s in all_skills:
            sl = s.lower()
            for domain in TECH_DOMAIN_KNOWLEDGE:
                if (
                    domain == sl
                    or re.search(r"(?<!\w)" + re.escape(domain) + r"(?!\w)", sl)
                ) and domain not in matched_domains:
                    matched_domains.append(domain)
                    break

        random.shuffle(matched_domains)
        used_skills_lower = set()

        for domain in matched_domains:
            if len(questions) >= tech_count:
                break
            info = TECH_DOMAIN_KNOWLEDGE[domain]
            q_text = info[diff_key]
            used_skills_lower.add(domain)

            has_resume_skill = any(domain in s.lower() for s in candidate_skills)
            context_str = f"Targeted toward candidate's resume skill: {domain.title()}" if has_resume_skill else f"Required core skill for {job_role}"

            if candidate_projects and random.random() > 0.55:
                proj_title = candidate_projects[0].get("title", "")
                if proj_title:
                    q_text = f"In the context of projects like '{proj_title}': {q_text}"
                    context_str = f"Linked to resume skill '{domain.title()}' and project '{proj_title}'"

            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": category_label,
                "difficulty": difficulty,
                "related_skill": domain.title(),
                "expected_answer_points": info["rubric"],
                "candidate_context_used": context_str,
            })

        # For any extra candidate skills not in the static dictionary, craft dynamic skill-specific questions
        for raw_skill in candidate_skills:
            if len(questions) >= tech_count:
                break
            sk_l = raw_skill.strip().lower()
            if not sk_l or any(u in sk_l or sk_l in u for u in used_skills_lower):
                continue
            used_skills_lower.add(sk_l)
            if diff_key == "easy":
                q_text = f"What are the core fundamentals of {raw_skill}, and where have you applied it in your recent work or projects?"
            elif diff_key == "senior":
                q_text = f"What are the most important architectural trade-offs and performance pitfalls when running {raw_skill} in production for a {job_role} system?"
            else:
                q_text = f"Walk through a real problem you solved using {raw_skill}. What best practices did you follow to keep the solution maintainable?"
            questions.append({
                "id": f"q-{uuid.uuid4().hex[:8]}",
                "question_text": q_text,
                "category": category_label,
                "difficulty": difficulty,
                "related_skill": raw_skill,
                "expected_answer_points": [
                    f"Explains practical fundamentals of {raw_skill}.",
                    "Gives a concrete hands-on example from projects or work.",
                    "Discusses best practices and trade-offs."
                ],
                "candidate_context_used": f"Derived directly from candidate's resume skill: {raw_skill}",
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
        candidate_work_experience: Optional[List[Dict[str, Any]]] = None,
        candidate_internships: Optional[List[Dict[str, Any]]] = None,
        candidate_domain: Optional[str] = None,
    ) -> Tuple[Optional[List[Dict[str, Any]]], str]:
        """
        Attempts generating questions via Google Gemini API if GEMINI_API_KEY is configured.
        """
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            return None, "smart_engine"

        model = settings.AI_MODEL or "gemini-1.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

        projects_summary = "; ".join(p.get("title", "") for p in (candidate_projects or [])[:4]) or "None listed"
        exp_summary = "; ".join(e.get("title", "") for e in (candidate_work_experience or [])[:3]) or "None listed"
        intern_summary = "; ".join(i.get("title", "") for i in (candidate_internships or [])[:3]) or "None listed"

        prompt = f"""
You are an expert technical interviewer at SmartHire AI.
Generate a structured, personalized mock interview based on the candidate's ACTUAL uploaded resume:
- Target Job Role: {job_role}
- Detected Technical Domain: {candidate_domain or job_role}
- Interview Type: {interview_type} (Technical, Behavioral, HR, Project-Based, Skill-Based, or Mixed)
- Difficulty Level: {difficulty} (Beginner, Intermediate, Advanced)
- Expected Duration: {duration_minutes} minutes
- Number of Questions: {number_of_questions}
- Candidate Extracted Skills: {', '.join(candidate_skills[:25])}
- Candidate Projects: {projects_summary}
- Candidate Work Experience: {exp_summary}
- Candidate Internships: {intern_summary}
- Candidate Experience: {candidate_experience_years} years
- Required Role Skills: {', '.join(required_skills)}

Return ONLY a valid JSON array of question objects without markdown wrapping.
Schema per item:
{{
  "id": "q-1",
  "question_text": "Detailed personalized question...",
  "category": "Technical | Behavioral | HR | Project-Based | Skill-Based",
  "difficulty": "{difficulty}",
  "related_skill": "Skill or project name",
  "expected_answer_points": ["Point 1", "Point 2", "Point 3"],
  "candidate_context_used": "Brief note on which resume item triggered this question"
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
        candidate_work_experience: Optional[List[Dict[str, Any]]] = None,
        candidate_internships: Optional[List[Dict[str, Any]]] = None,
        candidate_domain: Optional[str] = None,
    ) -> Tuple[Optional[List[Dict[str, Any]]], str]:
        """
        Attempts generating questions via OpenAI API if OPENAI_API_KEY is configured.
        """
        api_key = settings.OPENAI_API_KEY
        if not api_key:
            return None, "smart_engine"

        model = settings.AI_MODEL or "gpt-4o-mini"
        url = "https://api.openai.com/v1/chat/completions"

        projects_summary = "; ".join(p.get("title", "") for p in (candidate_projects or [])[:4]) or "None listed"
        exp_summary = "; ".join(e.get("title", "") for e in (candidate_work_experience or [])[:3]) or "None listed"
        intern_summary = "; ".join(i.get("title", "") for i in (candidate_internships or [])[:3]) or "None listed"

        prompt = f"""
You are an expert technical interviewer at SmartHire AI.
Generate a structured, personalized mock interview grounded in the candidate's ACTUAL resume:
- Target Job Role: {job_role}
- Detected Technical Domain: {candidate_domain or job_role}
- Interview Type: {interview_type} (Technical, Behavioral, HR, Project-Based, Skill-Based, or Mixed)
- Difficulty: {difficulty} (Beginner, Intermediate, Advanced)
- Total Questions: {number_of_questions}
- Candidate Skills: {', '.join(candidate_skills[:25])}
- Candidate Projects: {projects_summary}
- Candidate Work Experience: {exp_summary}
- Candidate Internships: {intern_summary}
- Candidate Experience: {candidate_experience_years} years
- Required Skills: {', '.join(required_skills)}

Return ONLY a JSON array with items:
{{
  "id": "q-1",
  "question_text": "...",
  "category": "Technical | Behavioral | HR | Project-Based | Skill-Based",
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

