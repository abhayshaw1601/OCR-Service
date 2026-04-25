const express = require('express');
const mongoose = require('mongoose');
const cors = require('cors');
const multer = require('multer');
const axios = require('axios');
const FormData = require('form-data');

const app = express();

// Middleware
app.use(cors());
app.use(express.json());

// MongoDB connection
mongoose.connect(process.env.MONGODB_URI || 'mongodb://127.0.0.1:27017/ocr_surveys')
    .then(() => console.log('MongoDB Connected'))
    .catch(err => console.error('MongoDB connection error:', err));

// Define Need Schema based on the Python service extraction
const needSchema = new mongoose.Schema({
    location: String,
    issue_type: String,
    urgency: Number,
    description: String,
    createdAt: {
        type: Date,
        default: Date.now
    }
});

const Need = mongoose.model('Need', needSchema);

// Configure Multer for file uploads (in-memory storage)
const storage = multer.memoryStorage();
const upload = multer({ storage: storage });

// API Route for upload
app.post('/upload', upload.single('file'), async (req, res) => {
    try {
        if (!req.file) {
            return res.status(400).json({ error: "No file uploaded." });
        }

        const formData = new FormData();
        formData.append('file', req.file.buffer, req.file.originalname);

        // Call the Python Microservice
        const language = req.body.language || 'hi-IN';
        const aiServiceUrl = (process.env.AI_SERVICE_URL || 'http://127.0.0.1:8000/extract-survey') + `?language=${language}`;

        const aiResponse = await axios.post(aiServiceUrl, formData, {
            headers: formData.getHeaders()
        });

        // Log the received data for debugging
        console.log("Data received from AI Service:", aiResponse.data);

        // Ensure data is an object
        let extractedData = aiResponse.data;
        if (typeof extractedData === 'string') {
            extractedData = JSON.parse(extractedData);
        }

        // Clean urgency (convert string '4' to number 4)
        if (extractedData.urgency) {
            extractedData.urgency = Number(extractedData.urgency);
        }

        // Save the resulting JSON to MongoDB
        const newNeed = await Need.create(extractedData);
        res.status(200).json({
            message: "Survey processed successfully",
            data: newNeed
        });
    } catch (error) {
        console.error("Error during AI processing or DB save:", error.message);
        if (error.response) {
            console.error("AI Service responded with:", error.response.data);
        }
        res.status(500).json({ error: "AI Processing Failed" });
    }
});

// Basic health check route
app.get('/', (req, res) => {
    res.send('OCR Backend is running');
});

// Start Server
const PORT = process.env.PORT || 5000;
app.listen(PORT, () => {
    console.log(`Backend server running on port ${PORT}`);
});