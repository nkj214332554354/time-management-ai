import streamlit as st
import sqlite3
import pandas as pd
import datetime
import bcrypt
import random

# ---------------- SETTINGS ----------------
OPENAI_API_KEY = "your_api_key_here"  # add your key

# ---------------- UI CONFIG ----------------
st.set_page_config(page_title="AI Productivity System", page_icon="⚡", layout="wide")

st.markdown("""
<style>
body {
    background: linear-gradient(135deg, #020617, #0f172a);
    color: #e2e8f0;
}
.stMetric {
    background: linear-gradient(145deg, #1e293b, #0f172a);
    padding: 15px;
    border-radius: 15px;
}
.stButton>button {
    background: linear-gradient(90deg, #38bdf8, #6366f1);
    color: white;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("time_ai.db", check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password BLOB)''')

c.execute('''CREATE TABLE IF NOT EXISTS activities (
    username TEXT, date TEXT, activity TEXT,
    time_spent REAL, category TEXT)''')

c.execute('''CREATE TABLE IF NOT EXISTS goals (
    username TEXT PRIMARY KEY, daily_goal REAL)''')

conn.commit()

# ---------------- AUTH ----------------
def hash_password(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt())

def check_password(p, h):
    return bcrypt.checkpw(p.encode(), h)

def signup(u, p):
    try:
        c.execute("INSERT INTO users VALUES (?, ?)", (u, hash_password(p)))
        conn.commit()
        return True
    except:
        return False

def login(u, p):
    c.execute("SELECT password FROM users WHERE username=?", (u,))
    r = c.fetchone()
    return r and check_password(p, r[0])

# ---------------- DATA ----------------
def add_activity(u, a, t, c1):
    d = str(datetime.date.today())
    c.execute("INSERT INTO activities VALUES (?, ?, ?, ?, ?)", (u, d, a, t, c1))
    conn.commit()

def get_data(u):
    return pd.read_sql_query("SELECT * FROM activities WHERE username=?", conn, params=(u,))

# ---------------- GOALS ----------------
def set_goal(u, g):
    c.execute("INSERT OR REPLACE INTO goals VALUES (?, ?)", (u, g))
    conn.commit()

def get_goal(u):
    c.execute("SELECT daily_goal FROM goals WHERE username=?", (u,))
    r = c.fetchone()
    return r[0] if r else 5.0

# ---------------- INSIGHTS ----------------
def generate_insights(df):
    if df.empty:
        return "No data yet."

    df["date"] = pd.to_datetime(df["date"])
    df["week"] = df["date"].dt.isocalendar().week

    cw = df["week"].max()
    lw = cw - 1

    cur = df[df["week"] == cw]["time_spent"].sum()
    last = df[df["week"] == lw]["time_spent"].sum()

    return f"📊 This week: {cur:.2f} hrs | Last: {last:.2f} hrs | Growth: {cur-last:.2f} hrs"

# ---------------- STREAK ----------------
def streak(df):
    if df.empty:
        return 0
    df["date"] = pd.to_datetime(df["date"])
    days = sorted(df["date"].dt.date.unique(), reverse=True)
    s, today = 0, datetime.date.today()
    for i, d in enumerate(days):
        if d == today - datetime.timedelta(days=i):
            s += 1
        else:
            break
    return s

# ---------------- CHATBOT ----------------
def smart_reply():
    return random.choice([
        "Stay consistent.", "Focus on your goals.",
        "Reduce distractions.", "You are improving.",
        "Keep pushing forward."
    ])

def chatbot(user_input, df):
    if OPENAI_API_KEY != "your_api_key_here":
        try:
            from openai import OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY)

            prompt = f"{df.tail(10)}\nUser: {user_input}\nAdvice:"
            res = client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[{"role": "user", "content": prompt}]
            )
            return res.choices[0].message.content
        except:
            return "AI error."

    if "progress" in user_input.lower():
        return generate_insights(df)

    return smart_reply()

# ---------------- UI ----------------
st.title("⚡ AI Productivity System")
st.caption("Track → Analyze → Improve")

menu = ["Login", "Signup"]
choice = st.sidebar.selectbox("Menu", menu)

if "user" not in st.session_state:
    st.session_state.user = None

# SIGNUP
if choice == "Signup":
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Signup"):
        st.success("Created!") if signup(u, p) else st.error("Exists")

# LOGIN
elif choice == "Login":
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Login"):
        if login(u, p):
            st.session_state.user = u
            st.success("Welcome!")
        else:
            st.error("Wrong")

# MAIN
if st.session_state.user:
    df = get_data(st.session_state.user)

    # GOAL
    st.sidebar.subheader("🎯 Goal")
    g = get_goal(st.session_state.user)
    new_g = st.sidebar.number_input("Set Goal", 0.0, 24.0, g)
    if st.sidebar.button("Save Goal"):
        set_goal(st.session_state.user, new_g)
    goal = get_goal(st.session_state.user)

    today = str(datetime.date.today())
    td = df[df["date"] == today]
    study = td[td["category"] == "Study"]["time_spent"].sum()

    st.sidebar.progress(min(study/goal, 1.0))
    st.sidebar.write(f"{study:.2f}/{goal} hrs")

    # METRICS
    c1, c2, c3 = st.columns(3)
    c1.metric("Total", df["time_spent"].sum() if not df.empty else 0)
    c2.metric("Streak", streak(df))
    c3.metric("Entries", len(df))

    if not df.empty:
        st.info(generate_insights(df))

    tab1, tab2, tab3 = st.tabs(["Add", "Dashboard", "Chat"])

    with tab1:
        a = st.text_input("Activity")
        t = st.number_input("Hours", 0.0)
        cat = st.selectbox("Category", ["Study", "Work", "Waste"])
        if st.button("Save"):
            add_activity(st.session_state.user, a, t, cat)

    with tab2:
        if not df.empty:
            st.dataframe(df)
            st.bar_chart(df.groupby("category")["time_spent"].sum())
            st.line_chart(df.groupby("date")["time_spent"].sum())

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
            st.markdown(f"<div style='text-align:{align}; background:#1e293b; padding:10px; border-radius:10px; margin:5px'>{m}</div>", unsafe_allow_html=True)
