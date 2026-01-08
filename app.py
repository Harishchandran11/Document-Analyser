import streamlit as st
from dotenv import load_dotenv
import os
import time
from google.genai.errors import ServerError

# Import modules
from tools.pdf_utils import extract_pdf_text
from agents.tutor_agent import TutorAgent

# Load environment variables
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")

# Initialize Agent
agent = TutorAgent(api_key=API_KEY)

# Streamlit Page Setup
st.set_page_config(page_title="AI Knowledge Evaluator", layout="centered")
st.title("📘 AI Knowledge Evaluation Tutor")
st.write("Upload **any PDF**, answer questions, and get **AI-based evaluation**.")

# -------------------------
# Step 1: Upload PDF
# -------------------------
uploaded_pdf = st.file_uploader("📤 Upload a PDF", type=["pdf"])

if uploaded_pdf:
    pdf_text = extract_pdf_text(uploaded_pdf)
    st.success("PDF uploaded successfully!")

    # -------------------------
    # Step 2: Extract Questions
    # -------------------------
    if "questions" not in st.session_state:
        with st.spinner("Extracting questions..."):
            questions_text = agent.extract_questions(pdf_text)
            questions = [
                line.strip()
                for line in questions_text.split("\n")
                if line.strip() and line.strip()[0].isdigit()
            ]
            st.session_state.questions = questions
            st.session_state.answers = {}

    # -------------------------
    # Step 3: Answer Questions
    # -------------------------
    st.subheader("📝 Answer the Questions")
    for i, question in enumerate(st.session_state.questions):
        st.markdown(f"**{question}**")
        st.session_state.answers[question] = st.text_area(
            f"Your answer {i+1}", key=f"answer_{i}"
        )

    # -------------------------
    # Step 4: Analyze Answers
    # -------------------------
    if st.button("📊 Analyze My Answers"):
        st.subheader("📈 Evaluation Results")
        total_score, results = 0, []

        with st.spinner("Evaluating..."):
            for question, student_answer in st.session_state.answers.items():
                if not student_answer.strip():
                    continue
                try:
                    eval_res = agent.evaluate_answer(
                        pdf_text, question, student_answer
                    )
                    eval_text = eval_res.text
                    results.append(eval_text)

                    for line in eval_text.splitlines():
                        if line.lower().startswith("score"):
                            digits = "".join(filter(str.isdigit, line))
                            if digits:
                                total_score += int(digits)
                            break
                except ServerError:
                    st.warning("⚠️ AI busy. Retrying...")
                    time.sleep(2)

        if results:
            st.success(
                f"🎯 Overall Performance: **{total_score // len(results)}%**"
            )
            for idx, res in enumerate(results, start=1):
                st.markdown(f"### Question {idx} Evaluation")
                parts = res.split("Supporting Notes")
                st.write(parts[0])
                if len(parts) > 1:
                    with st.expander("📚 Supporting Notes"):
                        st.write(parts[1])

    # -------------------------
    # Step 5: MCQ Section
    # -------------------------
    st.divider()
    st.subheader("🧪 MCQ Test (Based on PDF Notes)")

    if st.button("🎯 Generate MCQs"):
     with st.spinner("Generating MCQs..."):
        try:
            mcq_text = agent.generate_mcqs(pdf_text, num_questions=10)
            st.session_state.mcqs_raw = mcq_text
            st.session_state.mcqs_ready = True
        except ServerError:
            st.error("⚠️ AI model is busy right now. Please try again in a moment.")
            time.sleep(2)


    # -------------------------
    # MCQ Parser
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
                questions.append(
                    {
                        "question": question,
                        "options": options,
                        "answer": correct,
                    }
                )

        return questions

    # -------------------------
    # Show MCQs + Submit Button
    # -------------------------
    if st.session_state.get("mcqs_ready"):
        mcqs = parse_mcqs(st.session_state.mcqs_raw)
        st.session_state.mcq_answers = {}

        for idx, mcq in enumerate(mcqs):
            st.markdown(f"**Q{idx+1}. {mcq['question']}**")
            choice = st.radio(
                "Select an option:",
                list(mcq["options"].keys()),
                format_func=lambda x: f"{x}) {mcq['options'][x]}",
                key=f"mcq_{idx}",
                index=None   #  NO SELECTION
)

            st.session_state.mcq_answers[idx] = choice

        # Submit button appears ONLY after MCQs are shown
        if st.button("✅ Submit MCQ Test"):
            score = 0
            st.subheader("📊 MCQ Results")

            for idx, mcq in enumerate(mcqs):
                user_ans = st.session_state.mcq_answers.get(idx)
                correct_ans = mcq["answer"]

                if user_ans == correct_ans:
                    st.success(f"Q{idx+1}: Correct ✅")
                    score += 1
                else:
                    st.error(
                        f"Q{idx+1}: Incorrect ❌ | Correct Answer: {correct_ans}"
                    )

            st.divider()
            st.markdown(
                f"### 🎯 **Final Score: {score} / {len(mcqs)}**"
            )
