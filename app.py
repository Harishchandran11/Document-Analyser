import streamlit as st
from dotenv import load_dotenv
import os
import time
from google.genai.errors import ServerError

# Import modules
from tools.pdf_utils import extract_pdf_sections
from agents.tutor_agent import TutorAgent
from analytics.performance_charts import show_performance_charts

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
# Helper: MCQ Parser
# -------------------------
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
    st.success("PDF uploaded successfully!")

    # -------------------------
    # Extract sections
    # -------------------------
    with st.spinner("Analyzing PDF sections..."):
        sections = extract_pdf_sections(uploaded_pdf)

    # -------------------------
    # Extract descriptive questions per section
    # -------------------------
    if "questions" not in st.session_state:
        with st.spinner("Extracting questions from sections..."):
            section_questions = {}

            for section, content_lines in sections.items():
                text_block = "\n".join(content_lines)
                questions = agent.extract_questions_per_section(text_block)

                filtered = [
                    q.strip() for q in questions
                    if len(q.strip()) > 5 and not q.lower().startswith("here are")
                ]
                section_questions[section] = filtered

            # Select questions
            st.session_state.questions = agent.select_questions_proportionally(
                section_questions,
                max_questions=20
            )
            st.session_state.answers = {}

            # 🔑 Question → Topic mapping (for analytics)
            question_topic_map = {}
            for section, qs in section_questions.items():
                for q in qs:
                    question_topic_map[q] = section

            st.session_state.question_topics = question_topic_map

    # -------------------------
    # Tabs
    # -------------------------
    tab1, tab2 = st.tabs(["✍️ Descriptive Evaluation", "🧪 MCQ Test"])

    # ======================================================
    # TAB 1 — DESCRIPTIVE
    # ======================================================
    with tab1:
        st.subheader("📝 Answer the Questions")

        pdf_text = "\n".join([line for lines in sections.values() for line in lines])

        for q in st.session_state.questions:
            if q not in st.session_state.answers:
                st.session_state.answers[q] = ""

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
                            "is_correct": score_value >= 50
                        })

                    except ServerError:
                        st.warning("⚠️ AI busy. Retrying...")
                        time.sleep(2)

            if results:
                st.success(f"🎯 Overall Performance: **{total_score // len(results)}%**")

                for i, res in enumerate(results, 1):
                    st.markdown(f"### Question {i}")
                    parts = res.split("Supporting Notes")
                    st.write(parts[0])
                    if len(parts) > 1:
                        with st.expander("📚 Supporting Notes"):
                            st.write(parts[1])

                st.divider()
                st.subheader("📊 Descriptive Performance Analytics")
                show_performance_charts(analytics_data)

    # ======================================================
    # TAB 2 — MCQ TEST
    # ======================================================
    with tab2:
        st.subheader("🧪 MCQ Test (Based on PDF)")

        pdf_text = "\n".join([line for lines in sections.values() for line in lines])
        word_count = len(pdf_text.split())
        mcq_count = min(30, max(5, word_count // 300))

        if st.button("🎯 Generate MCQs"):
            with st.spinner("Generating MCQs..."):
                mcq_text = agent.generate_mcqs(pdf_text, mcq_count)
                st.session_state.mcqs = parse_mcqs(mcq_text)
                st.session_state.mcq_answers = {}

        if "mcqs" in st.session_state and st.session_state.mcqs:
            for i, mcq in enumerate(st.session_state.mcqs):
                st.markdown(f"**Q{i+1}. {mcq['question']}**")

                choice = st.radio(
                    "Select an option:",
                    list(mcq["options"].keys()),
                    format_func=lambda x: f"{x}) {mcq['options'][x]}",
                    key=f"mcq_{i}",
                    index=None
                )
                st.session_state.mcq_answers[i] = choice

            if all(st.session_state.mcq_answers.get(i) is not None for i in range(len(st.session_state.mcqs))):
                if st.button("✅ Submit MCQ Test"):
                    score = 0
                    analytics_data = []

                    st.subheader("📊 MCQ Results")

                    for i, mcq in enumerate(st.session_state.mcqs):
                        is_correct = st.session_state.mcq_answers[i] == mcq["answer"]
                        analytics_data.append({
                            "topic": "MCQ",
                            "is_correct": is_correct
                        })

                        if is_correct:
                            st.success(f"Q{i+1}: Correct ✅")
                            score += 1
                        else:
                            st.error(f"Q{i+1}: Incorrect ❌ | Correct: {mcq['answer']}")

                    st.divider()
                    st.markdown(f"### 🎯 Final Score: **{score} / {len(st.session_state.mcqs)}**")

                    st.divider()
                    show_performance_charts(analytics_data)
            else:
                st.warning("⚠️ Please answer all MCQs before submitting.")
