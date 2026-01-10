from google import genai
import random


class TutorAgent:
    def __init__(self, api_key):
        self.client = genai.Client(api_key=api_key)
        self.model = "gemini-2.5-flash"

    def extract_questions_per_section(self, section_text):
        """
        Use Gemini to extract exam-style questions from a text section.
        Returns a list of questions.
        """
        prompt = f"""
        Extract ONLY exam-style questions from the following content.
        Number them clearly.

        Content:
        {section_text}
        """

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt
        )

        # Split lines and remove empty lines
        questions = [q.strip() for q in response.text.split("\n") if q.strip()]
        return questions

    def select_questions_proportionally(self, section_questions, max_questions=20):
        """
        section_questions = {
            section_name: [q1, q2, q3]
        }

        Returns a list of selected questions:
        - If total ≤10 → return all
        - If total >10 → sample proportionally across sections (up to max_questions)
        """
        all_questions_count = sum(len(qs) for qs in section_questions.values())

        # Case 1: Small PDF → return all
        if all_questions_count <= 10:
            return [q for qs in section_questions.values() for q in qs]

        # Case 2: Large PDF → proportional sampling
        selected = []
        for section, questions in section_questions.items():
            proportion = len(questions) / all_questions_count
            count = max(1, round(proportion * max_questions))
            sampled = random.sample(questions, min(count, len(questions)))
            selected.extend(sampled)

        # Limit total to max_questions
        return selected[:max_questions]

    def evaluate_answer(self, pdf_text, question, student_answer):
        evaluation_prompt = f"""
        You are an examiner and tutor.
        Use ONLY the following document as reference material:
        {pdf_text}

        Question:
        {question}

        Student Answer:
        {student_answer}

        Respond STRICTLY in this format:
        Score: <number between 0 and 100>%
        Explanation:
        <short explanation>

        Supporting Notes (from the document):
        <relevant notes or say "No relevant notes found in the document">
        """
        response = self.client.models.generate_content(
            model=self.model,
            contents=evaluation_prompt
        )
        return response

    def generate_mcqs(self, pdf_text, num_questions=10):
        prompt = f"""
        From the following document, generate {num_questions} multiple-choice questions (MCQs)
        to test student understanding.

        Rules:
        - Each question must have 4 options (A, B, C, D)
        - Clearly mention the correct answer
        - Use ONLY the document content
        - Keep questions meaningful, not trivial

        STRICT FORMAT:

        Q1. Question text
        A) option
        B) option
        C) option
        D) option
        Answer: B

        Document:
        {pdf_text}
        """

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt
        )
        return response.text
