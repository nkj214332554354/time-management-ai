import streamlit as st
import sqlite3
import pandas as pd
import datetime
import bcrypt
import random

# ---------------- SETTINGS ----------------
USE_AI = False
OPENAI_API_KEY = "your_api_key_here"

if USE_AI:
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)

# ---------------- UI CONFIG ----------------
st.set_page_config(page_title="AI Productivity System", page_icon="⚡", layout="wide")

# Premium UI
st.markdown("""
<style>
body {
    background: linear-gradient(135deg, #0f172a, #1e293b);
    color: white;
}
.stMetric {
    background: rgba(255,255,255,0.05);
    padding: 15px;
    border-radius: 15px;
}
.stButton>button {
    background: linear-gradient(90deg, #22c55e, #16a34a);
    color: white;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("time_ai.db", check_same_thread=False)
c = conn.cursor()

c.execute('''
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password BLOB
)
''')

c.execute('''
CREATE TABLE IF NOT EXISTS activities (
    username TEXT,
    date TEXT,
    activity TEXT,
    time_spent REAL,
    category TEXT
)
''')
conn.commit()

# ---------------- AUTH ----------------
def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt())

def check_password(password, hashed):
    return bcrypt.checkpw(password.encode(), hashed)

def signup(username, password):
    try:
        c.execute("INSERT INTO users VALUES (?, ?)", (username, hash_password(password)))
        conn.commit()
        return True
    except:
        return False

def login(username, password):
    c.execute("SELECT password FROM users WHERE username=?", (username,))
    result = c.fetchone()
    return result and check_password(password, result[0])

# ---------------- DATA ----------------
def add_activity(username, activity, time_spent, category):
    date = str(datetime.date.today())
    c.execute("INSERT INTO activities VALUES (?, ?, ?, ?, ?)",
              (username, date, activity, time_spent, category))
    conn.commit()

def get_data(username):
    return pd.read_sql_query(
        "SELECT * FROM activities WHERE username=?",
        conn,
        params=(username,)
    )

# ---------------- INSIGHTS ----------------
def generate_insights(df):
    if df.empty:
        return "No data yet."

    df["date"] = pd.to_datetime(df["date"])
    df["week"] = df["date"].dt.isocalendar().week

    current_week = df["week"].max()
    last_week = current_week - 1

    current = df[df["week"] == current_week]["time_spent"].sum()
    last = df[df["week"] == last_week]["time_spent"].sum()

    growth = current - last

    study = df[df["category"] == "Study"]["time_spent"].sum()
    waste = df[df["category"] == "Waste"]["time_spent"].sum()

    return f"""
📊 Weekly Report  
This Week: {current:.2f} hrs  
Last Week: {last:.2f} hrs  
Growth: {growth:.2f} hrs  

Study: {study:.2f} hrs | Waste: {waste:.2f} hrs  
"""

# ---------------- STREAK ----------------
def calculate_streak(df):
    if df.empty:
        return 0

    df["date"] = pd.to_datetime(df["date"])
    days = sorted(df["date"].dt.date.unique(), reverse=True)

    streak = 0
    today = datetime.date.today()

    for i, day in enumerate(days):
        if day == today - datetime.timedelta(days=i):
            streak += 1
        else:
            break

    return streak

# ---------------- CHATBOT ----------------
def smart_reply():
    replies = [
        "Consistency beats intensity.",
        "Stay focused and disciplined.",
        "Small steps daily lead to big results.",
        "Avoid distractions and stay sharp.",
        "Track → Analyze → Improve.",
        "You’re doing better than yesterday.",
        "Focus on deep work sessions."
    ]
    return random.choice(replies)

def chatbot_response(user_input, df):
    if USE_AI and OPENAI_API_KEY != "your_api_key_here":
        try:
            prompt = f"{df.tail(10)}\nUser: {user_input}"
            response = client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[{"role": "user", "content": prompt}]
            )
            return response.choices[0].message.content
        except:
            return "AI not available."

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
    st.subheader("Create Account")
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")

    if st.button("Signup"):
        st.success("Account created!") if signup(u, p) else st.error("Username exists")

# LOGIN
elif choice == "Login":
    st.subheader("Login")
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")

    if st.button("Login"):
        if login(u, p):
            st.session_state.user = u
            st.success("Welcome!")
        else:
            st.error("Wrong credentials")

# ---------------- MAIN ----------------
if st.session_state.user:
    st.sidebar.success(f"Logged in as {st.session_state.user}")

    df = get_data(st.session_state.user)

    # GOAL
    st.sidebar.subheader("🎯 Daily Goal")
    goal = st.sidebar.number_input("Study Goal", 0.0, 24.0, 5.0)

    today = str(datetime.date.today())
    today_data = df[df["date"] == today]

    today_study = today_data[today_data["category"] == "Study"]["time_spent"].sum()
    progress = min(today_study / goal, 1.0) if goal > 0 else 0

    st.sidebar.progress(progress)
    st.sidebar.write(f"{today_study:.2f}/{goal} hrs")

    # METRICS
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Hours", df["time_spent"].sum() if not df.empty else 0)
    col2.metric("Streak 🔥", calculate_streak(df))
    col3.metric("Entries", len(df))

    # AI Insight
    if not df.empty:
        st.info("🧠 " + generate_insights(df))

    tab1, tab2, tab3 = st.tabs(["➕ Add", "📊 Dashboard", "🤖 Chat"])

    # ADD
    with tab1:
        act = st.text_input("Activity")
        time = st.number_input("Hours", 0.0)
        cat = st.selectbox("Category", ["Study", "Work", "Waste", "Other"])

        if st.button("Save"):
            add_activity(st.session_state.user, act, time, cat)
            st.success("Saved!")

    # DASHBOARD
    with tab2:
        if not df.empty:
            st.dataframe(df)
            st.bar_chart(df.groupby("category")["time_spent"].sum())
            st.line_chart(df.groupby("date")["time_spent"].sum())

            if st.button("📊 Daily Report"):
                total = today_data["time_spent"].sum()
                waste = today_data[today_data["category"] == "Waste"]["time_spent"].sum()

                st.write(f"Total: {total} hrs | Waste: {waste} hrs")

                if waste > today_study:
                    st.warning("Reduce distractions!")
                else:
                    st.success("Great productivity!")
        else:
            st.write("No data yet.")

    # CHAT UI
    with tab3:
        st.subheader("🤖 AI Assistant")

        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        user_msg = st.text_input("Type your message")

        if st.button("Send"):
            reply = chatbot_response(user_msg, df)
            st.session_state.chat_history.append(("You", user_msg))
            st.session_state.chat_history.append(("AI", reply))

        for sender, msg in st.session_state.chat_history:
            align = "right" if sender == "You" else "left"
            color = "#22c55e" if sender == "You" else "#1e293b"
            st.markdown(f"<div style='text-align:{align}; background:{color}; padding:10px; border-radius:10px; margin:5px'>{msg}</div>", unsafe_allow_html=True)
