from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Header, Depends, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import List, Optional
import uvicorn
from contextlib import asynccontextmanager
import os
import secrets
import uuid
from langchain_core.messages import HumanMessage, AIMessage
from core import settings
from routers import user_memory_store, get_memory_key, chatbot_interface
from routers import global_rag_chatbot
from routers import initialize_rag
from services import PropertyChain
from services import PropertyChain, highlight_entities, build_entity_map_and_sorted_names
import re
import json
entities = build_entity_map_and_sorted_names("all_compounds.csv")

# The API key comes from APP_API_KEY (.env or environment). Refuse to start without one:
# an empty key would let any request with an empty 'app-api-key' header through.
API_KEY = settings.APP_API_KEY
if not API_KEY:
    raise RuntimeError("APP_API_KEY is not set. Add it to .env or the environment before starting the API.")

MAX_UPLOAD_BYTES = 20 * 1024 * 1024        # 20 MB per DOCX
MAX_CREDENTIALS_BYTES = 64 * 1024          # service-account JSON files are a few KB
DOCX_SIGNATURE = b"PK\x03\x04"             # DOCX files are ZIP archives

# Initialize the PropertyChain
chain = PropertyChain()

def verify_api_key(app_api_key: str = Header(...)):
    """
    Dependency function to verify the API key sent in the request header.
    """
    if not secrets.compare_digest(app_api_key.encode(), API_KEY.encode()):
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return app_api_key

# Initialize the RAG chatbot
async def initialize_chatbot():
    await initialize_rag()  


# Data Models
class ChatRequest(BaseModel):
    user_id: str
    input: str
    chat_history: Optional[List[dict]] = Field(
        default=None,
        description="""
A list of messages. Each message is a dict with:
- **role**: "user" or "ai"
- **content**: The text content of the message
"""
    )
    return_history: bool = Field(
        default=False,
        description="Set to True if you want the endpoint to return the chat history in the response."
    )

class Message(BaseModel):
    role: str
    content: str

class ChatResponse(BaseModel):
    text: str
    need_history: bool = False
    chat_history: Optional[List[Message]] = None
    extracted_info: Optional[dict] = Field(
        default=None,
        description="Structured search criteria ({success, error, data: {about_real_estate, looking_for_property, property_specs}}), "
                    "set only on the turn where the property-search conversation completes. Use this instead of parsing 'text'."
    )

class QueryRequest(BaseModel):
    query: str
    
def serialize_history(messages: List) -> List[Message]:
    serialized = []
    for msg in messages:
        if isinstance(msg, dict):
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
        elif isinstance(msg, HumanMessage):
            role = "user"
            content = msg.content
        elif isinstance(msg, AIMessage):
            role = "ai"
            content = msg.content
        else:
            role = "unknown"
            content = str(msg)
        serialized.append(Message(role=role, content=content))
    return serialized

# Run initialization at startup (this runs before the app is created)
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await initialize_chatbot()
    yield
    # Shutdown (optional)
    print("Shutting down...")

# initialize the FastAPI app
app = FastAPI(
    title="Roofly Chatbot API",
    version="1.2",
    lifespan=lifespan,
    description="""
**Roofly Chatbot**

This application serves as the central orchestrator for a real estate chatbot, efficiently managing user interactions by directing them to specialized subcomponents.

**Architecture Overview:**

- **Main Graph:** Acts as the parent structure, encompassing all functionalities and routing mechanisms.
- **Retrieval-Augmented Generation (RAG) Subgraph:** Integrates external real estate data to provide users with accurate and contextually relevant information.
- **UNITS Subgraph:** Manages functionalities related to real estate units, including property listings, availability, and detailed unit information.

**Operational Flow:**

1. **Input Handling:** The main graph receives and analyzes user inputs.
2. **Routing:** Based on the analysis, inputs are directed to the appropriate subgraph (either RAG or UNITS).
3. **Processing:** The selected subgraph processes the input and generates a response.
4. **Output Delivery:** The main graph routes the subgraph's output to the END node, delivering the final response to the user.

This modular design ensures that user queries are addressed efficiently and accurately, leveraging specialized subgraphs for optimal performance.
"""
)


# --------------------- Endpoint 1: Chatbot Endpoint ---------------------
@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, api_key: str = Depends(verify_api_key)):
    """
    Processes a chat request.

    **Request Body:**
    - **user_id**: A unique identifier for the user.
    - **input**: The user's message.
    - **chat_history (optional)**: A list of dictionaries, where each dictionary represents a message with:
      - **role**: Must be either "user" or "ai".
      - **content**: The message text.
    - **return_history** (bool, optional): Set to True to include the updated chat history in the response.

      
    **Response:**
    - **text**: The chatbot's reply.
    - **need_history**: A flag indicating if the chat history is required.
    - **chat_history**: The updated chat history (returned only if 'return_history' is True).

    **Authentication:** Requires a valid API key in the 'app-api-key' header.
    """
    if not request.input:
        raise HTTPException(status_code=400, detail="Input message is required")
    if not request.user_id:
        raise HTTPException(status_code=400, detail="User ID is required")
    
    chat_key = get_memory_key(request.user_id, "chat_history")
    
    # If the user sends an empty chat_history list, delete their existing chat history.
    if request.chat_history == []:
        await user_memory_store.adelete(chat_key, chat_key)  # Delete existing history if it exists
        await user_memory_store.adelete(get_memory_key(request.user_id, "rag_chat_history"), get_memory_key(request.user_id, "rag_chat_history"))  # Delete existing history if it exists
        await user_memory_store.adelete(get_memory_key(request.user_id, "units_chat_history"), get_memory_key(request.user_id, "units_chat_history"))  # Delete existing history if it exists
        
    # Check if history exists.
    chat_history_mem = await user_memory_store.aget(chat_key, chat_key)
    need_history = chat_history_mem is None
    if need_history and request.chat_history:
        messages = []
        for m in request.chat_history:
            if m.get("role") == "user":
                messages.append(HumanMessage(content=m.get("content")))
            elif m.get("role") == "ai":
                messages.append(AIMessage(content=m.get("content")))
        user_memory_store.put(chat_key, chat_key, messages)
    
    try:
        result = await chatbot_interface(request.input, request.user_id, request.chat_history or [])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat processing error: {e}")
    
    bot_response = result.get("text", "Sorry, no response generated.")

    history_payload = None
    if request.return_history:
            if chat_history_mem:
                history_payload = serialize_history(chat_history_mem.value)
        
        
    return ChatResponse(
        text=bot_response,
        need_history=need_history,
        chat_history=history_payload,
        extracted_info=result.get("extracted_info"),
    )

# --------------------- Endpoint 2: Upload DOCX File to Update Vector Store ---------------------
@app.post("/upload", response_model=dict)
async def upload_file(file: UploadFile = File(...), api_key: str = Depends(verify_api_key)):
    """
    Updates the vector store using an uploaded DOCX file.

    **Request:**
    - **file**: A DOCX file sent via form-data.

    **Response:**
    - **message**: A confirmation message.

    **Authentication:** Requires a valid API key in the 'app-api-key' header.
    """
    # Validate before touching the disk: DOCX only, bounded size.
    original_name = os.path.basename(file.filename or "")
    if not original_name.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only .docx files are accepted.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    if not content.startswith(DOCX_SIGNATURE):
        raise HTTPException(status_code=400, detail="File is not a valid .docx document.")

    # Create a temporary directory to store the uploaded file.
    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)

    # Unique name; keep the original base name because it becomes the document's source label in the index.
    file_path = os.path.join(temp_dir, uuid.uuid4().hex, original_name)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    try:
        # Save the uploaded file to the temporary location.
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Call the RAG subgraph function to update the vector store with the new DOCX.
        await global_rag_chatbot.update_vector_store_with_docx(file_path)
        response_message = f"FAISS index updated and saved to {settings.FAISS_INDEX_PATH}."
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File processing error: {e}")
    finally:
        # Remove the temporary file to avoid storage buildup.
        if os.path.exists(file_path):
            os.remove(file_path)
        try:
            os.rmdir(os.path.dirname(file_path))
        except OSError:
            pass
    
    return JSONResponse(content={"message": response_message})

# --------------------- Endpoint 3: Get Vector Store File Info ---------------------
@app.get("/vector_store_info", response_model=dict)
async def get_vector_store_info(api_key: str = Depends(verify_api_key)):
    """      
    Retrieves information about the vector store.

    **Response:**
    - **num_files**: Number of files in the vector store.
    - **filenames**: A list of filenames in the vector store.

    **Authentication:** Requires a valid API key in the 'app-api-key' header.
    
    """
    try:
        num_files, filenames = await global_rag_chatbot.get_vector_store_file_info()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving vector store info: {e}")
    return JSONResponse(content={"num_files": num_files, "filenames": filenames})

# --------------------- Endpoint 4: Create New Vector Store from Drive ---------------------
@app.post("/create_vector_store_from_drive", response_model=dict)
async def create_vector_store_from_drive(drive_link: str = Form(...), credentials_file: UploadFile = File(...), api_key: str = Depends(verify_api_key),background_tasks: BackgroundTasks = BackgroundTasks):
    """
    Creates a new vector store from files in a specified Google Drive folder.

    **Request (form-data):**
    - **drive_link**: A URL to the Google Drive folder.
    - **credentials_file**: A JSON file containing service account credentials.
    
    **How to Create Your Credentials File for Google Drive:**
        1. **Go to the Google Cloud Console**  
        Visit [console.cloud.google.com](https://console.cloud.google.com/) and select or create a new project.
        2. **Enable the Drive API**  
        In your project, go to **APIs & Services** → **Library**, then search for and enable the **Google Drive API**.
        3. **Create a Service Account**  
        Navigate to **APIs & Services** → **Credentials**, click **Create Credentials** → **Service Account**, and follow the prompts.
        4. **Generate a Key**  
        Once your service account is created, click on it. Under **Keys**, click **Add Key** → **Create new key** → **JSON**. A JSON file with your credentials will download.
        5. **Grant Access**  
        Share the target Google Drive folder with your service account’s email address to allow it to access the files.

    **Response:**
    - **message**: A confirmation message indicating the creation of the new FAISS index.

    **Authentication:** Requires a valid API key in the 'app-api-key' header.
    """
    content = await credentials_file.read(MAX_CREDENTIALS_BYTES + 1)
    if len(content) > MAX_CREDENTIALS_BYTES:
        raise HTTPException(status_code=413, detail="Credentials file is too large.")
    try:
        json.loads(content)
    except ValueError:
        raise HTTPException(status_code=400, detail="Credentials file is not valid JSON.")

    # Create a temporary directory to store the credentials file (owner-only where the OS supports it).
    temp_dir = "temp_creds"
    os.makedirs(temp_dir, mode=0o700, exist_ok=True)
    creds_file_path = os.path.join(temp_dir, f"{uuid.uuid4().hex}.json")

    async def build_from_drive_then_delete_credentials():
        # The service-account key must not outlive the job, whether it succeeds or fails.
        try:
            await global_rag_chatbot.create_new_vector_store_from_drive(drive_link, creds_file_path)
        except Exception as e:
            print(f"Drive vector store build failed: {e}")
        finally:
            if os.path.exists(creds_file_path):
                os.remove(creds_file_path)

    try:
        fd = os.open(creds_file_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(content)

        # Run in the background to avoid request timeouts.
        background_tasks.add_task(build_from_drive_then_delete_credentials)
    except Exception as e:
        if os.path.exists(creds_file_path):
            os.remove(creds_file_path)
        raise HTTPException(status_code=500, detail=f"Error creating new vector store: {e}")
    
    return JSONResponse(content={"message": "Task scheduled. Processing in background."})


# --------------------- Endpoint 5: search bar query response ---------------------
@app.post("/search", response_model=dict)
async def search_endpoint(request: QueryRequest, api_key: str = Depends(verify_api_key)):
    """
    Processes a search query.

    **Request Body:**
    - **query**: The search query string.

    **Response:**
    - **success**: Indicates if the search was successful.
    - **data**: The extracted information from the query.
    - **error**: Any error message if the search fails.

    **Authentication:** Requires a valid API key in the 'app-api-key' header.
    """
    ##TODO: Add search functionality
    
    query = request.query.strip()
    highlighted_query = highlight_entities(query, entities)
    # replace word "Project" with "compound" in the highlighted summary
    highlighted_query = re.sub(r'\bProject\b', 'compound', highlighted_query, flags=re.IGNORECASE)
    try:
        response = await chain.gen_extracted_info(highlighted_query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search processing error: {e}")
    if response.get("success"):
        return JSONResponse(response)
    else:
        raise HTTPException(status_code=500, detail="Search processing error")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=80)
