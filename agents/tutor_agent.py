from google import genai
import time
from google.genai.errors import ServerError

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
        return self.client.models.generate_content(
            model=self.model,
            contents=evaluation_prompt
        )