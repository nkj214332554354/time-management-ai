import streamlit as st
import sqlite3
import pandas as pd
import datetime
import bcrypt

# OPTIONAL AI (PUT YOUR KEY IF YOU HAVE)
USE_AI = False
OPENAI_API_KEY = "your_api_key_here"

if USE_AI:
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)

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
    if result and check_password(password, result[0]):
        return True
    return False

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
def generate_advanced_insights(df):
    if df.empty:
        return "No data yet."

    df["date"] = pd.to_datetime(df["date"])
    df["week"] = df["date"].dt.isocalendar().week

    current_week = df["week"].max()
    last_week = current_week - 1

    current_data = df[df["week"] == current_week]
    last_data = df[df["week"] == last_week]

    current_total = current_data["time_spent"].sum()
    last_total = last_data["time_spent"].sum()

    growth = current_total - last_total

    study = df[df["category"] == "Study"]["time_spent"].sum()
    waste = df[df["category"] == "Waste"]["time_spent"].sum()

    msg = f"""
📊 Weekly Report:
- This week: {current_total} hrs
- Last week: {last_total} hrs
- Growth: {growth} hrs
"""

    if growth > 0:
        msg += "\n🚀 You improved!"
    else:
        msg += "\n⚠️ Try to improve consistency."

    msg += f"\n\nStudy: {study} hrs | Waste: {waste} hrs"

    return msg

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
def chatbot_response(user_input, df):
    if USE_AI:
        prompt = f"""
User data:
{df.tail(20).to_string()}

User: {user_input}
Give helpful productivity insight.
"""
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content

    # fallback
    if "progress" in user_input.lower():
        return generate_advanced_insights(df)

    return "Keep tracking your time. Consistency is key."

# ---------------- UI ----------------
st.set_page_config(page_title="AI Time System", layout="wide")

st.title("⚡ AI Time Management System")

menu = ["Login", "Signup"]
choice = st.sidebar.selectbox("Menu", menu)

if "user" not in st.session_state:
    st.session_state.user = None

# ---------------- SIGNUP ----------------
if choice == "Signup":
    st.subheader("Create Account")
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")

    if st.button("Signup"):
        if signup(u, p):
            st.success("Account created!")
        else:
            st.error("Username exists")

# ---------------- LOGIN ----------------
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

    col1, col2, col3 = st.columns(3)

    # ---- METRICS ----
    total_time = df["time_spent"].sum() if not df.empty else 0
    streak = calculate_streak(df)

    col1.metric("Total Hours", total_time)
    col2.metric("Streak 🔥", streak)
    col3.metric("Entries", len(df))

    tab1, tab2, tab3 = st.tabs(["➕ Add", "📊 Dashboard", "🤖 AI Chat"])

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

            st.subheader("Category Breakdown")
            st.bar_chart(df.groupby("category")["time_spent"].sum())

            st.subheader("Daily Trend")
            daily = df.groupby("date")["time_spent"].sum()
            st.line_chart(daily)

            st.subheader("Insights")
            st.write(generate_advanced_insights(df))
        else:
            st.write("No data yet.")

    # CHAT
    with tab3:
        user_msg = st.text_input("Ask something")

        if st.button("Send"):
            st.write("🤖", chatbot_response(user_msg, df))