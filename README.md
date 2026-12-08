# SpecMatch AI – Mechanical Parts & Invoice Intelligence

SpecMatch AI is an intelligent mechanical parts matching and invoice processing application built using Python, FastAPI, LangGraph, Google Gemini, PostgreSQL, and React.

The application extracts mechanical part descriptions from invoices and matches them against a master parts catalog using keyword search, vector search, hybrid retrieval, and LLM-based specification validation.

## Features

- Upload PDF, Excel, CSV, and image invoices.
- Extract invoice line items using OCR and LLM-based extraction.
- Match mechanical parts against a PostgreSQL catalog.
- Perform keyword, vector, and hybrid searches.
- Use Gemini for intelligent specification comparison.
- Validate dimensions, material, grade, coating, and thread specifications.
- Identify EXACT, AMBIGUOUS, and NO MATCH results.
- Compare four matching approaches.
- Save reviewer-confirmed part mappings.

## Technology Stack

**Backend**
- Python 3.12
- FastAPI
- LangGraph
- Pydantic

**AI and LLM**
- Google Gemini
- Gemini Embeddings
- Prompt Engineering
- Semantic Search
- Hybrid Retrieval

**Database**
- PostgreSQL
- pgvector
- Psycopg

**Document Processing**
- PyMuPDF
- Tesseract OCR
- Pandas
- Pillow

**Frontend**
- React
- Vite
- Tailwind CSS

## Project Structure

```text
Mechanical parts AI/
├── app/
│   ├── main.py
│   ├── graph/
│   ├── scripts/
│   └── tests/
├── FrontEnd/
│   ├── src/
│   └── package.json
├── Dockerfile
├── requirements.txt
├── .env.example
└── .gitignore
```

## Backend Setup

Install Python 3.12 and create a virtual environment.

```bash
python -m venv .venv
```

Activate the environment and install dependencies.

```bash
pip install -r requirements.txt
```

Configure your `.env` file using `.env.example`.

Run the backend:

```bash
uvicorn main:app --app-dir app --reload
```

API documentation:

`http://127.0.0.1:8000/docs`

## Frontend Setup

```bash
cd FrontEnd
npm install
npm run dev
```

Configure `VITE_API_BASE_URL` in your frontend environment.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | Health check |
| POST | /upload-invoice | Upload and process invoices |
| POST | /match | Match individual parts |
| POST | /compare | Compare four matching approaches |
| POST | /review/confirm | Confirm part mappings |

## Database

PostgreSQL with pgvector is used for storing mechanical part information, vector embeddings, and reviewer-confirmed mappings.

## AI Matching Workflow

1. Extract invoice descriptions.
2. Normalize technical specifications.
3. Retrieve candidate parts.
4. Compare candidate specifications using Gemini.
5. Validate matching results.
6. Calculate confidence scores.
7. Return exact matches, ambiguous matches, or no matches.

## Environment Variables

Configure the following in your private environment:

- DATABASE_URL
- GEMINI_API_KEY
- GEMINI_MODEL
- GEMINI_EMBEDDING_MODEL
- EMBEDDING_DIMENSIONS
- FRONTEND_ORIGINS
- VITE_API_BASE_URL

Never commit API keys, passwords, or `.env` files to GitHub.

## License

Add a license before distributing this project as open source.