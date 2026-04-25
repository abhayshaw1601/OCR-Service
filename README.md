# NexusImpact OCR Engine

A modular microservice architecture for multi-stage OCR and data extraction, specialized for handwritten documents in multiple Indian languages.

## Architecture

```mermaid
graph TD
    User((User/Client)) -->|Upload Image| BE[Node.js Backend]
    BE -->|Forward Data| AI[Python AI Microservice]
    
    subgraph AI Service Pipeline
        AI -->|Stage 1| DL[Docling: Layout Analysis]
        DL -->|Stage 2| SV[Sarvam AI: Handwriting OCR]
        SV -->|Stage 3| LX[LangExtract: JSON Structuring]
    end
    
    LX -->|Structured JSON| BE
    BE -->|Persistence| DB[(MongoDB)]
    BE -->|Response| User
```

## Technical Overview

This engine employs a three-stage pipeline to ensure high-fidelity extraction from unstructured handwritten data:

1.  **Layout Analysis (Docling)**: Extracts structural components such as tables, headers, and semantic reading order.
2.  **Handwriting Recognition (Sarvam AI)**: Processes handwriting using models optimized for 22+ Indian languages and mixed-script (Hinglish) content.
3.  **Data Structuring (LangExtract & Gemini)**: Utilizes Large Language Models to normalize OCR output, correct errors, and map data to a predefined JSON schema.

## Getting Started

### 1. AI Microservice (Python)
Requirements: Python 3.10+
Location: `/ai-service`

```bash
cd ai-service
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# Unix/MacOS
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 2. Backend API (Node.js)
Requirements: Node.js 18+
Location: `/backend`

```bash
cd backend
npm install
npm run dev
```

## Developer API Reference

The AI microservice can be integrated into external systems as a standalone REST API.

### Endpoint Specifications
*   **Method**: POST
*   **URL**: `http://localhost:8000/extract-survey`
*   **Query Parameters**: `language` (Optional, default: `hi-IN`). Supports BCP-47 codes.
*   **Request Body**: `multipart/form-data` with a `file` field.

### Integration Example (Node.js)

```javascript
const axios = require('axios');
const FormData = require('form-data');
const fs = require('fs');

async function processDocument(filePath, language = 'hi-IN') {
    const url = `http://localhost:8000/extract-survey?language=${language}`;
    const formData = new FormData();
    formData.append('file', fs.createReadStream(filePath));

    try {
        const response = await axios.post(url, formData, {
            headers: formData.getHeaders(),
            timeout: 60000 
        });
        return response.data;
    } catch (error) {
        throw new Error(`OCR processing failed: ${error.message}`);
    }
}
```

## Configuration

### AI Service (.env)
*   `sarvam_api`: API key for Sarvam AI services.
*   `GEMINI_API_KEY`: API key for Google Gemini (Google AI Studio).

### Backend Service (.env)
*   `MONGODB_URI`: Connection string for the MongoDB instance.
*   `AI_SERVICE_URL`: URL of the AI microservice endpoint.

## Operational Constraints
*   **Processing Time**: The pipeline requires 15-40 seconds per request depending on document complexity.
*   **Payload Limit**: Maximum recommended file size is 10MB.
*   **Reliability**: Ensure client-side timeouts are set to at least 60 seconds.
## Deployment

To make this system accessible globally, it is recommended to deploy the components as separate services.

### 1. AI Microservice (Python)
The AI service requires approximately 2GB to 4GB of RAM to handle layout analysis models.
*   **Recommended Platforms**: DigitalOcean Droplets, AWS EC2 (t3.medium or larger), or Google Cloud Run.
*   **Strategy**: Containerize using Docker to ensure all C++ dependencies for Docling are correctly installed in the production environment.

### 2. Backend API (Node.js)
*   **Recommended Platforms**: Render, Railway, or Heroku.
*   **Strategy**: Standard Node.js deployment. Ensure the `AI_SERVICE_URL` environment variable points to your deployed AI microservice.

### 3. Database
*   **Recommended Platforms**: MongoDB Atlas.
*   **Strategy**: Use the Managed MongoDB service to handle scaling and backups automatically.

## Production Checklist
*   [ ] Set `DEBUG=False` in the AI service production environment.
*   [ ] Implement rate limiting on the `/upload` endpoint in the Node.js backend.
*   [ ] Use a production-grade WSGI server like `Gunicorn` with `Uvicorn` workers for the Python service.
*   [ ] Configure CORS in both services to only allow requests from your authorized frontend domain.
