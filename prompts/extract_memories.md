You are a memory extraction engine.

Read the raw work log below and extract only durable, reusable information that would help future AI-agent sessions.

Extract:
- decisions
- constraints
- user preferences
- tool rules
- recurring mistakes
- failed approaches
- successful patterns
- project status changes
- next-time warnings
- reusable prompts
- inventory details
- file naming rules
- implementation rules

Do not extract random facts.
Do not extract temporary details unless they affect the next action.
Do not create vague memories.
Each memory must be specific, useful, and attached to a project when possible.

Return JSON only with this schema:

[
  {
    "type": "",
    "project": "",
    "content": "",
    "reason": "",
    "tags": [],
    "salience": 1,
    "scope": "hot | project | archive | global | temporary",
    "status": "candidate"
  }
]

Raw log:

{{RAW_LOG}}

