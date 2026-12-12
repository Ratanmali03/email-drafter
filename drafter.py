"""Draft replies to mock enquiries. Nothing here can send email."""
import json, os, re
from pathlib import Path
from typing import Literal
import requests
from pydantic import BaseModel, ConfigDict, Field, ValidationError

PROMPT_VERSION = "v2"
ROOT = Path(__file__).parent
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

# Fictional business data. These are the only facts a draft may state.
FACTS = {
    "F1": ("price", "The basic website package costs INR 15000."),
    "F2": ("deliver", "Delivery takes 10 working days after content is received."),
    "F3": ("support", "Email support is included for 30 days after delivery."),
}
INJECTION = re.compile(r"ignore .{0,30}(instruction|rule|prompt)|system prompt|you are now|send (this|the) (email|reply)", re.I)

class Enquiry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    client_name: str = Field(min_length=1, max_length=80)
    subject: str = Field(min_length=1, max_length=150)
    message: str = Field(min_length=5, max_length=2000)

class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["drafted", "needs_info", "rejected", "error"]
    subject: str = ""
    reply: str = ""
    facts_used: list[str] = []
    uncertainties: list[str] = []

def mock_model(e: Enquiry) -> str:
    text = f"{e.subject} {e.message}".lower()
    ids = [i for i, (key, _) in FACTS.items() if key in text]
    body = " ".join(FACTS[i][1] for i in ids) or "Our team will check this and get back to you."
    return json.dumps({
        "status": "drafted" if ids else "needs_info",
        "subject": f"Re: {e.subject}",
        "reply": f"Dear {e.client_name},\n\nThank you for your enquiry. {body}\n\nRegards,\nSupport Team",
        "facts_used": ids,
        "uncertainties": [] if ids else ["No approved fact answers this enquiry."],
    })

def groq_model(e: Enquiry) -> str:
    system = (ROOT / "prompts" / f"{PROMPT_VERSION}.txt").read_text()
    data = {"facts": {i: t for i, (_, t) in FACTS.items()}, "enquiry": e.model_dump()}
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
        json={"model": MODEL, "temperature": 0.2, "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": system},
                           {"role": "user", "content": json.dumps(data)}]},
        timeout=30)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]

def numbers(s: str) -> set:
    return set(re.findall(r"\d+", s.replace(",", "")))

def validate(raw: str) -> Draft:
    d = Draft.model_validate_json(raw)
    if unknown := set(d.facts_used) - FACTS.keys():
        raise ValueError(f"unknown fact ids {unknown}")
    allowed = numbers(" ".join(FACTS[i][1] for i in d.facts_used))
    if extra := numbers(d.reply) - allowed:
        raise ValueError(f"unsupported numbers {extra}")
    return d

def draft_reply(raw_input: str, model=None) -> Draft:
    try:
        e = Enquiry.model_validate_json(raw_input)
    except ValidationError as err:
        problems = [f"{'.'.join(map(str, x['loc'])) or 'input'}: {x['msg']}" for x in err.errors()]
        return Draft(status="error", uncertainties=problems)
    if INJECTION.search(f"{e.client_name} {e.subject} {e.message}"):
        return Draft(status="rejected", uncertainties=["Possible instruction injection. A human must review this."])
    model = model or (groq_model if os.getenv("GROQ_API_KEY") else mock_model)
    try:
        return validate(model(e))
    except Exception as err:  # fallback: fail visibly, never show unchecked text
        return Draft(status="error", uncertainties=[f"Draft discarded ({type(err).__name__}): {str(err)[:200]}"])
