import json
import os
import chromadb
from ollama import Client
from tqdm import tqdm

# Get the absolute path of the current script
script_dir = os.path.dirname(os.path.abspath(__file__))
# Navigate up to the project root (assuming 'embedding' is directly under the root)
project_root = os.path.dirname(script_dir)

def embed_and_store_data(cleaned_data_path, db_path, collection_name, ollama_model_name):
    """
    Loads cleaned data, generates embeddings using Ollama, and stores them in ChromaDB.
    """
    if not os.path.exists(cleaned_data_path):
        print(f"Error: Cleaned data file not found at {cleaned_data_path}")
        print(f"Please ensure `cleaner.py` was run successfully and `combined_cleaned.json` exists at: {cleaned_data_path}")
        return

    print(f"Loading cleaned data from {cleaned_data_path}...")
    with open(cleaned_data_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not data:
        print("No data to embed and store. Exiting.")
        return

    print(f"Connecting to ChromaDB at {db_path}...")
    # Initialize ChromaDB client
    client = chromadb.PersistentClient(path=db_path)
    collection = client.get_or_create_collection(name=collection_name)

    # Initialize Ollama client for embeddings
    print(f"Initializing Ollama client with model: {ollama_model_name}...")
    ollama_client = Client(host='http://localhost:11434') # Default Ollama host

    # Verify Ollama model is available
    try:
        ollama_client.show(ollama_model_name)
        print(f"Ollama model '{ollama_model_name}' is available.")
    except Exception as e:
        print(f"Error: Ollama model '{ollama_model_name}' not found or Ollama server not running.")
        print("Please ensure Ollama is running and you have pulled the model:")
        print(f"  ollama serve")
        print(f"  ollama pull {ollama_model_name}")
        return

    documents = []
    embeddings = []
    metadatas = []
    ids = []

    print(f"Generating embeddings and preparing data for {len(data)} documents...")
    batch_size = 5
    
    for i, item in enumerate(tqdm(data, desc="Processing documents")):
        # Combine relevant text fields for embedding
        combined_text = (
            f"Title: {item.get('title', '')}\n"
            f"Question: {item.get('question', '')}\n"
            f"Answer: {item.get('answer', '')}"
        ).strip()

        if not combined_text:
            continue

        try:
            # Generate embedding using Ollama
            embedding = ollama_client.embeddings(model=ollama_model_name, prompt=combined_text)['embedding']

            documents.append(combined_text)
            embeddings.append(embedding)
            metadatas.append({
                "source": item.get("source", "unknown"),
                "tag": item.get("tag", "general"),
                "url": item.get("url", ""),
                "score": item.get("score", 0),
                "title": item.get("title", ""),
                "question": item.get("question", ""),
                "answer": item.get("answer", ""),
                "timestamp": item.get("timestamp", 0),
                "reputation": item.get("reputation", 0)
            })
            ids.append(f"doc_{item.get('source', 'unknown')}_{item.get('score', 0)}_{i}")

            # Batch add to ChromaDB
            if len(documents) >= batch_size:
                collection.add(
                    embeddings=embeddings,
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids
                )
                # Clear lists after batch add
                documents = []
                embeddings = []
                metadatas = []
                ids = []

        except Exception as e:
            print(f"Warning: Failed to generate embedding for document {i} ({item.get('url', 'N/A')}): {e}")
            continue

    # Add remaining documents
    if documents:
        print(f"Adding remaining {len(documents)} documents to ChromaDB...")
        collection.add(
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

    print(f"Successfully processed and stored data.")
    print(f"Total documents in collection '{collection_name}': {collection.count()}")

if __name__ == "__main__":
    # --- Configuration ---
    # These paths are now relative to the project_root determined above
    cleaned_data_input = os.path.join(project_root,"scrapingg", "data", "combined_cleaned.json")
    chroma_db_path = os.path.join(project_root, "chroma_db") # Directory where your ChromaDB will be stored
    chroma_collection_name = "tech_qa_collection" # Name of your ChromaDB collection
    ollama_embedding_model = "nomic-embed-text" # Recommended Ollama embedding model for embeddings

    # --- Important Pre-requisites ---
    print("\n--- Important Pre-requisites for embed_and_store.py ---")
    print("1. Ensure Ollama server is running: `ollama serve` in your terminal.")
    print(f"2. Ensure the embedding model '{ollama_embedding_model}' is downloaded: `ollama pull {ollama_embedding_model}` in your terminal.")
    print("---------------------------------------------------\n")

    embed_and_store_data(
        cleaned_data_input,
        chroma_db_path,
        chroma_collection_name,
        ollama_embedding_model
    )