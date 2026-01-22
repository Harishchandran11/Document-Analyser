from tools.vector_store import create_chunks, store_embeddings
from tools.pdf_utils import extract_pdf_text


class KnowledgeService:
    def __init__(self):
        self.ready = False

    def ingest_pdf(self, pdf_file):
        text = extract_pdf_text(pdf_file)
        chunks = create_chunks(text, pdf_file.name)
        store_embeddings(chunks)
        self.ready = True

    def is_ready(self):
        return self.ready
