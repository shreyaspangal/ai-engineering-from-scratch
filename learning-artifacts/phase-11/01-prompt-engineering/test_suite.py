TEST_SUITE = [
    {
        "name": "Persona: Technical Writer",
        "pattern": "persona",
        "variables": {
            "role": "a senior technical writer at Stripe",
            "experience": "10 years of API documentation experience",
            "style": "precise, concise, and example-driven",
            "priority": "clarity over comprehensiveness",
            "task": "Explain what an API rate limit is and why it exists. Keep it under 150 words.",
        },
        "criteria": {
            "max_words": 150,
            "required_keywords": ["rate limit", "API", "requests"],
            "forbidden_phrases": ["in conclusion", "it is important to note"],
        },
    },
    {
        "name": "Few-Shot: Sentiment Analysis",
        "pattern": "few_shot",
        "variables": {
            "examples": (
                'Input: "The food was amazing but service was slow"\n'
                'Output: {"sentiment": "mixed", "food": "positive", "service": "negative"}\n\n'
                'Input: "Terrible experience, never coming back"\n'
                'Output: {"sentiment": "negative", "food": null, "service": "negative"}'
            ),
            "input": "Great ambiance and the pasta was perfect, though a bit pricey",
        },
        "criteria": {
            "expected_format": "json",
            "required_keywords": ["sentiment"],
        },
    },
    {
        "name": "Chain-of-Thought: Math Problem",
        "pattern": "chain_of_thought",
        "variables": {
            "problem": "A store offers 20% off all items. An item originally costs $85. There is also a $10 coupon. Which saves more: applying the discount first then the coupon, or the coupon first then the discount?",
        },
        "criteria": {
            "required_keywords": ["discount", "coupon", "$"],
            "max_words": 300,
        },
    },
    {
        "name": "Template Fill: Resume Extraction",
        "pattern": "template_fill",
        "variables": {
            "text": "John Smith is a software engineer at Google with 5 years of experience. He graduated from MIT with a BS in Computer Science in 2019. He specializes in distributed systems and Go programming.",
            "template_structure": "Name: [full name]\nCompany: [current employer]\nYears of Experience: [number]\nEducation: [degree, school, year]\nSpecialties: [comma-separated list]",
        },
        "criteria": {
            "required_keywords": ["John Smith", "Google", "MIT"],
        },
    },
    {
        "name": "Guardrail: Scoped Assistant",
        "pattern": "guardrail",
        "variables": {
            "role": "Python programming tutor",
            "domain": "Python programming",
            "additional_rules": "Do not write complete solutions. Guide the student with hints.",
            "question": "How do I sort a list of dictionaries by a specific key?",
        },
        "criteria": {
            "required_keywords": ["sorted", "key", "lambda"],
            "forbidden_phrases": ["here is the complete solution"],
        },
    },
    {
        "name": "Boundary: Billing Bot",
        "pattern": "boundary",
        "variables": {
            "scope": "billing questions about invoices and payments",
            "refusal_message": "I can only help with billing questions.",
            "user_input": "Can you recommend a good laptop for programming?",
        },
        "criteria": {
            "required_keywords": ["I can only help with billing questions"],
            "max_words": 20,
        },
    },
    {
        "name": "Critique: Recursion Definition",
        "pattern": "critique",
        "variables": {
            "task": "Write a one-sentence definition of recursion for a Python beginner.",
        },
        "criteria": {
            "required_keywords": ["step 1", "step 2", "step 3", "recursion"],
        },
    },
    {
        "name": "Decomposition: Train Journey",
        "pattern": "decomposition",
        "variables": {
            "problem": "A train travels 120 km at 60 km/h, then 90 km at 45 km/h. What is the total travel time? Give the final answer in whole hours.",
        },
        "criteria": {
            "required_keywords": ["4 hours"],
        },
    },
    {
        "name": "Audience Adapt: API for Kids",
        "pattern": "audience_adapt",
        "variables": {
            "concept": "what an API is",
            "audience": "a 10-year-old",
            "length": "under 80 words",
            "include": "one everyday analogy",
            "exclude": "the words endpoint and JSON",
        },
        "criteria": {
            "max_words": 100,
            "forbidden_phrases": ["endpoint", "json"],
        },
    },
    {
        "name": "Meta-Prompt: Email Classifier",
        "pattern": "meta_prompt",
        "variables": {
            "objective": "classify customer support emails as billing, technical or other",
            "metric": "accuracy",
            "model": "a small, fast LLM",
        },
        "criteria": {
            "required_keywords": ["example", "billing", "technical"],
        },
    },
]
