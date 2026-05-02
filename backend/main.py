from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import chromadb
from ollama import Client
import os
import math

app = FastAPI(title="Tech Community QA Bot API")

# --- Configuration ---
ollama_client = Client(host='http://localhost:11434')
embedding_model = "nomic-embed-text"
summary_model = "qwen2.5:0.5b"

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
db_path = os.path.join(project_root, "chroma_db")

chroma_client = chromadb.PersistentClient(path=db_path)
collection = chroma_client.get_or_create_collection(name="tech_qa_collection")

class QueryRequest(BaseModel):
    query: str
    source: Optional[str] = "All"
    n_results: Optional[int] = 5
    chat_history: Optional[List[dict]] = []

class SearchResult(BaseModel):
    id: str
    document: str
    metadata: dict
    similarity: float
    rank_score: float

class QueryResponse(BaseModel):
    answer: str
    sources: List[SearchResult]

def hybrid_rank(results, alpha=0.7):
    """
    Combines semantic similarity with community score.
    alpha: weight for semantic similarity (0 to 1)
    """
    ranked_results = []
    
    # Get max score for normalization
    scores = [m.get("score", 0) for m in results["metadatas"][0]]
    max_score = max(scores) if scores else 1
    if max_score == 0: max_score = 1

    for i in range(len(results["documents"][0])):
        doc = results["documents"][0][i]
        meta = results["metadatas"][0][i]
        dist = results["distances"][0][i]
        id_ = results["ids"][0][i]
        
        # 1. Similarity Score (1 - dist)
        # Chroma distances are often 0-1 for cosine similarity
        sim_score = max(0, 1 - dist)
        
        # 2. Normalized Community Score (logarithmic scaling)
        raw_score = meta.get("score", 0)
        norm_score = math.log(max(1, raw_score + 1)) / math.log(max(2, max_score + 1))
        
        # Combined Rank
        final_rank = (alpha * sim_score) + ((1 - alpha) * norm_score)
        
        ranked_results.append(SearchResult(
            id=id_,
            document=doc,
            metadata=meta,
            similarity=sim_score,
            rank_score=final_rank
        ))
    
    # Sort by rank_score descending
    ranked_results.sort(key=lambda x: x.rank_score, reverse=True)
    return ranked_results

from fastapi.responses import StreamingResponse
import json

@app.post("/query_stream")
async def query_bot_stream(request: QueryRequest):
    try:
        # 1. Embed Query
        embedding = ollama_client.embeddings(model=embedding_model, prompt=request.query)['embedding']
        
        # 2. Filter logic
        where_filter = {}
        if request.source != "All":
            where_filter = {"source": request.source}
            
        # 3. Retrieval
        raw_results = collection.query(
            query_embeddings=[embedding],
            n_results=request.n_results * 2, # Fetch more for ranking
            where=where_filter if where_filter else None
        )
        
        if not raw_results["documents"] or len(raw_results["documents"][0]) == 0:
            def empty_stream():
                yield "I couldn't find any relevant information in the community data."
                yield "\n__SOURCES__\n[]"
            return StreamingResponse(empty_stream(), media_type="text/plain")

        # 4. Hybrid Ranking
        ranked_sources = hybrid_rank(raw_results)[:request.n_results]
        
        # 5. Synthesis (RAG)
        context = "\n\n---\n\n".join([f"Source: {s.metadata.get('source')}\nTitle: {s.metadata.get('title','')}\nContent: {s.document[:3000]}" for s in ranked_sources])
        
        history_str = ""
        if request.chat_history:
            history_str = "\n".join([f"{h['role'].upper()}: {h['content']}" for h in request.chat_history[-3:]])
        
        prompt = f"""
        You are an expert technical assistant. Use the provided context from Stack Overflow and Reddit to give a thorough, accurate answer.
        
        {f'Previous Conversation History:\n{history_str}\n' if history_str else ''}
        
        Search Results Context:
        {context}
        
        User Question: {request.query}
        
        Guidelines:
        - If the User Question is just a simple greeting (e.g., "hi", "hello"), ignore the search context and just say hello, asking how you can help them.
        - Give a detailed and complete answer. Do NOT be too brief.
        - Always include code examples if the question is about code or a Python concept.
        - Structure your answer with clear sections if the topic is complex.
        - Prioritize the most upvoted and accepted answers from the context.
        - If sources conflict, mention both perspectives.
        - If the context does not cover the question well, say so honestly.
        """
        
        messages = [{'role': 'user', 'content': prompt}]

        def generate_response():
            # Stream the text from Ollama
            for chunk in ollama_client.chat(model=summary_model, messages=messages, stream=True):
                yield chunk['message']['content']
            
            # Calculate a simple confidence score (average similarity of top results)
            # Scale it to a 0-100 percentage
            avg_sim = sum([s.similarity for s in ranked_sources]) / len(ranked_sources) if ranked_sources else 0
            # Boost it slightly if similarity is good
            confidence = min(100, int(avg_sim * 120)) 
            
            # Send the sources and confidence at the end separated by a delimiter
            response_data = {
                "sources": [s.model_dump() for s in ranked_sources],
                "confidence": confidence
            }
            yield f"\n__SOURCES__\n{json.dumps(response_data)}"

        return StreamingResponse(generate_response(), media_type="text/plain")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/status")
async def get_status():
    try:
        doc_count = collection.count()
        return {"status": "online", "database": doc_count}
    except Exception as e:
        return {"status": "error", "detail": str(e), "database": 0}

if __name__ == "__main__":
    import uvicorn
    import asyncio
    import sys

    # Fix for Windows asyncio loop issues in Python 3.13+
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    uvicorn.run(app, host="127.0.0.1", port=8000, loop="asyncio")
