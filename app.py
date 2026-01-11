import streamlit as st
from dotenv import load_dotenv
import os
import time
import hashlib
from google.genai.errors import ServerError

# Import modules
from tools.pdf_utils import extract_pdf_sections
from agents.tutor_agent import TutorAgent
from analytics.performance_charts import (
    show_descriptive_charts,
    show_mcq_charts
)

# -------------------------
# Setup
# -------------------------
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
agent = TutorAgent(api_key=API_KEY)

st.set_page_config(page_title="AI Knowledge Evaluator", layout="centered")
st.title("📘 AI Knowledge Evaluation Tutor")
st.write("Upload **any PDF**, answer questions, and get **AI-based evaluation**.")

# -------------------------
# Session State Init
# -------------------------
for key in [
    "sections", "questions", "answers", "question_topics",
    "mcqs", "mcq_answers", "pdf_hash", "mcq_submitted"
]:
    if key not in st.session_state:
        st.session_state[key] = None
st.session_state.mcq_submitted = st.session_state.mcq_submitted or False

# -------------------------
# Helpers
# -------------------------
def get_file_hash(file):
    return hashlib.md5(file.getvalue()).hexdigest()

@st.cache_data(show_spinner="Analyzing PDF...")
def extract_sections_cached(file):
    return extract_pdf_sections(file)

def parse_mcqs(mcq_text):
    questions = []
    blocks = mcq_text.split("Q")

    for block in blocks:
        if not block.strip():
            continue

        lines = block.strip().splitlines()
        question = lines[0]
        options = {}
        correct = None

        for line in lines[1:]:
            if line.startswith(("A)", "B)", "C)", "D)")):
                options[line[0]] = line[3:].strip()
            elif line.lower().startswith("answer"):
                correct = line.split(":")[1].strip()

        if options and correct:
            questions.append({
                "question": question,
                "options": options,
                "answer": correct
            })

    return questions

# -------------------------
# Upload PDF
# -------------------------
uploaded_pdf = st.file_uploader("📤 Upload a PDF", type=["pdf"])

if uploaded_pdf:
    file_hash = get_file_hash(uploaded_pdf)

    # Reset state if PDF changes
    if st.session_state.pdf_hash != file_hash:
        st.session_state.pdf_hash = file_hash
        st.session_state.questions = None
        st.session_state.answers = {}
        st.session_state.question_topics = None
        st.session_state.mcqs = None
        st.session_state.mcq_answers = {}
        st.session_state.mcq_submitted = False

    st.success("PDF uploaded successfully!")

    # -------------------------
    # Extract sections (cached)
    # -------------------------
    sections = extract_sections_cached(uploaded_pdf)
    st.session_state.sections = sections
    pdf_text = "\n".join([line for lines in sections.values() for line in lines])

    # -------------------------
    # Button-controlled descriptive question extraction
    # -------------------------
    if st.session_state.questions is None:
        if st.button("🧠 Extract Descriptive Questions"):
            with st.spinner("Extracting questions..."):
                section_questions = {}
                for section, content_lines in sections.items():
                    text_block = "\n".join(content_lines)
                    try:
                        questions = agent.extract_questions_per_section(text_block)
                    except Exception:
                        st.error("⚠️ Gemini quota exhausted. Please try again later.")
                        break

                    filtered = [
                        q.strip() for q in questions
                        if len(q.strip()) > 5 and not q.lower().startswith("here are")
                    ]
                    section_questions[section] = filtered

                st.session_state.questions = agent.select_questions_proportionally(
                    section_questions,
                    max_questions=20
                )
                st.session_state.answers = {}

                topic_map = {}
                for section, qs in section_questions.items():
                    for q in qs:
                        topic_map[q] = section

                st.session_state.question_topics = topic_map

    # -------------------------
    # Tabs
    # -------------------------
    tab1, tab2 = st.tabs(["✍️ Descriptive Evaluation", "🧪 MCQ Test"])

    # ======================================================
    # TAB 1 — DESCRIPTIVE
    # ======================================================
    with tab1:
        if st.session_state.questions:
            st.subheader("📝 Answer the Questions")
            for q in st.session_state.questions:
                st.session_state.answers.setdefault(q, "")

            for i, q in enumerate(st.session_state.questions):
                st.markdown(f"**Q{i+1}. {q}**")
                st.session_state.answers[q] = st.text_area(
                    f"Your answer {i+1}",
                    value=st.session_state.answers[q],
                    key=f"desc_{i}"
                )

            if st.button("📊 Analyze My Answers"):
                total_score = 0
                results = []
                analytics_data = []

                with st.spinner("Evaluating..."):
                    for q, ans in st.session_state.answers.items():
                        if not ans.strip():
                            continue

                        topic = st.session_state.question_topics.get(q, "General")
                        try:
                            res = agent.evaluate_answer(pdf_text, q, ans).text
                            results.append(res)

                            # Score parsing (supports multi-line)
                            score_value = 0
                            for line in res.splitlines():
                                if line.lower().startswith("score"):
                                    digits = "".join(filter(str.isdigit, line))
                                    if digits:
                                        score_value = int(digits)
                                        total_score += score_value
                                    break

                            analytics_data.append({
                                "topic": topic,
                                "score": score_value
                            })
                        except ServerError:
                            st.warning("⚠️ AI busy. Please retry later.")
                            break

                if results:
                    st.success(f"🎯 Overall Performance: **{total_score // len(results)}%**")

                    # -------------------------
                    # Supporting Notes restored
                    # -------------------------
                    for i, res in enumerate(results, 1):
                        st.markdown(f"### Question {i}")
                        parts = res.split("Supporting Notes")
                        st.write(parts[0])
                        if len(parts) > 1:
                            with st.expander("📚 Supporting Notes"):
                                st.write(parts[1])

                    st.divider()
                    show_descriptive_charts(analytics_data)
        else:
            st.info("👆 Click **Extract Descriptive Questions** first.")

    # ======================================================
    # TAB 2 — MCQ TEST
    # ======================================================
    with tab2:
        st.subheader("🧪 MCQ Test (Based on PDF)")
        word_count = len(pdf_text.split())
        mcq_count = min(30, max(5, word_count // 300))

        # Generate MCQs
        if st.button("🎯 Generate MCQs"):
            with st.spinner("Generating MCQs..."):
                try:
                    mcq_text = agent.generate_mcqs(pdf_text, mcq_count)
                    st.session_state.mcqs = parse_mcqs(mcq_text)
                    st.session_state.mcq_answers = {}
                    st.session_state.mcq_submitted = False
                except Exception:
                    st.error("⚠️ API limit reached. Please wait and retry.")

        # Show MCQs
        if st.session_state.mcqs:
            for i, mcq in enumerate(st.session_state.mcqs):
                st.markdown(f"**Q{i+1}. {mcq['question']}**")
                st.session_state.mcq_answers[i] = st.radio(
                    "Select an option:",
                    list(mcq["options"].keys()),
                    format_func=lambda x: f"{x}) {mcq['options'][x]}",
                    key=f"mcq_{i}",
                    index=None
                )

            # Submit button
            if st.button("✅ Submit MCQ Test"):
                if not all(
                    st.session_state.mcq_answers.get(i) is not None
                    for i in range(len(st.session_state.mcqs))
                ):
                    st.warning("⚠️ Please answer all MCQs before submitting.")
                else:
                    st.session_state.mcq_submitted = True

            # Results (only after submit)
            if st.session_state.mcq_submitted:
                score = 0
                analytics_data = []
                detailed_results = []

                st.subheader("📊 MCQ Results")
                for i, mcq in enumerate(st.session_state.mcqs):
                    user_answer = st.session_state.mcq_answers[i]
                    correct_answer = mcq["answer"]
                    is_correct = user_answer == correct_answer

                    analytics_data.append({
                        "topic": "MCQ",
                        "is_correct": is_correct
                    })

                    detailed_results.append({
                        "question": mcq["question"],
                        "user": user_answer,
                        "correct": correct_answer,
                        "options": mcq["options"],
                        "is_correct": is_correct
                    })

                    score += int(is_correct)

                # Overall score
                st.markdown(f"### 🎯 Final Score: **{score} / {len(st.session_state.mcqs)}**")
                st.markdown(f"**Accuracy:** {int((score / len(st.session_state.mcqs)) * 100)}%")

                # Detailed Review
                st.divider()
                st.subheader("✅ Correct Answers Review")
                for i, item in enumerate(detailed_results, 1):
                    st.markdown(f"**Q{i}. {item['question']}**")
                    user_text = f"{item['user']}) {item['options'][item['user']]}"
                    correct_text = f"{item['correct']}) {item['options'][item['correct']]}"
                    if item["is_correct"]:
                        st.success(f"✔ Your answer: {user_text}")
                    else:
                        st.error(f"✘ Your answer: {user_text}")
                        st.success(f"✔ Correct answer: {correct_text}")

                st.divider()
                st.subheader("📊 MCQ Performance Analytics")
                show_mcq_charts(analytics_data)
