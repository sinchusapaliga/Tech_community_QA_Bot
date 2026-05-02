import os
import subprocess
import sys

def run_pipeline():
    # Use the virtual environment python
    venv_python = os.path.join(".venv", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print("Error: Virtual environment not found. Please create it first.")
        return

    print("--- Starting Tech Community QA Bot Pipeline ---")
    
    # 1. Scraping
    print("\n[Phase 1/3] Scraping data from Stack Overflow and Reddit...")
    subprocess.run([venv_python, "scrapingg/scraper.py"], check=True)
    
    # 2. Cleaning
    print("\n[Phase 2/3] Cleaning and filtering data...")
    subprocess.run([venv_python, "scrapingg/cleaning.py"], check=True)
    
    # 3. Embedding
    print("\n[Phase 3/3] Generating embeddings and storing in ChromaDB...")
    subprocess.run([venv_python, "embedding/embed_and_store.py"], check=True)
    
    print("\n--- Pipeline Complete! ---")
    print("You can now run the UI using: streamlit run ui/app.py")

if __name__ == "__main__":
    try:
        run_pipeline()
    except subprocess.CalledProcessError as e:
        print(f"\nError during pipeline execution: {e}")
    except KeyboardInterrupt:
        print("\nPipeline interrupted by user.")
