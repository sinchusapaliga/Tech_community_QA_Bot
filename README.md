# Tech Community QA Bot

A Question and Answering bot for the Tech Community, utilizing RAG (Retrieval-Augmented Generation) with ChromaDB and a Python-based backend and UI.

## Features
- **RAG Pipeline**: Uses vector embeddings to retrieve relevant community knowledge.
- **Backend**: FastAPI/Flask based processing.
- **Frontend**: Interactive UI for querying.
- **Scraping**: Tools for gathering community data.

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.text
   ```

2. **Configure Environment**:
   Create a `.env` file with necessary API keys (refer to `.env` template if available).

3. **Run the Pipeline**:
   ```bash
   python run_pipeline.py
   ```

4. **Start the Application**:
   - Backend: `python backend/main.py`
   - UI: `python ui/app.py`
