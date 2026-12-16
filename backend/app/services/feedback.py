"""Labels, improvement suggestions and named learning resources used by the feedback writer."""


SUB_LABELS = {
    "speech_clarity": "Speech clarity", "grammar_quality": "Grammar", "filler_words": "Filler word control",
    "speaking_pace": "Speaking pace", "response_completeness": "Answer length and completeness",
    "eye_contact": "Eye contact", "facial_engagement": "Facial engagement", "response_hesitation": "Quick, composed starts",
    "speaking_confidence": "Assertive language", "attention_level": "Attention and posture",
    "technical_accuracy": "Accuracy of content", "keyword_relevance": "Covering the key points",
    "problem_solving": "Reasoning and structure", "domain_knowledge": "Domain depth",
    "answer_completeness": "Answer completeness", "time_management": "Time management",
    "response_organization": "Organised answers", "professional_communication": "Professional vocabulary",
    "interview_etiquette": "Interview etiquette",
}

SUGGESTIONS = {
    "speech_clarity": "Slow down on technical terms and finish word endings; record a 2 minute answer daily and replay it.",
    "grammar_quality": "Review the flagged phrases in each answer. Most interview grammar slips come from 5 to 6 repeated patterns.",
    "filler_words": "Replace fillers with a silent one-second pause. Practise the 'pause, then point' habit on every new sentence.",
    "speaking_pace": "Aim for 130 to 160 words per minute. Read a news paragraph aloud against a timer to calibrate.",
    "response_completeness": "Use a 3 part answer: direct answer in one line, one concrete example, one line on impact or trade-off.",
    "eye_contact": "Look at the camera lens, not your own video. Place a small sticker beside the lens as an anchor.",
    "facial_engagement": "Let your expression match your story; a brief smile at the start and end reads as confident.",
    "response_hesitation": "Buy thinking time with a bridge line such as 'Let me take an example from my last role' instead of silence.",
    "speaking_confidence": "Cut 'I think' and 'maybe' from factual statements. Say 'I would' and 'I did'.",
    "attention_level": "Sit centred, shoulders square to the screen, and keep notes out of frame to avoid glancing away.",
    "technical_accuracy": "Revise the model answers shown for each question and build one-page notes for weak topics.",
    "keyword_relevance": "Name the core concepts explicitly. Interviewers listen for specific terms, not just intent.",
    "problem_solving": "Think aloud: state assumptions, compare two approaches, then justify the one you pick.",
    "domain_knowledge": "Go one level deeper than definitions: when it fails, how you measured it, what you would change.",
    "answer_completeness": "Close every answer with the result or the recommendation so it does not trail off.",
    "time_management": "Target 60 to 90 seconds for HR answers and 2 to 3 minutes for technical or STAR stories.",
    "response_organization": "Signpost: 'There are three parts to this. First...'. For stories, follow Situation, Task, Action, Result.",
    "professional_communication": "Swap casual words such as 'gonna', 'stuff' or 'bro' for neutral business language.",
    "interview_etiquette": "Stay on camera for the whole answer and avoid skipping questions; attempt every one, even partially.",
}

RESOURCES = {
    "communication": [
        {"name": "Toastmasters International: Pathways program", "url": "https://www.toastmasters.org/pathways-overview"},
        {"name": "Coursera: Improve Your English Communication Skills (Georgia Tech)", "url": "https://www.coursera.org/specializations/improve-english"},
    ],
    "confidence": [
        {"name": "Amy Cuddy: Your body language may shape who you are (TED)", "url": "https://www.ted.com/talks/amy_cuddy_your_body_language_may_shape_who_you_are"},
        {"name": "Big Interview: video answer practice", "url": "https://www.biginterview.com/"},
    ],
    "behavioral": [
        {"name": "MIT CAPD: The STAR Method for behavioral interviews", "url": "https://capd.mit.edu/resources/the-star-method-for-behavioral-interviews/"},
        {"name": "Amazon Leadership Principles (common behavioral rubric)", "url": "https://www.amazon.jobs/content/en/our-workplace/leadership-principles"},
    ],
    "hr": [{"name": "Harvard Business Review: How to answer 'Tell me about yourself'", "url": "https://hbr.org/search?term=tell%20me%20about%20yourself"}],
    "aptitude": [
        {"name": "IndiaBix: Quantitative Aptitude practice", "url": "https://www.indiabix.com/aptitude/questions-and-answers/"},
        {"name": "R.S. Aggarwal: Quantitative Aptitude for Competitive Examinations (book)", "url": ""},
    ],
    "python": [{"name": "Official Python Tutorial", "url": "https://docs.python.org/3/tutorial/"}, {"name": "Real Python", "url": "https://realpython.com/"}],
    "javascript": [{"name": "javascript.info: The Modern JavaScript Tutorial", "url": "https://javascript.info/"}],
    "react": [{"name": "react.dev: Learn React (official)", "url": "https://react.dev/learn"}],
    "java": [{"name": "Baeldung Java and Spring guides", "url": "https://www.baeldung.com/"}],
    "sql": [{"name": "SQLBolt interactive lessons", "url": "https://sqlbolt.com/"}, {"name": "LeetCode SQL 50", "url": "https://leetcode.com/studyplan/top-sql-50/"}],
    "machine_learning": [{"name": "Andrew Ng: Machine Learning Specialization", "url": "https://www.coursera.org/specializations/machine-learning-introduction"}],
    "cloud": [{"name": "AWS Skill Builder: Cloud Practitioner Essentials", "url": "https://skillbuilder.aws/"}],
    "devops": [{"name": "Docker official getting started guide", "url": "https://docs.docker.com/get-started/"}],
    "system_design": [{"name": "The System Design Primer (GitHub)", "url": "https://github.com/donnemartin/system-design-primer"}],
    "dsa": [{"name": "NeetCode 150 roadmap", "url": "https://neetcode.io/roadmap"}, {"name": "Cracking the Coding Interview, Gayle Laakmann McDowell (book)", "url": ""}],
    "data_analytics": [{"name": "Google Data Analytics Professional Certificate", "url": "https://www.coursera.org/professional-certificates/google-data-analytics"}],
    "marketing": [{"name": "Google Skillshop: Google Ads certifications", "url": "https://skillshop.withgoogle.com/"}, {"name": "HubSpot Academy: Inbound Marketing", "url": "https://academy.hubspot.com/"}],
    "sales": [{"name": "SPIN Selling, Neil Rackham (book)", "url": ""}, {"name": "HubSpot Academy: Inbound Sales", "url": "https://academy.hubspot.com/"}],
    "operations": [{"name": "The Goal, Eliyahu Goldratt (book)", "url": ""}, {"name": "Lean Six Sigma Yellow Belt (ASQ)", "url": "https://asq.org/cert/six-sigma-yellow-belt"}],
    "finance": [{"name": "CFI: Financial Modeling and Valuation", "url": "https://corporatefinanceinstitute.com/"}],
    "product_management": [{"name": "Cracking the PM Interview, McDowell and Bavaro (book)", "url": ""}, {"name": "Lenny's Newsletter", "url": "https://www.lennysnewsletter.com/"}],
}
