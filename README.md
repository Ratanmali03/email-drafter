# Email reply drafter (GAI-012)
Drafts replies to mock client enquiries. It has no send function. All data is fictional.

## Run
    pip install -r requirements.txt
    streamlit run app.py
    pytest
Without GROQ_API_KEY the app uses a local keyword mock. With it, the app calls Groq.

## Implementation notes
Flow: JSON input -> Pydantic check -> injection check -> model (or mock) -> output validation -> human review.
- Source data is sent as a JSON user message; instructions are in prompts/v2.txt (versioned).
- Output contract: status, subject, reply, facts_used, uncertainties.
- Validation rejects unknown keys, unknown fact ids and numbers not found in the cited facts.
- Any model or validation failure returns status "error" with the reason and no draft.
- Model settings: openai/gpt-oss-20b (override with GROQ_MODEL), temperature 0.2, JSON mode, 30 s timeout.
- Tools: Python, Streamlit, Pydantic, pytest, Groq API.

## Limitations
- The injection check is a keyword pattern and can be bypassed or flag innocent text.
- The number check cannot catch invented claims written in words.
- The mock matches keywords only. Tests run against the mock, not the live model.
- Only three facts; English only.


## Prompt changes
v1 added an unsupported offer of extra support and included facts that were not asked about. v2 forbids both.

The first v2 draft dropped the greeting and sign-off, so v2 now requires both.