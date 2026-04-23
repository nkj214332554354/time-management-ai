import streamlit as st
import sqlite3
import pandas as pd
import datetime
import bcrypt
import random
import os

# ---------------- SETTINGS ----------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

st.set_page_config(page_title="AI Productivity System", layout="wide")

# ---------------- STYLING ----------------
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {
    background: linear-gradient(135deg, #020617, #0f172a);
    color: white;
}
.stButton>button {
    background: linear-gradient(90deg, #38bdf8, #6366f1);
    color: white;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("app.db", check_same_thread=False)
c = conn.cursor()

c.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password BLOB)")
c.execute("CREATE TABLE IF NOT EXISTS activities (username TEXT, date TEXT, activity TEXT, time REAL, category TEXT)")
conn.commit()

# ---------------- AUTH ----------------
def hash_pass(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt())

def check_pass(p, h):
    return bcrypt.checkpw(p.encode(), h)

def signup(u, p):
    try:
        c.execute("INSERT INTO users VALUES (?, ?)", (u, hash_pass(p)))
        conn.commit()
        return True
    except:
        return False

def login(u, p):
    c.execute("SELECT password FROM users WHERE username=?", (u,))
    r = c.fetchone()
    return r and check_pass(p, r[0])

# ---------------- DATA ----------------
def add_data(u, act, t, cat):
    d = str(datetime.date.today())
    c.execute("INSERT INTO activities VALUES (?, ?, ?, ?, ?)", (u, d, act, t, cat))
    conn.commit()

def get_data(u):
    return pd.read_sql("SELECT * FROM activities WHERE username=?", conn, params=(u,))

# ---------------- LOGIC ----------------
def productivity(df):
    if df.empty:
        return 0
    total = df["time"].sum()
    productive = df[df["category"] != "Waste"]["time"].sum()
    return (productive / total) * 100 if total else 0

def streak(df):
    if df.empty:
        return 0
    df["date"] = pd.to_datetime(df["date"])
    days = sorted(df["date"].dt.date.unique(), reverse=True)
    s = 0
    for i, d in enumerate(days):
        if d == datetime.date.today() - datetime.timedelta(days=i):
            s += 1
        else:
            break
    return s

def insights(df):
    score = productivity(df)
    if score < 40:
        return "⚠️ Low productivity. Reduce distractions."
    elif score < 70:
        return "👍 Good progress. Stay consistent."
    else:
        return "🔥 Excellent performance!"

# ---------------- CHATBOT ----------------
def chatbot(msg, df):
    if OPENAI_API_KEY:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY)

            res = client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[{"role": "user", "content": msg}]
            )
            return res.choices[0].message.content
        except:
            pass

    msg = msg.lower()
    if "progress" in msg:
        return insights(df)

    return random.choice([
        "Stay focused.",
        "Keep going.",
        "Avoid distractions.",
        "Small steps daily."
    ])

# ---------------- UI ----------------
st.title("⚡ AI Productivity Dashboard")

menu = ["Login", "Signup"]
choice = st.sidebar.selectbox("Menu", menu)

if "user" not in st.session_state:
    st.session_state.user = None

# SIGNUP
if choice == "Signup":
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Create"):
        st.success("Account created") if signup(u, p) else st.error("User exists")

# LOGIN
elif choice == "Login":
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Login"):
        if login(u, p):
            st.session_state.user = u
            st.success("Welcome")
        else:
            st.error("Invalid")

# MAIN
if st.session_state.user:
    df = get_data(st.session_state.user)

    score = productivity(df)

    # METRICS
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Hours", round(df["time"].sum(), 2) if not df.empty else 0)
    c2.metric("Entries", len(df))
    c3.metric("Streak", streak(df))
    c4.metric("Productivity %", f"{score:.1f}%")

    st.subheader("🤖 AI Insight")
    st.success(insights(df))

    tab1, tab2, tab3 = st.tabs(["Add Task", "Dashboard", "Chat"])

    # ADD TASK
    with tab1:
        act = st.text_input("Activity")
        t = st.number_input("Hours", 0.0)
        cat = st.selectbox("Category", ["Study", "Work", "Waste"])

        if st.button("Add"):
            add_data(st.session_state.user, act, t, cat)
            st.success("Added")

    # DASHBOARD
    with tab2:
        if not df.empty:
            st.dataframe(df)

            st.subheader("Category Analysis")
            st.bar_chart(df.groupby("category")["time"].sum())

            st.subheader("Daily Trend")
            st.line_chart(df.groupby("date")["time"].sum())

    # CHAT
    with tab3:
        if "chat" not in st.session_state:
            st.session_state.chat = []

        msg = st.text_input("Message")

        if st.button("Send"):
            r = chatbot(msg, df)
            st.session_state.chat.append(("You", msg))
            st.session_state.chat.append(("AI", r))

        for s, m in st.session_state.chat:
            align = "right" if s == "You" else "left"
            st.markdown(f"<div style='text-align:{align}; padding:10px'>{m}</div>", unsafe_allow_html=True)
