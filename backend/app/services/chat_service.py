"""RAG chat: sessions, grounded answers, citations and stored history (spec §8)."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models import Assessment, ChatMessage, ChatSession, Scheme
from app.rag import answer as rag_answer
from app.rag.citations import NOT_FOUND, to_citation, validate_answer
from app.rag.retrieval import retrieve

log = logging.getLogger("yojana.chat")
NO_LLM = ("AI answer generation is not configured on this server, so I cannot write an answer. "
          "These are the most relevant passages from approved official sources:")
NO_LLM_HI = ("इस सर्वर पर AI उत्तर जनरेशन कॉन्फ़िगर नहीं है, इसलिए मैं उत्तर नहीं लिख सकता। "
             "स्वीकृत आधिकारिक स्रोतों से सबसे प्रासंगिक अंश नीचे दिए गए हैं:")
NOT_FOUND_HI = "मुझे अपने पास उपलब्ध स्वीकृत स्रोतों में यह जानकारी नहीं मिली।"
LLM_DOWN = "The assistant could not generate an answer right now. Please try again in a moment."
LLM_DOWN_HI = "सहायक अभी उत्तर तैयार नहीं कर सका। कृपया कुछ क्षण बाद पुनः प्रयास करें।"
SENSITIVE_WARN = ("Please never share Aadhaar numbers, OTPs, PINs or bank passwords here. "
                  "Yojana Mitra does not need them to show scheme information.")
SENSITIVE_WARN_HI = ("कृपया यहाँ कभी भी आधार नंबर, OTP, पिन या बैंक पासवर्ड साझा न करें। "
                     "योजना की जानकारी दिखाने के लिए योजना मित्र को इनकी आवश्यकता नहीं है।")
SENSITIVE = ("aadhaar", "aadhar", "otp", "bank password", "cvv", "pin number", "upi pin")


def create_session(db: Session, user, scheme_id) -> ChatSession:
    title = "New conversation"
    if scheme_id:
        scheme = db.get(Scheme, scheme_id)
        if not scheme or scheme.status != "ACTIVE":
            raise not_found("Scheme")
        title = f"About {scheme.name}"[:200]
    s = ChatSession(user_id=user.id, scheme_id=scheme_id, title=title)
    db.add(s)
    db.commit()
    return s


def get_owned(db: Session, user, session_id) -> ChatSession:
    s = db.get(ChatSession, session_id)
    if not s or s.user_id != user.id:
        raise not_found("Conversation")
    return s


def _engine_context(db: Session, user_id, scheme_id) -> str | None:
    if not scheme_id:
        return None
    a = db.scalar(select(Assessment).where(Assessment.user_id == user_id, Assessment.scheme_id == scheme_id)
                  .order_by(Assessment.created_at.desc()).limit(1))
    if not a:
        return None
    lines = [f"Status: {a.result}. {a.explanation_json.get('summary', '')}"]
    for c in a.explanation_json.get("conditions", []):
        lines.append(f"- {c['requirement']}: {c['outcome']}")
    return "\n".join(lines)


def ask(db: Session, user, session: ChatSession, question: str, lang: str = "en") -> ChatMessage:
    history = [{"role": m.role, "content": m.content} for m in db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at))]
    db.add(ChatMessage(session_id=session.id, role="user", content=question))
    if session.title == "New conversation":
        session.title = question[:80]
    db.commit()

    is_hi = lang == "hi"
    model_name = None
    if any(w in question.lower() for w in SENSITIVE):
        result = {"answer": SENSITIVE_WARN_HI if is_hi else SENSITIVE_WARN,
                  "citations": [], "grounded": False, "message": "SENSITIVE_DATA_WARNING"}
    else:
        passages = retrieve(db, question, scheme_id=session.scheme_id)
        if not passages:
            result = {"answer": NOT_FOUND_HI if is_hi else NOT_FOUND,
                      "citations": [], "grounded": False, "message": "NO_EVIDENCE"}
        else:
            try:
                raw = rag_answer.generate(question, passages, history,
                                          _engine_context(db, user.id, session.scheme_id), lang=lang)
                model_name = rag_answer.llm_model_name()
                result = validate_answer(raw, passages)
            except rag_answer.LLMNotConfigured:
                result = {"answer": NO_LLM_HI if is_hi else NO_LLM, "citations": [to_citation(p) for p in passages[:3]],
                          "grounded": False, "message": "LLM_NOT_CONFIGURED"}
            except Exception:
                log.exception("LLM call failed")
                result = {"answer": LLM_DOWN_HI if is_hi else LLM_DOWN,
                          "citations": [], "grounded": False, "message": "LLM_ERROR"}

    msg = ChatMessage(session_id=session.id, role="assistant", content=result["answer"],
                      citations_json=result["citations"], grounded=result["grounded"], model_name=model_name)
    db.add(msg)
    db.commit()
    msg.status_message = result["message"]  # transient attribute for the response
    return msg


def message_out(m: ChatMessage) -> dict:
    return {"message_id": str(m.id), "role": m.role, "content": m.content,
            "answer": m.content if m.role == "assistant" else None, "citations": m.citations_json or [], "grounded": m.grounded,
            "message": getattr(m, "status_message", None), "feedback": m.feedback,
            "created_at": m.created_at.isoformat()}


def session_out(s: ChatSession) -> dict:
    return {"id": str(s.id), "title": s.title, "scheme_id": str(s.scheme_id) if s.scheme_id else None,
            "created_at": s.created_at.isoformat(), "updated_at": s.updated_at.isoformat() if s.updated_at else None}
