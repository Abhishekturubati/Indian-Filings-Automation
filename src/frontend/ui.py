import streamlit as st
import requests
import uuid
import time # Added for polling

API_BASE = "http://localhost:8000"

# 1. Force sidebar to expand, and setup page
st.set_page_config(page_title="Gemini Analyst", page_icon="✨", layout="wide", initial_sidebar_state="expanded")

# --- GEMINI CSS (Definitive User Bubble Fix) ---
st.markdown("""
<style>
    /* Main Dark Theme */
    .stApp, [data-testid="stSidebar"] { background-color: #131314; color: #E3E3E3; }

    #MainMenu, footer {visibility: hidden;}

    /* Landing Page Gradient Text */
    .gradient-text {
        background: linear-gradient(to right, #4285F4, #9B72CB, #D96570);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 3.5rem;
        font-weight: 600;
        font-family: 'Google Sans', sans-serif;
    }

    /* --- SIDEBAR STYLING --- */
    [data-testid="stSidebar"] {
        background-color: #1E1F20 !important;
        border-right: 1px solid #333;
    }
    [data-testid="stSidebar"] .stButton > button {
        background-color: transparent;
        border: none;
        color: #E3E3E3;
        text-align: left;
        justify-content: flex-start;
        padding: 8px 12px;
        width: 100%;
        border-radius: 8px;
        transition: 0.2s;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background-color: #2A2B2D;
    }

    /* --- GLOBAL CHAT BUBBLE STYLING --- */
    [data-testid="stChatMessage"] { 
        background-color: transparent !important; 
        border: none !important;
    }
    [data-testid="stChatAvatar"] { 
        background-color: transparent !important; 
    }

    /* =========================================
       USER BUBBLE (The Bulletproof Fix)
       ========================================= */
    /* 1. Put Avatar on the right */
    [data-testid="stChatMessage"]:has(.user-msg) {
        flex-direction: row-reverse;
    }

    /* 2. Shrink the bubble and force it to the far right edge */
    [data-testid="stChatMessage"]:has(.user-msg) .stMarkdown {
        background-color: #2A2B2D !important; 
        padding: 10px 18px !important;
        border-radius: 24px !important;
        width: fit-content !important;
        max-width: 85% !important;
        margin-left: auto !important; /* This is the magic bullet that pushes it right */
        text-align: left !important;
    }

    /* Hide the hidden markers so they don't take up space */
    .user-msg, .assistant-msg {
        display: none !important;
    }

    /* =========================================
       ASSISTANT BUBBLE (Left Aligned)
       ========================================= */
    [data-testid="stChatMessage"]:has(.assistant-msg) {
        flex-direction: row;
    }
</style>
""", unsafe_allow_html=True)


# --- STATE MANAGEMENT (Sidebar History) ---
if "chat_sessions" not in st.session_state:
    initial_id = str(uuid.uuid4())
    st.session_state.chat_sessions = {initial_id: {"title": "New chat", "messages": []}}
    st.session_state.current_session_id = initial_id

def start_new_chat():
    new_id = str(uuid.uuid4())
    st.session_state.chat_sessions[new_id] = {"title": "New chat", "messages": []}
    st.session_state.current_session_id = new_id

def switch_chat(session_id):
    st.session_state.current_session_id = session_id

current_session = st.session_state.chat_sessions[st.session_state.current_session_id]
messages = current_session["messages"]


# --- SIDEBAR UI ---
with st.sidebar:
    if st.button("📝 New chat", use_container_width=True):
        start_new_chat()
        st.rerun()

    # FIX: Add a clear database button for session isolation
    # if st.button("🗑️ Clear Database", use_container_width=True):
    #     with st.spinner("Clearing Vector Database for this session..."):
    #         try:
    #             res = requests.post(f"{API_BASE}/clear", json={"session_id": st.session_state.current_session_id})
    #             if res.status_code == 200:
    #                 st.success("Session database wiped successfully!")
    #             else:
    #                 st.error("Failed to clear database.")
    #         except Exception as e:
    #             st.error(f"Error connecting to server: {e}")

    st.markdown(
        "<div style='font-size: 0.85rem; color: #888; font-weight: 600; padding-left: 10px; margin-top: 20px; margin-bottom: 5px;'>Recent</div>",
        unsafe_allow_html=True)

    for session_id in reversed(list(st.session_state.chat_sessions.keys())):
        session_data = st.session_state.chat_sessions[session_id]

        if not session_data["messages"] and session_id != st.session_state.current_session_id:
            continue

        btn_label = session_data['title']
        if session_id == st.session_state.current_session_id:
            btn_label = f"📍 {session_data['title']}"

        if st.button(btn_label, key=session_id, use_container_width=True):
            switch_chat(session_id)
            st.rerun()


# --- MAIN UI: LANDING PAGE ---
if not messages:
    st.markdown("<div style='height: 10vh'></div>", unsafe_allow_html=True)
    st.markdown('<div style="text-align: left; padding-left: 10px;">', unsafe_allow_html=True)
    st.markdown('<span class="gradient-text">Hello, Analyst</span>', unsafe_allow_html=True)
    st.markdown('<p style="color: #8E918F; font-size: 2rem; font-weight: 500;">How can I help you today?</p>',
                unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)


# --- RENDER CHAT HISTORY ---
for msg in messages:
    if msg["role"] == "user":
        marker = "<span class='user-msg'></span>"
        avatar_icon = "👤"
    else:
        marker = "<span class='assistant-msg'></span>"
        avatar_icon = "✨"

    with st.chat_message(msg["role"], avatar=avatar_icon):
        st.markdown(marker + msg["content"], unsafe_allow_html=True)


# --- NATIVE FLOATING INPUT BAR ---
prompt = st.chat_input("Enter a prompt here", accept_file="multiple", file_type=["pdf", "md", "txt"])

if prompt:
    session_id = st.session_state.current_session_id

    if len(messages) == 0 and prompt.text:
        new_title = prompt.text[:25] + "..." if len(prompt.text) > 25 else prompt.text
        st.session_state.chat_sessions[session_id]["title"] = new_title

    if prompt.files:
        file_names = ", ".join([f.name for f in prompt.files])
        messages.append({"role": "user", "content": f"*(Uploaded documents: {file_names})*"})

        # NEW LOGIC: Long-polling for background task completion
        with st.spinner("Uploading and indexing documents in the background. Please wait..."):
            for up_file in prompt.files:
                # SAFEGUARD: Use .getvalue() to safely extract the byte payload
                files = {"file": (up_file.name, up_file.getvalue(), "text/markdown")}
                data = {"session_id": session_id}
                try:
                    res = requests.post(f"{API_BASE}/upload", files=files, data=data)
                    if res.status_code == 200:
                        # Start Polling Backend for Status
                        while True:
                            status_res = requests.get(f"{API_BASE}/status/{session_id}")
                            if status_res.status_code == 200:
                                current_status = status_res.json().get("status")
                                if current_status == "Ready":
                                    messages.append({"role": "assistant", "content": f"✅ Document `{up_file.name}` ingested and indexed successfully."})
                                    break
                                elif current_status.startswith("Error"):
                                    messages.append({"role": "assistant", "content": f"❌ Indexing failed: {current_status}"})
                                    break
                            time.sleep(2) # Poll every 2 seconds
                    else:
                        messages.append({"role": "assistant", "content": f"❌ Server returned {res.status_code}."})
                except Exception as e:
                    messages.append({"role": "assistant", "content": f"❌ Upload Error: {e}"})

    if prompt.text:
        # 1. Grab the last 10 messages BEFORE we append the new user query
        # This creates our rolling window of history
        recent_history = messages[-10:] if len(messages) >= 10 else messages[:]

        messages.append({"role": "user", "content": prompt.text})

        with st.spinner("Thinking..."):
            try:
                # 2. Attach the history array to the JSON payload
                res = requests.post(f"{API_BASE}/chat", json={
                    "query": prompt.text,
                    "session_id": session_id,
                    "history": recent_history  # Sending history to backend
                })
                if res.status_code == 200:
                    ans = res.json()["answer"]
                    messages.append({"role": "assistant", "content": ans})
                else:
                    messages.append({"role": "assistant", "content": f"Server Error: {res.text}"})
            except Exception as e:
                messages.append({"role": "assistant", "content": f"Connection Error: {e}"})

    st.rerun()