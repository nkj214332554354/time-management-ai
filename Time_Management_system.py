import streamlit as st
import sqlite3
import pandas as pd
import datetime
import bcrypt
import random
import os
import time

# ---------------- CONFIG ----------------
st.set_page_config(page_title="Smart Productivity System", layout="wide")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# ---------------- STYLE ----------------
st.markdown("""
<style>
body { background-color: #0f172a; color: white; }
.stButton>button {
    background: linear-gradient(90deg, #6366f1, #22c55e);
    color: white;
    border-radius: 8px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DB ----------------
conn = sqlite3.connect("smart.db", check_same_thread=False)
c = conn.cursor()

c.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password BLOB)")
c.execute("CREATE TABLE IF NOT EXISTS tasks (username TEXT, date TEXT, task TEXT, hours REAL, category TEXT)")
conn.commit()

# ---------------- AUTH ----------------
def hash_pass(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt())

def signup(u, p):
    try:
        c.execute("INSERT INTO users VALUES (?,?)", (u, hash_pass(p)))
        conn.commit()
        return True
    except:
        return False

def login(u, p):
    c.execute("SELECT password FROM users WHERE username=?", (u,))
    r = c.fetchone()
    return r and bcrypt.checkpw(p.encode(), r[0])

# ---------------- DATA ----------------
def add_task(u, task, hrs, cat):
    d = str(datetime.date.today())
    c.execute("INSERT INTO tasks VALUES (?,?,?,?,?)", (u, d, task, hrs, cat))
    conn.commit()

def get_tasks(u):
    return pd.read_sql("SELECT * FROM tasks WHERE username=?", conn, params=(u,))

# ---------------- LOGIC ----------------
def productivity(df):
    if df.empty: return 0
    total = df["hours"].sum()
    good = df[df["category"] != "Waste"]["hours"].sum()
    return (good / total) * 100 if total else 0

def daily_summary(df):
    today = str(datetime.date.today())
    td = df[df["date"] == today]
    return td["hours"].sum()

def insight(score):
    if score < 40: return "⚠️ Low productivity. Reduce distractions."
    if score < 70: return "👍 Good progress. Improve consistency."
    return "🔥 Excellent discipline!"

# ---------------- CHAT ----------------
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
    return random.choice([
        "Stay focused.",
        "Keep working.",
        "Avoid distractions.",
        "Consistency wins."
    ])

# ---------------- SESSION ----------------
if "user" not in st.session_state:
    st.session_state.user = None

# ---------------- SIDEBAR ----------------
menu = st.sidebar.radio("Navigation", ["Login", "Signup", "Dashboard", "Tasks", "Focus Timer", "Chat"])

# ---------------- AUTH UI ----------------
if menu == "Signup":
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Create Account"):
        st.success("Account created") if signup(u, p) else st.error("User exists")

elif menu == "Login":
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Login"):
        if login(u, p):
            st.session_state.user = u
            st.success("Logged in")
        else:
            st.error("Invalid credentials")

# ---------------- MAIN APP ----------------
if st.session_state.user:

    df = get_tasks(st.session_state.user)
    score = productivity(df)

    # ---------------- DASHBOARD ----------------
    if menu == "Dashboard":
        st.title("📊 Productivity Dashboard")

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Hours", round(df["hours"].sum(),2) if not df.empty else 0)
        c2.metric("Today", round(daily_summary(df),2))
        c3.metric("Productivity %", f"{score:.1f}%")

        st.success(insight(score))

        if not df.empty:
            st.subheader("Category Analysis")
            st.bar_chart(df.groupby("category")["hours"].sum())

            st.subheader("Daily Trend")
            st.line_chart(df.groupby("date")["hours"].sum())

    # ---------------- TASKS ----------------
    elif menu == "Tasks":
        st.title("📝 Task Manager")

        t = st.text_input("Task")
        h = st.number_input("Hours", 0.0)
        cat = st.selectbox("Category", ["Study", "Work", "Waste"])

        if st.button("Add Task"):
            add_task(st.session_state.user, t, h, cat)
            st.success("Task added")

        if not df.empty:
            st.dataframe(df)

    # ---------------- FOCUS TIMER ----------------
    elif menu == "Focus Timer":
        st.title("⏱ Focus Timer (Pomodoro)")

        minutes = st.slider("Set Minutes", 1, 60, 25)

        if st.button("Start Timer"):
            for i in range(minutes * 60):
                time.sleep(1)
                st.write(f"⏳ {minutes*60 - i} sec left")
            st.success("Session Complete!")

    # ---------------- CHAT ----------------
    elif menu == "Chat":
        st.title("🤖 Assistant")

        msg = st.text_input("Ask something")

        if st.button("Send"):
            st.write("AI:", chatbot(msg, df))
