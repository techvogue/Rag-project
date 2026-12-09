# Architecture & Data Flow

## System Architecture

InsightFlow follows a modern decoupled architecture:
1. **Client Layer**: A React-based SPA interacting with the backend via RESTful API calls using Axios.
2. **API Layer**: FastAPI serves as the entry point, handling routing, authentication (JWT), and request validation.
3. **Data Processing Layer**: Responsible for extracting text, fetching videos, and interacting with third-party APIs (AssemblyAI, Cohere).
4. **Data Persistence Layer**: 
    - **MongoDB**: Stores user information, document metadata, chat histories, and encrypted transcripts.
    - **PostgreSQL + pgvector**: Stores the chunks and vector embeddings of normal documents for semantic and keyword search.
    - **GridFS (MongoDB)**: Stores the encrypted search index of confidential documents.

## Detailed Data Flow

1. **Upload & Ingestion**
   - User uploads a file (PDF, text, audio, video) or provides a URL (YouTube).
   - FastAPI receives the payload and authenticates the request.

2. **Processing & Extraction**
   - **Documents**: Direct text extraction.
   - **Audio/Video**: Extracted via `moviepy` or downloaded via `yt-dlp`. Sent asynchronously to **AssemblyAI** for transcription.

3. **Security Check**
   - If marked confidential, the transcript is encrypted (AES-256 via `cryptography` and `bcrypt`) before saving to MongoDB.

4. **Chunking**
   - Transcribed text is split into 500-character chunks with a 50-character overlap.

5. **Embedding Generation**
   - Chunks are sent to **Cohere** (`embed-english-v3.0`) to generate vector representations.

6. **Vector Storage**
   - Normal documents: chunks and embeddings are stored in **PostgreSQL with pgvector**.
   - Confidential documents: the index is encrypted and stored in MongoDB GridFS.

7. **Summarization & Notification**
   - An LLM generates a summary.
   - An email is sent to notify the user of successful processing.

8. **Querying (RAG)**
   - User submits a question.
   - Question is embedded using Cohere.
   - pgvector (by meaning) and Postgres full-text search (by keywords) retrieve the most relevant chunks, merged with Reciprocal Rank Fusion. Confidential documents are searched in memory with FAISS and BM25 after decryption.
   - Relevant chunks are passed to the LLM to generate a grounded, context-aware answer.
