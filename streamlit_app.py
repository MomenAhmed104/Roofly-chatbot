import streamlit as st
import asyncio
import ast
import html
import re
import time
import uuid
from pathlib import Path

# Existing async chatbot interface and RAG initialisation (unchanged backend).
from routers import chatbot_interface
from routers import initialize_rag
from routers.units_subgraph import READY_TO_SEARCH_MESSAGE


# -----------------------------------------------------------------------------
# Page config
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Roofly",
    page_icon="images/roofly-mark.png",
    layout="wide",
    initial_sidebar_state="auto",
)

HERO_IMAGE = Path("images/roofly-hero.jpg")
ASSISTANT_AVATAR = "images/roofly-mark.png"

# The units subgraph appends this sentence when it is ready to search.
# Imported from the backend so the two can't drift apart again.
FIXED_MESSAGE = READY_TO_SEARCH_MESSAGE


def asks_to_search(reply: str) -> bool:
    return any(message.strip() in reply for message in FIXED_MESSAGE.values())

SEARCH_LABEL = {"ar": "نعم ابحث", "en": "Yes search"}

SUGGESTED_PROMPTS = [
    "A three-bedroom apartment in New Cairo, ready to move in",
    "A villa in Sheikh Zayed with a garden, on a payment plan",
    "شاليه في الساحل الشمالي بمقدم ١٠٪",
    "What should I check before buying a home off-plan?",
]


# -----------------------------------------------------------------------------
# Design system (CSS)
# -----------------------------------------------------------------------------
STYLES = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,500&family=Schibsted+Grotesk:wght@400;500;600&family=IBM+Plex+Sans+Arabic:wght@400;500&display=swap');

:root {
  --limestone: #F5F1E8;
  --linen: #FBF9F3;
  --forest: #1E3A2F;
  --forest-deep: #162C23;
  --ink: #1C211D;
  --stone: #5C6459;
  --champagne: #B4975A;
  --hairline: #E2DBCB;
  --serif: 'Newsreader', 'IBM Plex Sans Arabic', Georgia, serif;
  --sans: 'Schibsted Grotesk', 'IBM Plex Sans Arabic', system-ui, sans-serif;
  --column: 46rem;
}

/* ---------- canvas ---------- */
html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button {
  font-family: var(--sans);
}
.stApp { background: var(--limestone); color: var(--ink); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stDecoration"], [data-testid="stAppDeployButton"], [data-testid="stMainMenu"], footer { display: none !important; }
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 74rem;
  padding-top: 2.5rem;
  padding-bottom: 7rem;
}
.stApp h1, .stApp h2, .stApp h3 { font-family: var(--serif); font-weight: 400; color: var(--ink); letter-spacing: -0.01em; }

*:focus-visible { outline: 2px solid var(--champagne) !important; outline-offset: 3px; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] { background: var(--forest); border-right: none; }
[data-testid="stSidebar"] * { color: #E9E4D6; }
[data-testid="stSidebar"] .rf-side-copy { font-size: 0.92rem; line-height: 1.6; color: #D3D8CD; max-width: 30ch; }
[data-testid="stSidebar"] .rf-side-copy strong { color: #F5F1E8; font-weight: 500; }
[data-testid="stSidebar"] .rf-side-list { list-style: none; padding: 0; margin: 1.25rem 0 0; }
[data-testid="stSidebar"] .rf-side-list li {
  padding: 0.85rem 0; border-top: 1px solid rgba(180, 151, 90, 0.35);
  font-size: 0.9rem; line-height: 1.55; color: #D3D8CD;
}
[data-testid="stSidebar"] .rf-side-list li strong { display: block; color: #F5F1E8; font-weight: 500; margin-bottom: 0.15rem; }
[data-testid="stSidebar"] .stButton button {
  background: transparent; border: 1px solid rgba(233, 228, 214, 0.45); color: #F5F1E8;
  border-radius: 999px; padding: 0.45rem 1.1rem; font-weight: 500; transition: background .18s ease, border-color .18s ease;
}
[data-testid="stSidebar"] .stButton button:hover { background: rgba(245, 241, 232, 0.08); border-color: var(--champagne); color: #F5F1E8; }
[data-testid="stSidebar"] .stButton button:active { transform: translateY(1px); }

.rf-wordmark { display: flex; align-items: center; gap: 0.6rem; margin: 0 0 1.4rem; }
.rf-wordmark svg { flex: none; }
.rf-wordmark span { font-family: var(--serif); font-size: 1.75rem; letter-spacing: -0.015em; line-height: 1; }

/* ---------- welcome hero ---------- */
.rf-hero-copy { padding-top: 2.2rem; max-width: 34rem; }
.rf-hero-copy h1 {
  font-family: var(--serif); font-weight: 400; font-size: clamp(2.6rem, 4.6vw, 4.1rem);
  line-height: 1.04; letter-spacing: -0.025em; margin: 0 0 1.4rem; padding: 0; color: var(--forest-deep);
}
.rf-hero-copy p { font-size: 1.06rem; line-height: 1.65; color: var(--stone); max-width: 31rem; margin: 0; }
.rf-prompts-title { font-size: 0.9rem; color: var(--stone); margin: 2.6rem 0 0.4rem; }

.st-key-prompts { max-width: 34rem; gap: 0 !important; }
.st-key-prompts .stButton { border-top: 1px solid var(--hairline); }
.st-key-prompts .stButton:last-child { border-bottom: 1px solid var(--hairline); }
.st-key-prompts .stButton button {
  width: 100%; justify-content: flex-start; text-align: start; background: transparent; border: none; border-radius: 0;
  padding: 0.95rem 0.25rem; min-height: 0; color: var(--ink); box-shadow: none;
  transition: padding .2s ease, color .2s ease, background .2s ease;
}
.st-key-prompts .stButton button p { font-size: 1rem; unicode-bidi: plaintext; text-align: start; }
.st-key-prompts .stButton button:hover { background: var(--linen); color: var(--forest); padding-inline-start: 0.9rem; }
.st-key-prompts .stButton button:active { background: #EFE9DC; }

.st-key-hero_photo img {
  width: 100%; aspect-ratio: 4 / 5; object-fit: cover;
  border-radius: 999px 999px 6px 6px;
  box-shadow: 0 30px 60px -38px rgba(22, 44, 35, 0.55);
  animation: rf-rise 1.1s cubic-bezier(.2,.7,.2,1) both;
}
.st-key-hero_photo [data-testid="stFullScreenFrame"] button,
.st-key-hero_photo [data-testid="StyledFullScreenButton"] { display: none; }
.rf-hero-copy h1, .rf-hero-copy p { animation: rf-fade .9s ease both; }
.rf-hero-copy p { animation-delay: .15s; }

@keyframes rf-rise { from { clip-path: inset(100% 0 0 0 round 999px 999px 6px 6px); } to { clip-path: inset(0 0 0 0 round 999px 999px 6px 6px); } }
@keyframes rf-fade { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@keyframes rf-msg { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
@keyframes rf-shimmer { from { background-position: 200% 0; } to { background-position: -200% 0; } }

/* ---------- conversation ---------- */
.rf-topbar {
  max-width: var(--column); margin: 0 auto 1.5rem; display: flex; align-items: baseline; justify-content: space-between;
  border-bottom: 1px solid var(--hairline); padding-bottom: 0.9rem;
}
.rf-topbar .rf-title { font-family: var(--serif); font-size: 1.6rem; color: var(--forest-deep); letter-spacing: -0.015em; }
.rf-topbar .rf-sub { font-size: 0.85rem; color: var(--stone); }

[class*="st-key-msg_"] { max-width: var(--column); margin: 0 auto; width: 100%; animation: rf-msg .28s ease both; }
[data-testid="stChatMessage"] { background: transparent; padding: 0.4rem 0; gap: 0.9rem; }
[data-testid="stChatMessageContent"] p, [data-testid="stChatMessageContent"] li {
  font-size: 1.02rem; line-height: 1.7; color: var(--ink); unicode-bidi: plaintext; text-align: start;
}
[data-testid="stChatMessageAvatarCustom"] img, [data-testid="stChatMessage"] img[alt="assistant avatar"] { border-radius: 50%; }

/* user turn: right aligned, forest surface, no avatar */
[class*="st-key-msg_user"] [data-testid="stChatMessage"] { flex-direction: row-reverse; }
[class*="st-key-msg_user"] [data-testid^="stChatMessageAvatar"] { display: none; }
[class*="st-key-msg_user"] [data-testid="stChatMessageContent"] {
  flex: 0 1 auto; max-width: 80%; background: var(--forest); border-radius: 18px 18px 4px 18px;
  padding: 0.7rem 1.1rem; margin-left: auto;
}
[class*="st-key-msg_user"] [data-testid="stChatMessageContent"] p { color: #F5F1E8; margin: 0; }

/* assistant turn: editorial text directly on the page */
[class*="st-key-msg_assistant"] [data-testid="stChatMessageContent"] { padding-top: 0.15rem; }

/* error note */
.rf-note {
  border-inline-start: 2px solid #9A4B3C; background: #F3E7E1; padding: 0.8rem 1rem; border-radius: 4px;
  font-size: 0.95rem; line-height: 1.6; color: #4A2A22; max-width: 40rem;
}
.rf-note strong { display: block; font-weight: 600; margin-bottom: 0.15rem; }

/* skeleton while waiting for the model */
.rf-skeleton { padding-top: 0.35rem; max-width: 34rem; }
.rf-skeleton span {
  display: block; height: 0.8rem; border-radius: 3px; margin-bottom: 0.65rem;
  background: linear-gradient(90deg, #ECE6D8 25%, #F6F2E9 50%, #ECE6D8 75%); background-size: 200% 100%;
  animation: rf-shimmer 1.6s linear infinite;
}
.rf-skeleton span:nth-child(1) { width: 92%; }
.rf-skeleton span:nth-child(2) { width: 78%; }
.rf-skeleton span:nth-child(3) { width: 54%; }
.rf-skeleton small { font-size: 0.82rem; color: var(--stone); }

/* property brief card (built from the extracted search criteria) */
.rf-brief {
  background: var(--linen); border: 1px solid var(--hairline); border-radius: 6px 6px 6px 6px;
  padding: 1.4rem 1.6rem 1.2rem; max-width: 38rem; position: relative; overflow: hidden;
}
.rf-brief::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--champagne); }
.rf-brief h3 { font-family: var(--serif); font-size: 1.45rem; margin: 0 0 0.25rem; padding: 0; color: var(--forest-deep); }
.rf-brief .rf-brief-lede { font-size: 0.9rem; color: var(--stone); margin: 0 0 1.1rem; }
.rf-brief dl { display: grid; grid-template-columns: minmax(8rem, auto) 1fr; margin: 0; }
.rf-brief dt, .rf-brief dd { padding: 0.6rem 0; border-top: 1px solid var(--hairline); margin: 0; font-size: 0.95rem; }
.rf-brief dt { color: var(--stone); padding-inline-end: 1.2rem; }
.rf-brief dd { color: var(--ink); font-weight: 500; unicode-bidi: plaintext; }

/* the "Yes search" action */
.st-key-search_action { max-width: var(--column); margin: 0.5rem auto 0; width: 100%; padding-inline-start: 3.1rem; }
.st-key-search_action .stButton button {
  background: var(--forest); color: #F5F1E8; border: none; border-radius: 999px; padding: 0.55rem 1.4rem; font-weight: 500;
  transition: background .18s ease;
}
.st-key-search_action .stButton button:hover { background: var(--forest-deep); color: #F5F1E8; }
.st-key-search_action .stButton button:active { transform: translateY(1px); }

/* ---------- chat input ---------- */
[data-testid="stBottom"], [data-testid="stBottom"] > div { background: var(--limestone); }
[data-testid="stBottomBlockContainer"] { max-width: calc(var(--column) + 2rem); padding-bottom: 1.6rem; }
[data-testid="stChatInput"] {
  background: #FFFDF8; border: 1px solid var(--hairline); border-radius: 16px;
  box-shadow: 0 12px 30px -22px rgba(22, 44, 35, 0.45); transition: border-color .18s ease, box-shadow .18s ease;
}
[data-testid="stChatInput"]:focus-within { border-color: var(--champagne); box-shadow: 0 12px 30px -20px rgba(22, 44, 35, 0.5); }
[data-testid="stChatInput"] textarea { font-size: 1rem; color: var(--ink); unicode-bidi: plaintext; }
[data-testid="stChatInput"] textarea::placeholder { color: #8A8F84; }
[data-testid="stChatInputSubmitButton"] { background: var(--forest) !important; border-radius: 10px; }
[data-testid="stChatInputSubmitButton"] svg { fill: #F5F1E8; color: #F5F1E8; }

/* ---------- responsive ---------- */
@media (max-width: 900px) {
  .rf-hero-copy { padding-top: 0.5rem; }
}
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"], .block-container { padding-top: 1.25rem; padding-left: 1.15rem; padding-right: 1.15rem; }
  [data-testid="stColumn"]:has(.st-key-hero_photo) { order: -1; }
  .st-key-hero_photo img { aspect-ratio: 5 / 3; border-radius: 220px 220px 6px 6px; }
  @keyframes rf-rise { from { opacity: 0; } to { opacity: 1; } }
  .rf-hero-copy h1 { font-size: 2.4rem; }
  .rf-hero-copy p { font-size: 1rem; }
  .rf-prompts-title { margin-top: 1.8rem; }
  [class*="st-key-msg_user"] [data-testid="stChatMessageContent"] { max-width: 88%; }
  .rf-brief { padding: 1.1rem 1.1rem 0.9rem; }
  .rf-brief dl { grid-template-columns: 1fr; }
  .rf-brief dt { border-top: 1px solid var(--hairline); padding-bottom: 0; }
  .rf-brief dd { border-top: none; padding-top: 0.15rem; }
  .st-key-search_action { padding-inline-start: 0; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>
"""

ARCH_SVG = (
    '<svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">'
    '<circle cx="15" cy="15" r="15" fill="#F5F1E8" fill-opacity="0.08"/>'
    '<path d="M9.5 23V14.5a5.5 5.5 0 0 1 11 0V23" fill="none" stroke="#B4975A" stroke-width="1.8"/>'
    "</svg>"
)

st.html(STYLES)


# -----------------------------------------------------------------------------
# Session state (same keys as before, scoped to a unique session id)
# -----------------------------------------------------------------------------
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

session_key = f"messages_{st.session_state.session_id}"
fixed_clicked_key = f"fixed_clicked_{st.session_state.session_id}"
fixed_button_processed_key = f"fixed_button_processed_{st.session_state.session_id}"
last_assistant_response_key = f"last_assistant_response_{st.session_state.session_id}"

st.session_state.setdefault(session_key, [])
st.session_state.setdefault(fixed_clicked_key, False)
st.session_state.setdefault(fixed_button_processed_key, False)
st.session_state.setdefault(last_assistant_response_key, "")
st.session_state.setdefault("pending_prompt", None)


def is_arabic(text: str) -> bool:
    return any("؀" <= c <= "ۿ" for c in text)


def lang_of(text: str) -> str:
    return "ar" if is_arabic(text) else "en"


# -----------------------------------------------------------------------------
# Rendering helpers
# -----------------------------------------------------------------------------
BRIEF_LABELS = [
    ("property_type", "Property type"),
    ("location", "Location"),
    ("bedrooms", "Bedrooms"),
    ("bathrooms", "Bathrooms"),
    ("price", "Budget"),
    ("area", "Area"),
    ("payment_plan", "Payment plan"),
    ("finishing", "Finishing"),
    ("floor", "Floor"),
    ("delivery_date", "Delivery"),
    ("developer_title", "Developer"),
    ("listing_type", "Listing"),
]


def _humanise(value: str) -> str:
    return str(value).replace("_", " ").strip().capitalize()


def _number(value) -> str:
    text = str(value).strip()
    return f"{int(text):,}" if text.isdigit() else text


def _format_value(key: str, value) -> str:
    items = value if isinstance(value, list) else [value]
    parts = []
    for item in items:
        if key == "location" and isinstance(item, dict):
            label = str(item.get("value", "")).strip()
            parts.append(f"{label} (compound)" if item.get("compound") else label)
        elif key == "payment_plan" and isinstance(item, dict):
            bits = []
            dp = item.get("downpayment")
            if isinstance(dp, dict) and dp.get("value") is not None:
                suffix = "%" if dp.get("amount_percent") == "percentage" else ""
                bits.append(f"{_number(dp['value'])}{suffix} down payment")
            if item.get("monthly_payment"):
                bits.append(f"{_number(item['monthly_payment'])} per month")
            if item.get("installments_years"):
                bits.append(f"over {item['installments_years']} years")
            parts.append(", ".join(bits))
        elif key == "listing_type" and isinstance(item, dict):
            parts.extend(_humanise(k) for k, v in item.items() if v)
        elif key == "property_type":
            parts.append(_humanise(item))
        elif key == "area":
            parts.append(f"{_number(item)} m²")
        elif key == "price":
            parts.append(_number(item))
        else:
            parts.append(_humanise(item) if isinstance(item, str) and "_" in item else str(item))
    return ", ".join(p for p in parts if p)


def parse_brief(text: str):
    """The units flow returns its extracted search criteria as a dict repr. Parse it if so."""
    stripped = text.strip()
    if not (stripped.startswith("{") and "property_specs" in stripped):
        return None
    try:
        data = ast.literal_eval(stripped)
        specs = data.get("data", {}).get("property_specs")
        return specs if isinstance(specs, dict) and specs else None
    except (ValueError, SyntaxError, AttributeError):
        return None


def render_brief(specs: dict) -> None:
    rows = []
    for key, label in BRIEF_LABELS:
        if specs.get(key) not in (None, [], ""):
            formatted = _format_value(key, specs[key])
            if formatted:
                rows.append((label, formatted))
    extras = [name for key, name in (("garden", "Garden"), ("roof_space", "Roof space"), ("ready_to_move", "Ready to move")) if specs.get(key)]
    if extras:
        rows.append(("Must have", ", ".join(extras)))

    body = "".join(f"<dt>{html.escape(l)}</dt><dd>{html.escape(v)}</dd>" for l, v in rows)
    st.markdown(
        f"""<div class="rf-brief"><h3>Your property brief</h3>
        <p class="rf-brief-lede">The search criteria Roofly took from your conversation.</p>
        <dl>{body}</dl></div>""",
        unsafe_allow_html=True,
    )


def render_message_body(message: dict) -> None:
    if message["role"] == "error":
        st.markdown(message["content"], unsafe_allow_html=True)
        return
    specs = parse_brief(message["content"]) if message["role"] == "assistant" else None
    if specs:
        render_brief(specs)
    else:
        st.markdown(message["content"])


def render_message(message: dict, index: int) -> None:
    role = "user" if message["role"] == "user" else "assistant"
    with st.container(key=f"msg_{role}_{index}"):
        avatar = ":material/person:" if role == "user" else ASSISTANT_AVATAR
        with st.chat_message(role, avatar=avatar):
            render_message_body(message)


def error_note(exc: Exception) -> str:
    detail = str(exc)
    if "insufficient_quota" in detail or "credit" in detail.lower() or "429" in detail:
        title = "The OpenAI account has no credit left."
        body = "Add credit, or set a different OPENAI_API_KEY in .env and restart, then send your message again."
    elif "api_key" in detail.lower() or "401" in detail:
        title = "The OpenAI key was rejected."
        body = "Check OPENAI_API_KEY in .env and restart, then send your message again."
    else:
        title = "Roofly couldn't generate a reply."
        body = html.escape(detail[:220]) + " Send your message again to retry."
    return f'<div class="rf-note"><strong>{title}</strong>{body}</div>'


def stream_words(text: str):
    """Reveal an already-complete reply progressively (the backend does not stream)."""
    for token in re.split(r"(\s+)", text):
        yield token
        if token.strip():
            time.sleep(0.012)


def ask_assistant(user_text: str, index: int) -> None:
    """Send one message through the existing chatbot interface and render the reply."""
    with st.container(key=f"msg_assistant_{index}"):
        with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
            slot = st.empty()
            slot.markdown(
                '<div class="rf-skeleton" role="status"><span></span><span></span><span></span>'
                "<small>Writing a reply</small></div>",
                unsafe_allow_html=True,
            )
            try:
                response = asyncio.run(chatbot_interface(user_text, st.session_state.session_id))
                reply = response.get("text", "Sorry, I couldn't process your request.")
            except Exception as exc:  # surface backend failures calmly instead of a traceback
                note = error_note(exc)
                slot.markdown(note, unsafe_allow_html=True)
                st.session_state[session_key].append({"role": "error", "content": note})
                return

            with slot.container():
                specs = parse_brief(reply)
                if specs:
                    render_brief(specs)
                else:
                    st.write_stream(stream_words(reply))

    st.session_state[session_key].append({"role": "assistant", "content": reply})
    st.session_state[last_assistant_response_key] = reply
    # A fresh "ready to search" question re-arms the search button.
    if asks_to_search(reply):
        st.session_state[fixed_button_processed_key] = False
        st.session_state[fixed_clicked_key] = False


# -----------------------------------------------------------------------------
# Sidebar
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown(f'<div class="rf-wordmark">{ARCH_SVG}<span>Roofly</span></div>', unsafe_allow_html=True)
    st.markdown(
        """
        <p class="rf-side-copy">A real estate assistant for <strong>new homes in Egypt</strong>.
        Write the way you would to an agent, in English or Arabic.</p>
        <ul class="rf-side-list">
          <li><strong>Find a property</strong>Roofly asks about area, budget, bedrooms and payment plan
          one question at a time, then sums up your search as a property brief.</li>
          <li><strong>Ask about the market</strong>General questions about buying property are answered
          from Roofly's knowledge base.</li>
        </ul>
        """,
        unsafe_allow_html=True,
    )
    if st.session_state[session_key]:
        st.write("")
        if st.button("Start a new conversation", key="new_conversation"):
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.pending_prompt = None
            st.rerun()


# -----------------------------------------------------------------------------
# New input: typed message or a suggested prompt. The chat input is pinned to the
# bottom of the page wherever it is declared, so read it before laying out the
# page: a first message then goes straight to the conversation layout.
# -----------------------------------------------------------------------------
messages = st.session_state[session_key]
typed = st.chat_input("Describe the home you're looking for…", key="chat_input")
awaiting_reply = typed or st.session_state.pending_prompt
st.session_state.pending_prompt = None
if awaiting_reply:
    messages.append({"role": "user", "content": awaiting_reply})


# -----------------------------------------------------------------------------
# Main area: welcome screen or conversation
# -----------------------------------------------------------------------------

if not messages:
    copy_col, photo_col = st.columns([7, 5], gap="large")
    with copy_col:
        st.markdown(
            """
            <div class="rf-hero-copy">
              <h1>Describe the home you want, in your own words.</h1>
              <p>Roofly asks the follow-up questions a good agent would, then turns your answers into a
              precise brief for new homes across Egypt. General property questions are welcome too,
              in English or Arabic.</p>
              <p class="rf-prompts-title">Start with one of these, or write your own below.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.container(key="prompts"):
            for i, suggestion in enumerate(SUGGESTED_PROMPTS):
                if st.button(suggestion, key=f"suggestion_{i}"):
                    st.session_state.pending_prompt = suggestion
                    st.rerun()
    with photo_col:
        if HERO_IMAGE.exists():
            with st.container(key="hero_photo"):
                st.image(str(HERO_IMAGE), use_container_width=True)
else:
    st.markdown(
        '<div class="rf-topbar"><span class="rf-title">Roofly</span>'
        '<span class="rf-sub">New homes in Egypt</span></div>',
        unsafe_allow_html=True,
    )
    for i, message in enumerate(messages):
        render_message(message, i)

if awaiting_reply:
    ask_assistant(awaiting_reply, len(messages))


# -----------------------------------------------------------------------------
# "Yes search" action, shown when the assistant asks to proceed with the search
# -----------------------------------------------------------------------------
last_reply = st.session_state[last_assistant_response_key]
if last_reply:
    lang = lang_of(last_reply)
    button_label = SEARCH_LABEL[lang]
    if asks_to_search(last_reply) and not st.session_state[fixed_button_processed_key]:
        with st.container(key="search_action"):
            if st.button(button_label, key="search_button"):
                st.session_state[fixed_clicked_key] = True

    if st.session_state[fixed_clicked_key] and not st.session_state[fixed_button_processed_key]:
        st.session_state[fixed_button_processed_key] = True
        history = st.session_state[session_key]
        if not any(m["role"] == "user" and m["content"] == button_label for m in history[-2:]):
            history.append({"role": "user", "content": button_label})
            render_message(history[-1], len(history) - 1)
        ask_assistant(button_label, len(history))
        st.rerun()


# -----------------------------------------------------------------------------
# RAG initialisation (runs once per session)
# -----------------------------------------------------------------------------
if "rag_initialized" not in st.session_state:
    with st.spinner("Loading the knowledge base…"):
        asyncio.run(initialize_rag())
    st.session_state.rag_initialized = True
