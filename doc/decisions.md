# Architectural Decisions & Technology Choices

This document outlines the core technical and strategic decisions made for InsightFlow. For each major architectural component, we document the chosen technology, the alternative options evaluated during the decision-making process, and the reasoning behind the final choice.

---

## 1. Backend Web Framework
**Decision**: **FastAPI** (Python)
**Options Evaluated**: 
- *Flask*: Simple, but synchronous by default. Retrofitting async is clunky.
- *Django*: Highly opinionated, heavy, and includes many built-in tools (like its ORM) that we don't need for a NoSQL-driven, API-only backend.
- *FastAPI*: Built from the ground up for speed and native asynchronous (`async`/`await`) capabilities.
**Reasoning**:
Handling audio transcription (AssemblyAI), video downloads, and LLM API calls is heavily I/O bound. FastAPI's native asynchronous support ensures that these slow API calls do not block the main event loop. Furthermore, its automatic OpenAPI (Swagger) documentation generation significantly speeds up frontend integration.

---

## 2. Primary Database
**Decision**: **MongoDB** (using PyMongo Async/Beanie ODM)
**Options Evaluated**:
- *PostgreSQL / MySQL*: Relational databases are excellent for structured, tabular data.
- *MongoDB*: A NoSQL document database.
**Reasoning**:
InsightFlow deals with unstructured and highly variable data (transcripts, dynamic document metadata, nested Q&A arrays, unknown chat lengths). A NoSQL document structure maps perfectly to this. Additionally, using PyMongo's async client (which replaced the deprecated Motor) ensures that database interactions remain fully asynchronous, preventing event loop blocking. `Beanie` was chosen as the ODM because it integrates seamlessly with FastAPI's Pydantic models.

---

## 3. Vector Store Database
**Decision**: **PostgreSQL with pgvector** for normal documents; an encrypted index searched in memory (FAISS) for confidential documents.
**Options Evaluated**:
- *Pinecone / Milvus / Qdrant*: Dedicated, distributed cloud vector databases.
- *FAISS only*: A local, in-memory library. Earlier versions rebuilt an index from a stored file on every question.
- *pgvector*: A Postgres extension for vector search.
**Reasoning**:
Rebuilding FAISS and BM25 on every question cost seconds and CPU on large documents. pgvector searches stored vectors directly, Postgres full-text search replaces BM25 for keywords, and both run in one ordinary database that is easy to host and back up, without a separate vector service. Every search is within one document, so it is an exact scan of that document's chunks via the primary key; an approximate (HNSW) index is not needed.
Confidential documents stay out of Postgres: searchable vectors cannot be encrypted, and vectors reveal some meaning of the text. Their index stays encrypted in MongoDB, is decrypted with the document password, and is kept in memory for a short time (`SEARCH_CACHE_SIZE`). Users, documents and chat history stay in MongoDB.

---

## 4. Chunking Strategy
**Decision**: **Semantic Chunking** (LangChain's `RecursiveCharacterTextSplitter`)
**Options Evaluated**:
- *Fixed-size Character Chunking*: Splitting text strictly every 500 characters without overlap.
- *Semantic Chunking*: Splitting text based on natural language boundaries with overlap.
**Reasoning**:
Fixed-size chunking is easy to implement but often severs sentences or thoughts directly in the middle, destroying the semantic context of that chunk. We implemented `RecursiveCharacterTextSplitter` configured with a **Chunk Size of 500 characters** and a **Chunk Overlap of 50 characters**. The splitter acts intelligently by trying to split on double-newlines (`\n\n`) first, then single newlines, then periods, ensuring that vectors stored in FAISS represent complete, coherent thoughts. The 50-character overlap guarantees that context is not lost across chunk boundaries, drastically improving the accuracy of the Retrieval-Augmented Generation (RAG) system.
---

## 5. Embedding Model
**Decision**: **Cohere** (`embed-english-v3.0`)
**Options Evaluated**:
- *OpenAI (`text-embedding-3-small`)*: Excellent general-purpose embeddings.
- *Open-source (e.g., SentenceTransformers / HuggingFace)*: Free, but requires hosting and compute power (GPU) on the backend server.
- *Cohere v3*: Specifically designed for retrieval tasks.
**Reasoning**:
Cohere's v3 embedding model was chosen because it explicitly differentiates between document embeddings (`search_document`) and query embeddings (`search_query`). This asymmetric embedding approach optimizes the mathematical vector space specifically for RAG, resulting in superior retrieval accuracy compared to older symmetric models.

---

## 6. Frontend Framework & Tooling
**Decision**: **React 19 with Vite & TypeScript**
**Options Evaluated**:
- *Next.js*: Great for SEO and Server-Side Rendering (SSR).
- *Create React App (CRA)*: The old standard, now deprecated and slow.
- *React + Vite*: Blazing fast build times and Hot Module Replacement (HMR).
**Reasoning**:
InsightFlow is a heavily interactive, authenticated dashboard application where SEO is not a primary concern (users must log in to view their private documents). Therefore, the complexity of Next.js SSR is unwarranted. Vite provides the best developer experience for a Single Page Application (SPA). TypeScript was chosen over plain JavaScript to catch runtime errors at compile-time, especially when dealing with complex data structures from the FastAPI backend.

---

## 7. Real-Time Chat UX (Streaming)
**Decision**: **Server-Sent Events (SSE) / StreamingResponse**
**Options Evaluated**:
- *Standard REST (Wait & Render)*: The frontend sends a request and waits 5-10 seconds for the entire LLM response to generate before rendering it.
- *WebSockets*: Bi-directional communication protocol.
- *Server-Sent Events (SSE)*: Uni-directional stream from server to client.
**Reasoning**:
Modern users expect AI chatbots to type out responses token-by-token (like ChatGPT) to reduce perceived latency. WebSockets were evaluated but deemed overkill since chat generation only requires server-to-client streaming. SSE via FastAPI's `StreamingResponse` and the native JS `fetch` API (`ReadableStream`) provides the exact typing-effect functionality with significantly less overhead than WebSockets.

---

## 8. Retrieval Engine
**Decision**: **Hybrid Search (vector search + keyword search, merged with Reciprocal Rank Fusion)**
**Options Evaluated**:
- *Semantic Vector Search only (FAISS)*: Matches concepts and synonyms. Excellent for "what is the general idea of X?" but notoriously misses exact part numbers, specific names, or rare acronyms.
- *Keyword Search only (BM25)*: Matches exact words. Excellent for exact phrase lookup but fails if the user uses a synonym.
- *Hybrid Search*: Combines both strategies and mathematically ranks the results using Reciprocal Rank Fusion (RRF).
**Reasoning**:
To provide a bulletproof RAG system, the AI must not miss highly specific details (like an invoice number) while still understanding broad conceptual questions. For normal documents pgvector finds chunks by meaning and Postgres full-text search finds them by keywords; for confidential documents FAISS and BM25 do the same in memory. Both rankings are merged with equal weight using Reciprocal Rank Fusion, without a separate Elasticsearch or Pinecone setup.
