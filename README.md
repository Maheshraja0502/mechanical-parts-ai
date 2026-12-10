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

## Deploy privately with Tailscale Serve

This setup serves the production frontend and API only to devices in your
tailnet. The host machine must stay online and connected to Tailscale. Enable
HTTPS for your tailnet in the Tailscale admin console, and use the machine's
MagicDNS HTTPS name in the frontend URL below.

1. On the host, create the backend `.env` from `.env.example` and set
   `DATABASE_URL` and `GEMINI_API_KEY`. Set `FRONTEND_ORIGINS` to the exact
   frontend origin if you use cross-origin browser requests, for example
   `https://your-machine.your-tailnet.ts.net:10000`.
2. Start the API bound to localhost:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --app-dir app --host 127.0.0.1 --port 8000
   ```

3. Build the frontend with the site's Tailscale HTTPS URL (replace the example
   MagicDNS name with the host's actual name):

   ```powershell
   cd FrontEnd
   $env:VITE_API_BASE_URL = "https://your-machine.your-tailnet.ts.net:10000/api"
   npm ci
   npm run build
   ```

4. Start the production preview server on the host and leave it running:

   ```powershell
   npm run preview -- --host 127.0.0.1 --port 4173 --strictPort
   ```

5. Publish the frontend and API under one Tailscale HTTPS origin. Run these
   commands once on the host:

   ```powershell
   tailscale serve --bg --https=10000 http://127.0.0.1:4173
   tailscale serve --bg --https=10000 --set-path=/api http://127.0.0.1:8000
   tailscale serve status
   ```

   Open `https://your-machine.your-tailnet.ts.net:10000` from a device signed
   in to the same tailnet. Check
   `https://your-machine.your-tailnet.ts.net:10000/api/health` for
   `{"status":"ok"}` if the frontend cannot reach the API. The API route uses
   the same HTTPS origin as the frontend, so browser CORS is not needed.

Tailscale Serve terminates HTTPS and forwards requests to the local app. It is
tailnet-only; devices need Tailscale access and appropriate tailnet ACLs. The
API's database and Gemini credentials belong in the host's private `.env`,
never in the frontend build or source control.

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




