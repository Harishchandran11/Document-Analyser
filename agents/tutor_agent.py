from google import genai


class TutorAgent:
    def __init__(self, api_key):
        self.client = genai.Client(api_key=api_key)
        self.model = "gemini-2.5-flash"

    def extract_questions(self, pdf_text):
        prompt = f"""
        From the following document, extract ONLY the questions.
        Number them clearly.

        Document:
        {pdf_text}
        """
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt
        )
        return response.text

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
