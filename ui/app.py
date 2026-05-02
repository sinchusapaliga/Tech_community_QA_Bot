import streamlit as st
import requests
import os
import json
from datetime import datetime

# --- Page Config ---
st.set_page_config(
    page_title="TechBot AI",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom Styling ---
st.markdown("""
    <style>
    .stChatMessage {
        border-radius: 15px;
        padding: 10px;
        margin-bottom: 10px;
    }
    .result-card {
        background-color: rgba(30, 41, 59, 0.7);
        padding: 15px;
        border-radius: 12px;
        border-left: 4px solid #3b82f6;
        margin-bottom: 15px;
        font-size: 0.9rem;
    }
    .source-badge {
        background-color: #3b82f6;
        color: white;
        padding: 2px 8px;
        border-radius: 5px;
        font-size: 0.7rem;
        font-weight: bold;
    }
    .rank-badge {
        background-color: #8b5cf6;
        color: white;
        padding: 2px 8px;
        border-radius: 5px;
        font-size: 0.7rem;
    }
    .confidence-badge {
        background-color: #10b981;
        color: white;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: bold;
        margin-bottom: 10px;
        display: inline-flex;
        align-items: center;
        gap: 5px;
        border: 1px solid rgba(255,255,255,0.1);
    }
    </style>
""", unsafe_allow_html=True)

# --- Session State ---
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- Sidebar ---
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2103/2103633.png", width=80)
    st.title("TechBot Settings")
    
    selected_source = st.selectbox("Search Source", ["All", "stackoverflow", "reddit"])
    n_results = st.slider("Max Results", 1, 10, 5)
    
    st.markdown("---")
    if st.button("Clear Chat History"):
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.markdown("### System Status")
    try:
        status_res = requests.get("http://127.0.0.1:8000/status", timeout=5).json()
        st.success(f"Backend: Online")
        st.info(f"Database: {status_res['database']} docs")
    except Exception as e:
        st.error(f"Backend: Offline")
        st.caption(f"Error: {e}")

# --- Header ---
st.markdown("<h1 style='text-align: center; color: #3b82f6;'>🤖 Tech Community QA Bot</h1>", unsafe_allow_html=True)

# --- Chat Interface ---
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "assistant" and message.get("confidence"):
            st.markdown(f"""<div class="confidence-badge">🟢 Confidence: {message['confidence']}%</div>""", unsafe_allow_html=True)
        st.markdown(message["content"])
        if "sources" in message and message["sources"]:
            with st.expander("View Sources"):
                for s in message["sources"]:
                    import html
                    snippet = html.escape(s['document'][:250])
                    url = s['metadata'].get('url', '')
                    title = html.escape(s['metadata'].get('title', 'No Title'))
                    source = s['metadata']['source'].upper()
                    rank = s['rank_score']
                    st.markdown(f"""
                    <div class="result-card">
                        <div style="display: flex; justify-content: space-between;">
                            <span class="source-badge">{source}</span>
                            <span class="rank-badge">Rank Score: {rank:.2f}</span>
                        </div>
                        <p style="margin-top:10px;"><b>{title}</b></p>
                        <p style="color: #94a3b8;">{snippet}...</p>
                        <a href="{url}" target="_blank" style="color: #60a5fa;">View Post ↗</a>
                    </div>
                    """, unsafe_allow_html=True)

if prompt := st.chat_input("Ask a technical question..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                payload = {
                    "query": prompt,
                    "source": selected_source,
                    "n_results": n_results,
                    "chat_history": [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[:-1]]
                }
                response = requests.post("http://127.0.0.1:8000/query_stream", json=payload, stream=True)
                if response.status_code == 200:
                    placeholder = st.empty()
                    full_text = ""
                    sources_data = []
                    confidence_score = 0
                    
                    for chunk in response.iter_content(chunk_size=1024, decode_unicode=True):
                        if chunk:
                            full_text += chunk
                            
                            # Check if we hit the sources delimiter
                            if "__SOURCES__" in full_text:
                                text_part, sources_part = full_text.split("__SOURCES__", 1)
                                placeholder.markdown(text_part.strip())
                                if sources_part.strip():
                                    try:
                                        raw_data = json.loads(sources_part.strip())
                                        if isinstance(raw_data, dict):
                                            sources_data = raw_data.get("sources", [])
                                            confidence_score = raw_data.get("confidence", 0)
                                        else:
                                            sources_data = raw_data
                                    except:
                                        pass
                            else:
                                # Add blinking cursor to simulate typing
                                placeholder.markdown(full_text + "▌")
                    
                    # Final update without cursor
                    text_part = full_text.split("__SOURCES__")[0] if "__SOURCES__" in full_text else full_text
                    
                    # If we have confidence, display it above the text
                    if confidence_score:
                        placeholder.markdown(f"""<div class="confidence-badge">🟢 Confidence: {confidence_score}%</div>\n\n{text_part.strip()}""", unsafe_allow_html=True)
                    else:
                        placeholder.markdown(text_part.strip())
                    
                    if sources_data:
                        with st.expander("View Sources"):
                            for s in sources_data:
                                import html
                                snippet = html.escape(s['document'][:250])
                                url = s['metadata'].get('url', '')
                                title = html.escape(s['metadata'].get('title', 'No Title'))
                                source = s['metadata']['source'].upper()
                                rank = s['rank_score']
                                st.markdown(f"""
                                <div class="result-card">
                                    <div style="display: flex; justify-content: space-between;">
                                        <span class="source-badge">{source}</span>
                                        <span class="rank-badge">Rank Score: {rank:.2f}</span>
                                    </div>
                                    <p style="margin-top:10px;"><b>{title}</b></p>
                                    <p style="color: #94a3b8;">{snippet}...</p>
                                    <a href="{url}" target="_blank" style="color: #60a5fa;">View Post ↗</a>
                                </div>
                                """, unsafe_allow_html=True)
                    
                    st.session_state.messages.append({
                        "role": "assistant", 
                        "content": text_part.strip(),
                        "sources": sources_data,
                        "confidence": confidence_score
                    })
                else:
                    st.error(f"Error: {response.text}")
            except Exception as e:
                st.error(f"Connection Error: {e}")
