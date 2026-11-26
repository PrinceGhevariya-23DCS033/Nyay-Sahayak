# AI Legal Assistant - Functionality, Workflow, Technologies, and Architecture

## 1. What functionality is implemented

This project is an AI-powered legal document analysis platform. The current system allows users to:

- Register and log in securely
- Upload legal documents such as PDF, image, or text files
- Track upload and processing status in real time
- Analyze documents through an automated pipeline
- Extract clauses, entities, red flags, and risk signals
- Generate summaries and explanations of contract clauses
- Chat with the document using AI and retrieval-based context
- Review flagged clauses through a human-review queue
- View reports and document-level insights

## 2. How the functionality works

### A. User authentication
- Users can sign up and log in through the backend auth API.
- JWT-based access tokens protect private API routes.
- The frontend stores the token and uses it for protected pages.

### B. Document upload flow
1. The user uploads a file from the frontend upload page.
2. The backend saves the file to local storage and creates a document record in the database.
3. A background processing job starts for the uploaded file.
4. The upload page polls the document status until processing completes.

### C. Document processing pipeline
The backend uses a LangGraph-based pipeline to process documents step by step:

1. OCR extraction
   - Reads PDF text directly when possible.
   - Falls back to OCR for scanned pages using PyMuPDF and pytesseract.

2. Document intelligence
   - Analyzes layout, language, tables, stamps, signatures, and handwritten notes.

3. Document classification
   - Classifies the document type using a zero-shot classifier.

4. Clause segmentation
   - Splits the document into clauses or sections using rule-based logic.

5. Entity extraction
   - Extracts important entities such as names, dates, parties, and legal terms.

6. Rule engine
   - Applies legal and risk heuristics to detect red flags.

7. Clause explanation
   - Generates explanation for high-risk or flagged clauses.

8. Summarization
   - Produces executive summaries, detailed summaries, one-minute summaries, and simple explanations.

9. Risk scoring
   - Calculates a numeric risk score based on detected issues.

10. Human review queue
    - Flags high-risk content for manual review.

11. Vector indexing
    - Stores clauses in a vector database for semantic search and RAG.

### D. Document intelligence and chat
- The document detail page shows the processed results.
- Users can browse clauses, red flags, entities, and summaries.
- The chat feature uses retrieval-augmented generation (RAG) to answer questions based on the document and legal references.

### E. Reporting
- The report endpoint prepares structured report data from the document analysis results.
- This supports the report view and future export/reporting features.

## 3. Technologies used

### Backend
- Python
- FastAPI for REST API services
- SQLAlchemy for ORM/database access
- Pydantic for request/response validation
- LangGraph for workflow orchestration
- LangChain and LangChain community for LLM integration and retrieval
- Hugging Face models for embeddings and LLM usage
- Qdrant for vector search and semantic retrieval
- PyMuPDF for PDF text extraction
- Pillow and pytesseract for image/OCR support
- JWT-based auth with Passlib and python-jose

### Frontend
- React
- TypeScript
- Vite
- React Router
- TanStack React Query
- Zustand for auth state
- Tailwind CSS
- Framer Motion
- Lucide React
- Axios

### Data and storage
- SQLite/SQLAlchemy-compatible relational database layer
- Local file storage for uploaded documents
- Vector database (Qdrant) for clause and knowledge retrieval

## 4. Architecture overview

### High-level architecture

```mermaid
flowchart LR
    User[User] --> Frontend[React + TypeScript UI]
    Frontend --> API[FastAPI Backend]
    API --> DB[(Database)]
    API --> Storage[Local File Storage]
    API --> Processing[Document Processing Pipeline]
    Processing --> OCR[OCR / PDF Extraction]
    Processing --> AI[LLM + Classification + Summarization]
    Processing --> Vector[Qdrant Vector DB]
    AI --> Report[Report / Chat / Review]
    Report --> Frontend
```

### Backend module structure
- app/main.py
  - Initializes FastAPI app, middleware, routers, and static file serving
- app/api/v1/router.py
  - Registers auth, upload, document, chat, report, and human review routes
- app/background_tasks.py
  - Runs processing jobs in the background
- app/ai/
  - Contains analysis graph, LLM routing, RAG, summarization, and chat logic
- app/ocr/
  - Handles PDF and image text extraction
- app/classifier/
  - Classifies document type
- app/clause_engine/
  - Segments text into clauses
- app/entities/
  - Extracts named entities
- app/rules/
  - Applies risk detection rules
- app/risk_engine/
  - Calculates risk scores
- app/human_review/
  - Builds review queues for flagged content
- app/models/
  - Defines database models for users and documents
- app/storage/
  - Manages local file uploads

### Frontend structure
- Pages for landing, login, signup, upload, documents, document detail, human review, reports, and settings
- Reusable layout components and a chat interface component
- Protected routes ensure authenticated access

## 5. End-to-end request flow

1. The user logs in.
2. The user uploads a document.
3. The backend stores the file and creates a document record.
4. The background pipeline runs analysis steps.
5. The database is updated with extracted analysis and status.
6. The frontend polls the document status and displays results.
7. The user can inspect the summary, clauses, red flags, entities, and chat with the document.

## 6. Current strengths of the project

- Modular backend architecture
- Separate concerns between API, processing, and storage
- AI pipeline with parallel execution stages for better efficiency
- Modern frontend with route-based navigation and reusable components
- Supports both document analytics and conversational review

## 7. Current limitations / notes

- Some components are still lightweight or experimental, especially OCR and fallback behavior.
- The architecture is designed for local/dev use and can be extended to production-grade deployment with Docker orchestration, cloud storage, and full background workers.
- Qdrant and LLM-backed features depend on external services and model availability.

## 8. Summary

The application is a full-stack AI legal assistant that combines document upload, OCR, contract analysis, risk detection, AI-based summarization, semantic search, and a user-friendly web interface. It is built using a modern Python backend and a React frontend, with a modular architecture that makes it easy to extend.
