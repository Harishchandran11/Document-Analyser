import streamlit as st
from dotenv import load_dotenv
import os
import time
import hashlib
from google.genai.errors import ServerError

# Import modules
from tools.pdf_utils import extract_pdf_sections
from agents.tutor_agent import TutorAgent
from analytics.performance_charts import show_descriptive_charts, show_mcq_charts

# -------------------------
# Setup
# -------------------------
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
agent = TutorAgent(api_key=API_KEY)

st.set_page_config(page_title="AI Evaluator", layout="centered")
st.title("📘 AI Evaluation Tutor")
st.write("Upload **any PDF**, answer questions, and get **AI-based evaluation**.")

# -------------------------
# Session State Init
# -------------------------
for key in [
    "sections",
    "questions",
    "answers",
    "question_topics",
    "mcqs",
    "mcq_answers",
    "pdf_hash",
    "mcq_submitted",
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
            questions.append(
                {"question": question, "options": options, "answer": correct}
            )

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
        if st.button("🧠 Extract & Generate Questions"):
            with st.spinner("Analyzing PDF... (Adhering to API Rate Limits)"):
                section_questions = {}

                # We iterate through sections but add a small delay to prevent 429 errors
                for i, (section, content_lines) in enumerate(sections.items()):
                    text_block = "\n".join(content_lines)
                    try:
                        # Extract/Generate questions
                        questions = agent.get_comprehensive_questions(text_block)

                        # IMPORTANT: Wait 4-6 seconds between section requests to respect free-tier limits
                        if len(sections) > 1:
                            time.sleep(6)

                    except Exception as e:
                        if "429" in str(e):
                            st.error(
                                "⚠️ Rate limit reached. The app will use what it has extracted so far."
                            )
                        else:
                            st.error(f"⚠️ Error: {str(e)}")
                        break

                    filtered = [
                        q.strip()
                        for q in questions
                        if len(q.strip()) > 5 and not q.lower().startswith("here are")
                    ]
                    section_questions[section] = filtered

                st.session_state.questions = agent.select_questions_proportionally(
                    section_questions, max_questions=20
                )
                st.session_state.answers = {}

                topic_map = {}
                for section, qs in section_questions.items():
                    for q in qs:
                        topic_map[q] = section

                st.session_state.question_topics = topic_map
                st.rerun()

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
                st.markdown(f"**Q{i + 1}. {q}**")
                st.session_state.answers[q] = st.text_area(
                    f"Your answer {i + 1}",
                    value=st.session_state.answers[q],
                    key=f"desc_{i}",
                )

            if st.button("📊 Analyze My Answers"):
                # 1. Prepare the data for batch processing
                qa_pairs = [
                    (q, ans)
                    for q, ans in st.session_state.answers.items()
                    if ans.strip()
                ]

                if not qa_pairs:
                    st.warning("Please answer at least one question.")
                else:
                    with st.spinner("Batch evaluating all answers (one API call)..."):
                        try:
                            # 2. Single API Call
                            batch_response = agent.evaluate_all_answers(
                                pdf_text, qa_pairs
                            )

                            # 3. Split the response into individual results
                            raw_results = batch_response.split("---ITEM")[1:]

                            results = []
                            analytics_data = []
                            total_score = 0

                            for i, raw_res in enumerate(raw_results):
                                if "---END---" in raw_res:
                                    clean_res = raw_res.split("---END---")[0].strip()
                                else:
                                    clean_res = raw_res.strip()

                                results.append(clean_res)

                                # Parse score for analytics
                                score_value = 0
                                for line in clean_res.splitlines():
                                    if "score" in line.lower():
                                        digits = "".join(filter(str.isdigit, line))
                                        if digits:
                                            score_value = int(digits)
                                            total_score += score_value
                                        break

                                # Find topic
                                q_text = qa_pairs[i][0]
                                topic = st.session_state.question_topics.get(
                                    q_text, "General"
                                )
                                analytics_data.append(
                                    {"topic": topic, "score": score_value}
                                )

                            # Display Results
                            if results:
                                st.success(
                                    f"🎯 Overall Performance: **{total_score // len(results)}%**"
                                )

                                for i, res in enumerate(results, 1):
                                    st.markdown(f"### Question {i}")
                                    parts = res.split("Supporting Notes")
                                    st.write(parts[0])
                                    if len(parts) > 1:
                                        with st.expander("📚 Supporting Notes"):
                                            st.write(parts[1])

                                st.divider()
                                show_descriptive_charts(analytics_data)

                        except Exception as e:
                            st.error(f"⚠️ Evaluation Error: {str(e)}")
        else:
            st.info("👆 Click **Extract & Generate Questions** first.")

    # ======================================================
    # TAB 2 — MCQ TEST
    # ======================================================
    with tab2:
        st.subheader("🧪 MCQ Test (Based on PDF)")

        word_count = len(pdf_text.split())
        page_count = len(sections)
        expected_mcq_count = agent.estimate_mcq_count(pdf_text)

        st.info(
            f"📊 Based on your PDF ({page_count} pages, {word_count:,} words), "
            f"I'll generate **{expected_mcq_count} MCQs**."
        )

        if st.button("🎯 Generate MCQs"):
            with st.spinner("Generating MCQs..."):
                try:
                    mcq_text = agent.generate_mcqs(pdf_text)
                    st.session_state.mcqs = parse_mcqs(mcq_text)
                    st.session_state.mcq_answers = {}
                    st.session_state.mcq_submitted = False

                    if st.session_state.mcqs:
                        st.success(f"✅ Generated {len(st.session_state.mcqs)} MCQs!")
                except Exception as e:
                    st.error(f"⚠️ Error generating MCQs: {str(e)}")

        if st.session_state.mcqs:
            for i, mcq in enumerate(st.session_state.mcqs):
                st.markdown(f"**Q{i + 1}. {mcq['question']}**")
                st.session_state.mcq_answers[i] = st.radio(
                    "Select an option:",
                    list(mcq["options"].keys()),
                    format_func=lambda x: f"{x}) {mcq['options'][x]}",
                    key=f"mcq_{i}",
                    index=None,
                )

            if st.button("✅ Submit MCQ Test"):
                if not all(
                    st.session_state.mcq_answers.get(i) is not None
                    for i in range(len(st.session_state.mcqs))
                ):
                    st.warning("⚠️ Please answer all MCQs before submitting.")
                else:
                    st.session_state.mcq_submitted = True

            if st.session_state.mcq_submitted:
                score = 0
                analytics_data = []
                detailed_results = []

                st.subheader("📊 MCQ Results")
                for i, mcq in enumerate(st.session_state.mcqs):
                    user_answer = st.session_state.mcq_answers[i]
                    correct_answer = mcq["answer"]
                    is_correct = user_answer == correct_answer

                    analytics_data.append({"topic": "MCQ", "is_correct": is_correct})
                    detailed_results.append(
                        {
                            "question": mcq["question"],
                            "user": user_answer,
                            "correct": correct_answer,
                            "options": mcq["options"],
                            "is_correct": is_correct,
                        }
                    )
                    score += int(is_correct)

                st.markdown(
                    f"### 🎯 Final Score: **{score} / {len(st.session_state.mcqs)}**"
                )
                st.markdown(
                    f"**Accuracy:** {int((score / len(st.session_state.mcqs)) * 100)}%"
                )

                st.divider()
                st.subheader("✅ Correct Answers Review")
                for i, item in enumerate(detailed_results, 1):
                    st.markdown(f"**Q{i}. {item['question']}**")


                    user_key = item.get("user")
                    correct_key = item.get("correct")

                    if user_key is not None and user_key in item["options"]:
                        user_text = f"{user_key}) {item['options'][user_key]}"
                    else:
                        user_text = "No answer selected"

                    correct_text = f"{correct_key}) {item['options'][correct_key]}"

                    if item["is_correct"]:
                        st.success(f"✔ Your answer: {user_text}")
                    else:
                        st.error(f"✘ Your answer: {user_text}")
                        st.success(f"✔ Correct answer: {correct_text}")
                st.divider()
                st.subheader("📊 MCQ Performance Analytics")
                show_mcq_charts(analytics_data)
