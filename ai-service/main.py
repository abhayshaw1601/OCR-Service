from fastapi import FastAPI, UploadFile, File
from docling.document_converter import DocumentConverter
from sarvamai import SarvamAI
import langextract as lx
import dotenv 
import os
import asyncio
from docling.datamodel.base_models import DocumentStream
import io
import tempfile
import zipfile
app = FastAPI()
converter = DocumentConverter()


dotenv.load_dotenv()

sarvam = SarvamAI(api_subscription_key=os.getenv("sarvam_api"))

@app.post("/extract-survey")
async def extract_survey(file: UploadFile = File(...), language: str = "hi-IN"):
    print(f"--- Processing new file: {file.filename} (Language: {language}) ---")
    
    # Read file content into memory
    file_bytes = await file.read()
    
    # 1. Docling handles the layout
    print("[1/3] Converting document layout with Docling...")
    
    # Use DocumentStream to properly pass the file-like object to Docling
    source = DocumentStream(name=file.filename, stream=io.BytesIO(file_bytes))
    
    # Run conversion in a thread to avoid blocking the event loop
    result = await asyncio.to_thread(converter.convert, source)
    
    layout_md = result.document.export_to_markdown()
    print("      Layout conversion complete.")
    
    # 2. Sarvam handles the Indian Handwriting OCR
    print("[2/3] Extracting handwriting with Sarvam AI...")
    
    # Create a temporary file because the SDK's upload_file expects a path
    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        # Create a document intelligence job with the specified language
        job = sarvam.document_intelligence.create_job(
            language=language, 
            output_format="md"
        )
        
        # Upload, Start, and Wait for the job to complete
        job.upload_file(tmp_path)
        job.start()
        print("      Job started. Waiting for Sarvam AI processing...")
        
        # wait_until_complete is synchronous, so we run it in a thread
        await asyncio.to_thread(job.wait_until_complete)
        
        # Download results
        output_path = "sarvam_result.zip"
        job.download_output(output_path)
        
        ocr_text = ""
        if zipfile.is_zipfile(output_path):
            with zipfile.ZipFile(output_path, 'r') as zip_ref:
                # Find the first .md file in the zip
                md_files = [f for f in zip_ref.namelist() if f.endswith('.md')]
                if md_files:
                    with zip_ref.open(md_files[0]) as f:
                        ocr_text = f.read().decode("utf-8", errors="ignore")
                else:
                    # Fallback: read first file if no .md found
                    with zip_ref.open(zip_ref.namelist()[0]) as f:
                        ocr_text = f.read().decode("utf-8", errors="ignore")
        else:
            with open(output_path, "r", encoding="utf-8", errors="ignore") as f:
                ocr_text = f.read()
            
        # Cleanup the result file
        if os.path.exists(output_path):
            os.remove(output_path)
            
    finally:
        # Cleanup the temporary upload file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    print(f"      OCR Extraction complete. Preview: {str(ocr_text)[:100]}...")
    
    # 3. LangExtract structures it into JSON
    print("[3/3] Structuring data into JSON with LangExtract...")
    schema = {
        "location": "string",
        "issue_type": "string",
        "urgency": "number (1-5)",
        "description": "string"
    }
    
    # LangExtract requires examples to use its own Extraction classes
    example = lx.data.ExampleData(
        text="Complaint about broken street lights in Indiranagar. Urgency: 5.",
        extractions=[
            lx.data.Extraction(extraction_class="location", extraction_text="Indiranagar", group_index=0),
            lx.data.Extraction(extraction_class="issue_type", extraction_text="street lights", group_index=0),
            lx.data.Extraction(extraction_class="urgency", extraction_text="5", group_index=0),
            lx.data.Extraction(extraction_class="description", extraction_text="broken street lights", group_index=0),
        ]
    )
    
    # Use prompt_description instead of schema, and pass ocr_text positionally
    extraction_result = lx.extract(
        ocr_text,
        prompt_description=f"Extract structured survey data based on this schema: {schema}",
        examples=[example],
        model_id="gemini-2.5-flash-lite",
        api_key=os.getenv("GEMINI_API_KEY")
    )
    
    # LangExtract returns an AnnotatedDocument with a list of Extraction objects
    # We need to merge them into a single dictionary for your MongoDB
    final_data = {}
    
    # Handle both single document and list of documents
    doc = extraction_result[0] if isinstance(extraction_result, list) else extraction_result
    
    if doc and doc.extractions:
        for ext in doc.extractions:
            # map the 'extraction_class' (field name) to its 'extraction_text' (value)
            final_data[ext.extraction_class] = ext.extraction_text

    # Ensure all required fields exist (even if empty)
    extracted_json = {
        "location": final_data.get("location"),
        "issue_type": final_data.get("issue_type"),
        "urgency": final_data.get("urgency"),
        "description": final_data.get("description")
    }
        
    print("--- Processing complete! ---")
    print(f"Extracted Data: {extracted_json}")
    
    return extracted_json