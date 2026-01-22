from google import genai
import os
import json
from dotenv import load_dotenv


class ChatbotAgent:
    def __init__(self, api_key=None):
        load_dotenv()
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")

        if not self.api_key:
            raise ValueError("GEMINI_API_KEY not found in environment")

        self.client = genai.Client(api_key=self.api_key)
        self.model = "gemini-2.5-flash"

        # Load stored chunks as knowledge base
        try:
            with open(
                "data/knowledge_base/vectors/chunks.json", "r", encoding="utf-8"
            ) as f:
                self.chunks = json.load(f)
        except Exception:
            # Placeholder fallback if no chunks exist
            self.chunks = []

    def chat(self, user_message):
        # Check if it's a general conversation or question about capabilities
        if self._is_general_conversation(user_message):
            return self._handle_general_conversation(user_message)

        # For PDF-related questions
        if not self.chunks:
            return "❌ No knowledge loaded yet. Please upload a PDF first so I can help you learn from it!"

        # Simple similarity search - find relevant chunks
        relevant_chunks = self._search_chunks(user_message, k=3)

        if not relevant_chunks:
            return self._handle_no_match(user_message)

        context = "\n".join(chunk["text"] for chunk in relevant_chunks)

        prompt = f"""
You are a friendly and helpful AI tutor assistant.
Be conversational, concise, student-friendly, and accurate.

Context from uploaded PDF:
{context}

Student question:
{user_message}

Provide a clear and helpful answer based on the context provided.
"""

        response = self.client.models.generate_content(
            model=self.model, contents=prompt
        )

        return response.text

    def _is_general_conversation(self, message):
        """Detect if message is a greeting or general conversation"""
        message_lower = message.lower().strip()

        greetings = [
            "hi",
            "hello",
            "hey",
            "greetings",
            "good morning",
            "good afternoon",
            "good evening",
            "howdy",
        ]

        capability_questions = [
            "what can you do",
            "what are you",
            "who are you",
            "help",
            "how do you work",
            "what is this",
            "what can i do",
            "capabilities",
            "features",
        ]

        # Check for greetings
        for greeting in greetings:
            if message_lower == greeting or message_lower.startswith(greeting + " "):
                return True

        # Check for capability questions
        for question in capability_questions:
            if question in message_lower:
                return True

        return False

    def _handle_general_conversation(self, message):
        """Handle greetings and general queries"""
        message_lower = message.lower().strip()

        # Greetings
        greetings = [
            "hi",
            "hello",
            "hey",
            "greetings",
            "good morning",
            "good afternoon",
            "good evening",
            "howdy",
        ]

        for greeting in greetings:
            if message_lower == greeting or message_lower.startswith(greeting + " "):
                return """👋 Hi there! I'm your AI Tutor Assistant.

📚 **What I can do:**
• Answer questions about your uploaded PDFs
• Explain concepts from your study materials
• Help you understand complex topics
• Provide summaries and key points

💡 **How to use me:**
1. Upload a PDF document using the file uploader
2. Ask me anything about the content
3. I'll search through the material and give you clear explanations

🎯 **Try asking:**
• "What is this document about?"
• "Explain [concept] in simple terms"
• "Summarize the main points"
• "What does the PDF say about [topic]?"

Ready to help you learn! What would you like to know?"""

        # Capability questions
        capability_keywords = [
            "what can you do",
            "what are you",
            "who are you",
            "help",
            "how do you work",
            "capabilities",
            "features",
        ]

        for keyword in capability_keywords:
            if keyword in message_lower:
                return """🤖 **I'm your AI-powered PDF Tutor!**

📋 **My capabilities:**
• 📖 Read and understand PDF documents
• 💬 Answer questions about the content
• 🔍 Search through uploaded materials instantly
• 📝 Explain concepts in simple, student-friendly language
• 🎯 Provide relevant information based on your questions

🚀 **How I work:**
1. You upload a PDF document
2. I process and index the content
3. You ask questions in natural language
4. I find relevant information and explain it clearly

✨ **I'm designed to help you:**
• Study more effectively
• Understand difficult concepts
• Save time searching through documents
• Learn at your own pace

Upload a PDF and ask me anything about it!"""

        # Default friendly response
        return "👋 Hello! I'm here to help you learn from your PDF documents. Upload a PDF and ask me questions about it!"

    def _handle_no_match(self, user_message):
        """Handle when no relevant content is found"""
        return f"""🤔 I couldn't find specific information about "{user_message}" in the uploaded PDF.

💡 **Here's what you can try:**
• Rephrase your question differently
• Ask about a related topic
• Check if your question is covered in the document

Or you can ask me:
• "What is this PDF about?"
• "What topics are covered?"

I'm here to help! 😊"""

    def _search_chunks(self, query, k=3):
        """Simple string matching for relevant chunks"""
        if not self.chunks:
            return []

        query_words = set(query.lower().split())
        scored_chunks = []

        for chunk in self.chunks:
            chunk_words = set(chunk["text"].lower().split())
            # Calculate overlap
            overlap = len(query_words & chunk_words)
            if overlap > 0:
                scored_chunks.append((chunk, overlap))

        # Return top k by relevance
        scored_chunks.sort(key=lambda x: x[1], reverse=True)
        return [chunk for chunk, score in scored_chunks[:k]]
