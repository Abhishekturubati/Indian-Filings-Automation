import os
import shutil
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()
import uvicorn
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from pydantic import BaseModel
from ingest_pipeline import process_document_pipeline, extract_document_metadata
from agentic_rag import AgenticRAG
from chroma_store import indian_collection

app = FastAPI(title="Indian Filings RAG API")

class ChatRequest(BaseModel):
    query: str
    session_id: str
    # Add a history field that accepts a list of dictionaries
    history: Optional[List[Dict[str, str]]] = []

class ClearRequest(BaseModel):
    session_id: str

# GLOBAL STATE DICTIONARY TO TRACK INGESTION STATUS
ingestion_status: Dict[str, str] = {}

# BACKGROUND TASK HANDLER
async def background_ingestion_task(file_path: str, metadata: dict, collection, session_id: str):
    try:
        ingestion_status[session_id] = "Processing"
        await process_document_pipeline(file_path, metadata, collection)
        ingestion_status[session_id] = "Ready"
        print(f"✅ Background ingestion complete for {file_path}")
    except Exception as e:
        ingestion_status[session_id] = f"Error: {str(e)}"
        print(f"❌ Background ingestion failed: {e}")
    finally:
        # Move cleanup here so the file exists while Chonkie is processing it!
        if os.path.exists(file_path):
            os.remove(file_path)

@app.post("/upload")
async def upload_document(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(...),
        session_id: str = Form(...)
):
    print(f"📥 Received file: {file.filename} for Session: {session_id}")
    temp_file_path = f"temp_{file.filename}"

    try:
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        with open(temp_file_path, "r", encoding="utf-8") as f:
            markdown_content = f.read()

        # Dynamically Extract Metadata
        detected_meta = extract_document_metadata(markdown_content)
        detected_meta["session_id"] = session_id
        print(f"✅ Extracted Metadata: {detected_meta}")

        # Set initial status
        ingestion_status[session_id] = "Starting"

        # Offload the heavy pipeline to the background so UI doesn't timeout
        background_tasks.add_task(
            background_ingestion_task,
            temp_file_path,
            detected_meta,
            indian_collection,
            session_id
        )

        return {
            "status": "processing",
            "message": "Document uploaded successfully. Ingestion running in background.",
            "metadata": detected_meta
        }

    except Exception as e:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/status/{session_id}")
async def get_status(session_id: str):
    """Endpoint for the UI to poll the indexing status"""
    status = ingestion_status.get(session_id, "None")
    return {"status": status}

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    # Pass session_id to isolate context
    rag_agent = AgenticRAG(session_id=request.session_id)

    # Pass the history to the process function
    final_answer = rag_agent.process(
        task_instructions=request.query,
        history=request.history
    )
    return {"answer": final_answer}

@app.post("/clear")
async def clear_database(request: ClearRequest):
    """Targeted Wipe: Only deletes chunks belonging to this specific user session."""
    try:
        indian_collection.delete(where={"session_id": request.session_id})
        ingestion_status[request.session_id] = "Cleared"
        print(f"🧹 DB Cleared for session: {request.session_id}")
        return {"status": "success", "message": "Session database cleared successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)