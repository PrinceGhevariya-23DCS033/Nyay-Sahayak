"""
Module 3 — Legal Document Generator
=====================================
Three document-generation workflows:
  1. Legal Notice  — POST /api/v1/module3/notice
  2. Complaint     — POST /api/v1/module3/complaint
  3. Reply         — POST /api/v1/module3/reply

Design principles:
  - Reuses Module 2's guidance_engine (full research pipeline).
  - NEVER hard-codes law for a dispute category.
  - Placeholders used only where user facts are genuinely absent.
  - LLM providers: HuggingFace (primary) → OpenRouter (fallback).
  - All legal content derives from verified Module 2 research.

Trace tags:
  [MODULE3] [MODULE2] [LLM] [MODULE1]
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from langchain_core.messages import SystemMessage, HumanMessage

from app.ai.guidance_engine import guidance_engine
from app.ai.models.model_router import model_router
from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Status constants
# ---------------------------------------------------------------------------
SUCCESS = "SUCCESS"
VALIDATION_ERROR = "VALIDATION_ERROR"
DOCUMENT_ERROR = "DOCUMENT_ERROR"
INDIACODE_ERROR = "INDIACODE_ERROR"
EMBEDDING_ERROR = "EMBEDDING_ERROR"
LLM_PROVIDER_ERROR = "LLM_PROVIDER_ERROR"
NO_RESULTS = "NO_RESULTS"


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _fmt_verified_laws(laws: List[Dict]) -> str:
    if not laws:
        return "No Acts retrieved from IndiaCode."
    lines = []
    for law in laws:
        act = law.get("act", law.get("act_name", "Unknown Act"))
        section = law.get("section", "")
        relevance = law.get("relevance", law.get("heading", ""))
        url = law.get("url", "")
        lines.append(f"  • {act}, Section {section}: {relevance}" + (f" [{url}]" if url else ""))
    return "\n".join(lines)


def _fmt_verified_judgments(judgments: List[Dict]) -> str:
    if not judgments:
        return "No court precedents retrieved."
    lines = []
    for j in judgments:
        name = j.get("case_name", "")
        court = j.get("court", "")
        date = j.get("date", "")
        why = j.get("why_relevant", "")
        url = j.get("source_url", "")
        lines.append(f"  • {name} — {court} ({date}): {why}" + (f" [{url}]" if url else ""))
    return "\n".join(lines)


def _run_module2_research(
    situation: str,
    state: Optional[str],
    user_id: Optional[int],
    db: Any,
    request_id: str,
) -> Dict[str, Any]:
    """Call Module 2's full research pipeline and return the research package."""
    logger.info("[MODULE2] research_started situation_len=%d request_id=%s", len(situation), request_id)
    result = guidance_engine.analyze(
        situation=situation,
        state=state,
        language="en",
        user_id=user_id,
        db=db,
    )
    acts = result.get("relevant_laws", [])
    judgments = result.get("judgments", [])
    facts = result.get("facts", {})
    research_status = result.get("research_status", NO_RESULTS)
    logger.info(
        "[MODULE2] research_done acts=%d judgments=%d status=%s",
        len(acts), len(judgments), research_status
    )
    return {
        "acts": acts,
        "judgments": judgments,
        "facts": facts,
        "research_status": research_status,
        "questions_to_clarify": result.get("questions_to_clarify", []),
        "domains": [li.get("issue", "") for li in result.get("legal_issues", [])],
        "sources": result.get("sources", []),
    }


# ---------------------------------------------------------------------------
# FEATURE 1 — LEGAL NOTICE GENERATOR
# ---------------------------------------------------------------------------

NOTICE_SYSTEM_PROMPT = """You are an experienced Indian legal professional drafting a formal Legal Notice.

RULES:
1. Draft a complete, professional, court-quality legal notice.
2. Use ONLY the facts provided by the user. Do NOT invent or assume facts.
3. Use ONLY the verified Acts, Sections, Rules and Judgments provided in the research package. Do NOT fabricate legal provisions.
4. Where facts are missing, use clear placeholders like [Sender Name], [Address], [Date], [Amount], [Order Number], etc.
5. The notice must be detailed, specific to the user's situation, and professionally formatted.
6. Every legal provision cited must come from the VERIFIED RESEARCH section below.
7. Do NOT include speculative statutory deadlines unless supported by the research. You may request a response within a reasonable period.
8. Do NOT include fabricated judgments or case citations.
9. Write in formal legal English suitable for a lawyer or court submission.
10. Structure the notice with numbered paragraphs.

OUTPUT FORMAT:
Generate the COMPLETE legal notice text — starting with "LEGAL NOTICE" header and ending with the signature block. Include all sections listed.
"""

NOTICE_SECTIONS_PROMPT = """
The legal notice MUST contain these numbered sections:

1. Date and parties (To/From)
2. Subject line
3. Introduction — who the notice sender is, relationship to recipient
4. Background facts — what happened, chronologically
5. Transaction/Agreement details — what was promised, paid, agreed
6. Breach/Default — what the recipient failed to do
7. Previous communications — any attempts to resolve (if provided)
8. Legal Grounds — citing ONLY the verified Acts/Sections below
9. Demand/Remedy — what the sender demands
10. Response period — request for response (do not fabricate a specific statutory deadline unless supported by research)
11. Consequences — what action will follow if demand is not met
12. Closing
13. Signature block

IMPORTANT: Use [Placeholder] for any information the user did not provide.
"""


def generate_legal_notice(
    situation: str,
    user_facts: Optional[Dict] = None,
    state: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Any = None,
) -> Dict[str, Any]:
    """
    Generate a professional Legal Notice.
    Calls Module 2 research → LLM document generation.
    """
    request_id = str(uuid.uuid4())[:8]
    t_start = time.time()

    logger.info("[MODULE3] type=LEGAL_NOTICE request_id=%s", request_id)
    logger.info("[MODULE3] extracting_facts situation_len=%d", len(situation))

    # Step 1: Module 2 research
    research = _run_module2_research(situation, state, user_id, db, request_id)
    acts = research["acts"]
    judgments = research["judgments"]
    facts = research["facts"]
    research_status = research["research_status"]

    legal_issues_str = ", ".join(research.get("domains", []))
    logger.info("[MODULE3] legal_issues=%s", legal_issues_str)

    # Step 2: Build document generation prompt
    verified_laws_text = _fmt_verified_laws(acts)
    verified_judgments_text = _fmt_verified_judgments(judgments)

    extra_facts = ""
    if user_facts:
        extra_facts = "\n".join(f"  {k}: {v}" for k, v in user_facts.items() if v)

    user_prompt = f"""Generate a complete professional Legal Notice based on the following:

== USER'S SITUATION ==
{situation.strip()}

== ADDITIONAL FACTS PROVIDED ==
{extra_facts if extra_facts else "(none provided — use placeholders)"}

== VERIFIED LEGAL RESEARCH (from Module 2 / IndiaCode) ==
Research Status: {research_status}

APPLICABLE ACTS AND SECTIONS:
{verified_laws_text}

RELEVANT COURT PRECEDENTS:
{verified_judgments_text}

== INSTRUCTIONS ==
{NOTICE_SECTIONS_PROMPT}

Draft the complete Legal Notice now. Use formal legal language. Be specific and detailed. Do NOT add any commentary outside the notice itself.
"""

    logger.info("[LLM] document_generation provider=huggingface task=legal_notice")
    llm_result = model_router.invoke(
        messages=[
            SystemMessage(content=NOTICE_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ],
        task_type="legal_synthesis",
    )

    document_text = llm_result.get("content", "").strip()
    provider = llm_result.get("provider", "unknown")
    model = llm_result.get("model", "unknown")

    status = SUCCESS if document_text else LLM_PROVIDER_ERROR
    if not document_text:
        logger.error("[MODULE3] notice_generated=false provider=%s", provider)
        document_text = _notice_fallback(situation, acts, judgments, user_facts or {})
        status = DOCUMENT_ERROR

    logger.info(
        "[MODULE3] notice_generated=true provider=%s model=%s length=%d",
        provider, model, len(document_text)
    )

    latency_ms = int((time.time() - t_start) * 1000)
    return {
        "request_id": request_id,
        "document_type": "LEGAL_NOTICE",
        "document_text": document_text,
        "research_status": research_status,
        "status": status,
        "acts": acts,
        "judgments": judgments,
        "sources": research["sources"],
        "questions_to_clarify": research["questions_to_clarify"],
        "provider": provider,
        "model": model,
        "latency_ms": latency_ms,
    }


def _notice_fallback(
    situation: str,
    acts: List[Dict],
    judgments: List[Dict],
    user_facts: Dict,
) -> str:
    """Produce a structured notice skeleton when the LLM fails."""
    laws_text = _fmt_verified_laws(acts) or "  [Research incomplete — please retry]"
    date_str = "[Date]"
    return f"""LEGAL NOTICE

Date: {date_str}

To,
[Recipient Name]
[Recipient Address]
[City, State, PIN]

Subject: Legal Notice for [Brief Description of Dispute]

On behalf of: [Sender Name], [Sender Address]

Sir/Madam,

1. INTRODUCTION
I, [Sender Name], am sending this legal notice to you on behalf of my client/myself regarding the matter described herein.

2. BACKGROUND FACTS
{situation.strip()}

3. BREACH/DEFAULT
The opposite party has failed to fulfill their legal obligations as described above.

4. LEGAL GROUNDS
The following legal provisions, retrieved from IndiaCode eCourtsIndia, are applicable:

{laws_text}

5. DEMAND
You are hereby called upon to [state remedy] within [period] days of receipt of this notice.

6. CONSEQUENCES
Failure to comply will compel us to initiate appropriate legal proceedings at your risk, cost, and consequence.

Yours faithfully,

[Sender Name]
[Sender Contact]
[Date]

---
NOTE: This notice was generated with incomplete LLM synthesis. Please review and complete all [Placeholder] fields before use.
"""


# ---------------------------------------------------------------------------
# FEATURE 2 — COMPLAINT GENERATOR
# ---------------------------------------------------------------------------

COMPLAINT_SYSTEM_PROMPT = """You are an experienced Indian legal professional drafting a formal Complaint.

RULES:
1. Draft a complete, professional complaint suitable for filing before the appropriate authority or court.
2. Use ONLY facts provided by the user. Do NOT invent or assume facts.
3. Use ONLY the verified Acts, Sections and Judgments from the research package. Do NOT fabricate legal provisions.
4. Use placeholders [Complainant Name], [Address], [Date], [Amount], etc. where facts are absent.
5. Identify the most appropriate complaint type based on the verified legal research — Consumer Commission, Police, Regulatory Authority, Civil Court, Labour Court, etc.
6. If multiple forums are potentially applicable, explain each option in a note section.
7. Every legal provision cited must come from the VERIFIED RESEARCH.
8. Structure with numbered paragraphs. Use formal legal language.
9. Include a specific Prayer/Relief section listing what the complainant seeks.

OUTPUT FORMAT:
Generate the COMPLETE complaint text including all required sections, suitable for filing.
"""

COMPLAINT_SECTIONS_PROMPT = """
The complaint MUST contain these sections:

1. Title/Heading (e.g., "COMPLAINT BEFORE THE DISTRICT CONSUMER DISPUTES REDRESSAL COMMISSION")
2. Complainant details
3. Opposite Party/Respondent details
4. Subject
5. Introduction
6. Facts of the case (chronological)
7. Cause of grievance
8. Previous attempts to resolve the matter
9. Legal grounds (citing verified Acts/Sections only)
10. List of documents/evidence
11. Prayer/Relief sought (specific and numbered)
12. Verification/Declaration
13. Signature block

IMPORTANT:
- Select the appropriate forum based on the verified legal research.
- If Consumer complaint: mention jurisdiction based on where cause of action arose and pecuniary limits.
- If Police complaint: address to the appropriate SHO/Commissioner.
- Use [Placeholder] for missing information.
"""


def generate_complaint(
    situation: str,
    user_facts: Optional[Dict] = None,
    state: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Any = None,
) -> Dict[str, Any]:
    """
    Generate a formal Complaint.
    Calls Module 2 research → determines complaint type → LLM generation.
    """
    request_id = str(uuid.uuid4())[:8]
    t_start = time.time()

    logger.info("[MODULE3] type=COMPLAINT request_id=%s", request_id)
    logger.info("[MODULE3] extracting_facts situation_len=%d", len(situation))

    # Step 1: Module 2 research
    research = _run_module2_research(situation, state, user_id, db, request_id)
    acts = research["acts"]
    judgments = research["judgments"]
    research_status = research["research_status"]

    legal_issues_str = ", ".join(research.get("domains", []))
    logger.info("[MODULE3] legal_issues=%s", legal_issues_str)

    verified_laws_text = _fmt_verified_laws(acts)
    verified_judgments_text = _fmt_verified_judgments(judgments)

    extra_facts = ""
    if user_facts:
        extra_facts = "\n".join(f"  {k}: {v}" for k, v in user_facts.items() if v)

    user_prompt = f"""Generate a complete formal Complaint based on the following:

== USER'S SITUATION ==
{situation.strip()}

== ADDITIONAL FACTS PROVIDED ==
{extra_facts if extra_facts else "(none provided — use placeholders)"}

== VERIFIED LEGAL RESEARCH (from Module 2 / IndiaCode) ==
Research Status: {research_status}

APPLICABLE ACTS AND SECTIONS:
{verified_laws_text}

RELEVANT COURT PRECEDENTS:
{verified_judgments_text}

== INSTRUCTIONS ==
{COMPLAINT_SECTIONS_PROMPT}

Based on the verified research, determine the most appropriate forum for this complaint.
Draft the complete Complaint document now. Be specific, detailed and formal. Do NOT add commentary outside the complaint.
"""

    logger.info("[LLM] document_generation provider=huggingface task=complaint")
    llm_result = model_router.invoke(
        messages=[
            SystemMessage(content=COMPLAINT_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ],
        task_type="legal_synthesis",
    )

    document_text = llm_result.get("content", "").strip()
    provider = llm_result.get("provider", "unknown")
    model = llm_result.get("model", "unknown")

    status = SUCCESS if document_text else LLM_PROVIDER_ERROR
    if not document_text:
        logger.error("[MODULE3] complaint_generated=false provider=%s", provider)
        document_text = _complaint_fallback(situation, acts, judgments, user_facts or {})
        status = DOCUMENT_ERROR

    logger.info(
        "[MODULE3] complaint_generated=true provider=%s model=%s length=%d",
        provider, model, len(document_text)
    )

    latency_ms = int((time.time() - t_start) * 1000)
    return {
        "request_id": request_id,
        "document_type": "COMPLAINT",
        "document_text": document_text,
        "research_status": research_status,
        "status": status,
        "acts": acts,
        "judgments": judgments,
        "sources": research["sources"],
        "questions_to_clarify": research["questions_to_clarify"],
        "provider": provider,
        "model": model,
        "latency_ms": latency_ms,
    }


def _complaint_fallback(
    situation: str,
    acts: List[Dict],
    judgments: List[Dict],
    user_facts: Dict,
) -> str:
    laws_text = _fmt_verified_laws(acts) or "  [Research incomplete — please retry]"
    return f"""COMPLAINT

Before: [APPROPRIATE AUTHORITY / COURT]
[Address of Forum]

COMPLAINT NO.: [To be assigned]
Date: [Date]

IN THE MATTER OF:
[Complainant Name], [Address]                                          ...Complainant

VERSUS

[Opposite Party Name], [Address]                                       ...Opposite Party

SUBJECT: Complaint for [Brief Description]

1. COMPLAINANT DETAILS
Name: [Complainant Name]
Address: [Address]
Contact: [Contact]

2. OPPOSITE PARTY DETAILS
Name: [Opposite Party Name]
Address: [Address]

3. FACTS OF THE CASE
{situation.strip()}

4. LEGAL GROUNDS
The following legal provisions are applicable:

{laws_text}

5. PRAYER
In view of the above, the Complainant respectfully prays that this Hon'ble Forum/Court may be pleased to:
(a) [Specific Relief 1]
(b) [Specific Relief 2]
(c) Award costs of this complaint to the Complainant.
(d) Pass such other and further orders as this Hon'ble Forum/Court deems fit.

VERIFICATION
I, [Complainant Name], do hereby verify that the contents of this complaint are true and correct to the best of my knowledge and belief.

Place: [Place]
Date: [Date]

[Complainant Name]
[Signature]

---
NOTE: This complaint was generated with incomplete LLM synthesis. Please review and complete all [Placeholder] fields before filing.
"""


# ---------------------------------------------------------------------------
# FEATURE 3 — REPLY GENERATOR
# ---------------------------------------------------------------------------

REPLY_SYSTEM_PROMPT = """You are an experienced Indian legal professional drafting a formal Reply to a received legal document.

RULES:
1. Draft a complete, professional reply suitable for formal legal correspondence.
2. Use ONLY facts provided by the user. Do NOT invent or assume facts.
3. CLEARLY distinguish between: ALLEGATIONS IN THE RECEIVED DOCUMENT vs FACTS PROVIDED BY USER vs VERIFIED LEGAL INFORMATION.
4. Do NOT automatically deny every allegation. Only deny where the user's facts support denial.
5. Do NOT automatically admit any allegation unless the user's facts clearly support it.
6. If user has not addressed a specific allegation, use: "[USER TO CONFIRM POSITION ON THIS POINT]"
7. Use ONLY the verified Acts, Sections and Judgments from the research package. Do NOT fabricate.
8. Use placeholders [Sender Name], [Date], [Address] etc. where facts are absent.
9. Reply point-by-point to all demands and allegations in the received document.
10. Include a "Reservation of Rights" clause.
11. Write in formal legal language suitable for a lawyer or court submission.

OUTPUT FORMAT:
Generate the COMPLETE reply letter text — professional legal correspondence ready to send.
"""

REPLY_SECTIONS_PROMPT = """
The reply MUST contain these sections:

1. Reference to the received document (date, sender, subject)
2. Preliminary statement
3. Point-by-point response to each allegation/demand
   - For each point: ADMITTED / DENIED / REQUIRES CLARIFICATION
   - Support each response with user's facts or verified law
4. Factual position of the replying party
5. Legal grounds (citing verified Acts/Sections only, if applicable)
6. Response to specific demands/reliefs claimed
7. Counter-position or counter-claims (if any, based on user's facts)
8. Request for cessation of threatening/harassing conduct (if applicable)
9. Reservation of rights
10. Closing

IMPORTANT:
- Do NOT deny an allegation without the user's factual basis.
- Do NOT admit an allegation unless the user has confirmed it.
- Use "[USER TO CONFIRM POSITION]" where user has not provided their stance.
- Cite legal provisions only where relevant and verified.
"""


def generate_reply(
    situation: str,
    received_document_text: Optional[str] = None,
    received_document_analysis: Optional[Dict] = None,
    user_facts: Optional[Dict] = None,
    state: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Any = None,
) -> Dict[str, Any]:
    """
    Generate a formal Reply to a received legal document.
    Reuses Module 1 document analysis (passed in) + Module 2 research.
    """
    request_id = str(uuid.uuid4())[:8]
    t_start = time.time()

    logger.info("[MODULE3] type=REPLY request_id=%s", request_id)

    # Step 1: Document analysis context (from Module 1 if provided)
    doc_analysis_block = ""
    if received_document_analysis:
        logger.info("[MODULE1] document_analysis=%s", str(received_document_analysis)[:200])
        doc_analysis_block = f"""
== ANALYSIS OF RECEIVED DOCUMENT (Module 1 extraction) ==
Document Type: {received_document_analysis.get('document_type', 'Unknown')}
Summary: {received_document_analysis.get('summary', '')}
Red Flags / Key Demands: {received_document_analysis.get('red_flags', '')}
Entities: {received_document_analysis.get('entities', '')}
"""
    elif received_document_text:
        doc_analysis_block = f"""
== RECEIVED DOCUMENT TEXT (user-provided) ==
{received_document_text[:3000]}
"""

    # Step 2: Compose full situation for Module 2 research
    research_situation = situation
    if received_document_text:
        research_situation = f"Reply to: {situation}\nReceived document context: {received_document_text[:500]}"

    logger.info("[MODULE3] extracting_facts situation_len=%d", len(research_situation))

    # Step 3: Module 2 research
    research = _run_module2_research(research_situation, state, user_id, db, request_id)
    acts = research["acts"]
    judgments = research["judgments"]
    research_status = research["research_status"]

    legal_issues_str = ", ".join(research.get("domains", []))
    logger.info("[MODULE3] legal_issues=%s", legal_issues_str)

    verified_laws_text = _fmt_verified_laws(acts)
    verified_judgments_text = _fmt_verified_judgments(judgments)

    extra_facts = ""
    if user_facts:
        extra_facts = "\n".join(f"  {k}: {v}" for k, v in user_facts.items() if v)

    user_prompt = f"""Generate a complete formal Reply to a received legal document based on the following:

== USER'S DESCRIPTION OF SITUATION / THEIR POSITION ==
{situation.strip()}

== ADDITIONAL FACTS / USER'S POSITION ==
{extra_facts if extra_facts else "(none provided — use placeholders)"}

{doc_analysis_block}

== VERIFIED LEGAL RESEARCH (from Module 2 / IndiaCode) ==
Research Status: {research_status}

APPLICABLE ACTS AND SECTIONS:
{verified_laws_text}

RELEVANT COURT PRECEDENTS:
{verified_judgments_text}

== INSTRUCTIONS ==
{REPLY_SECTIONS_PROMPT}

Draft the complete Reply document now. Be specific, detailed and formal. Carefully distinguish between admissions and denials based strictly on user's stated facts.
"""

    logger.info("[LLM] document_generation provider=huggingface task=reply")
    llm_result = model_router.invoke(
        messages=[
            SystemMessage(content=REPLY_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ],
        task_type="legal_synthesis",
    )

    document_text = llm_result.get("content", "").strip()
    provider = llm_result.get("provider", "unknown")
    model = llm_result.get("model", "unknown")

    status = SUCCESS if document_text else LLM_PROVIDER_ERROR
    if not document_text:
        logger.error("[MODULE3] reply_generated=false provider=%s", provider)
        document_text = _reply_fallback(situation, acts, judgments, user_facts or {})
        status = DOCUMENT_ERROR

    logger.info(
        "[MODULE3] reply_generated=true provider=%s model=%s length=%d",
        provider, model, len(document_text)
    )

    latency_ms = int((time.time() - t_start) * 1000)
    return {
        "request_id": request_id,
        "document_type": "REPLY",
        "document_text": document_text,
        "research_status": research_status,
        "status": status,
        "acts": acts,
        "judgments": judgments,
        "sources": research["sources"],
        "questions_to_clarify": research["questions_to_clarify"],
        "provider": provider,
        "model": model,
        "latency_ms": latency_ms,
    }


def _reply_fallback(
    situation: str,
    acts: List[Dict],
    judgments: List[Dict],
    user_facts: Dict,
) -> str:
    laws_text = _fmt_verified_laws(acts) or "  [Research incomplete — please retry]"
    return f"""REPLY TO LEGAL NOTICE/COMPLAINT

Date: [Date]

To,
[Sender of Original Notice/Complaint]
[Address]

Subject: Reply to your [Legal Notice / Complaint] dated [Date]

Sir/Madam,

1. REFERENCE TO RECEIVED DOCUMENT
I/We have received your [legal notice / complaint] dated [Date] and have carefully considered the same.

2. PRELIMINARY STATEMENT
Without prejudice to all rights and contentions, I/We hereby submit the following reply:

3. RESPONSE TO ALLEGATIONS
{situation.strip()}

4. FACTUAL POSITION
[USER TO PROVIDE THEIR FACTUAL POSITION ON EACH ALLEGATION]

5. LEGAL POSITION
The following legal provisions are applicable to this matter:

{laws_text}

6. RESPONSE TO DEMANDS
Your demand(s) are [ADMITTED IN PART / DENIED] for the reasons stated above.

7. RESERVATION OF RIGHTS
This reply is made without prejudice to all rights, contentions and remedies available to us in law, which are hereby expressly reserved.

8. CLOSING
Please note that any further communication should be addressed to us at [Address].

Yours faithfully,

[Respondent Name]
[Signature]
[Date]

---
NOTE: This reply was generated with incomplete LLM synthesis. Please review and complete all [Placeholder] fields before sending.
"""
