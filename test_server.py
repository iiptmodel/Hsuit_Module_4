"""
Simple test server for the Medical UI
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import json
import time

app = Flask(__name__, static_url_path='/static', static_folder='static')
CORS(app)

# Mock data
mock_health = {
    "status": "healthy",
    "model_loaded": True,
    "memory_usage": "1.2 GB",
    "uptime": "2 hours 15 minutes"
}

mock_metrics = {
    "total_requests": 42,
    "successful_responses": 40,
    "error_responses": 2,
    "avg_response_time": 1250,
    "recent_queries": [
        "What is ICD-10 for diabetes?",
        "CPT code for colonoscopy",
        "Medical billing guidelines"
    ]
}

@app.route('/')
def index():
    """Serve the main UI page."""
    return send_from_directory('static', 'index.html')

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify(mock_health), 200

@app.route('/metrics', methods=['GET'])
def metrics():
    """Metrics endpoint."""
    return jsonify(mock_metrics), 200

@app.route('/generate', methods=['POST'])
def generate():
    """Generate a response."""
    try:
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({"error": "Missing 'message' in request body"}), 400

        message = data['message']

        # Mock responses based on input
        if 'diabetes' in message.lower():
            response = "For diabetes mellitus, the ICD-10 codes are:\n• E10-E14: Diabetes mellitus\n• E11: Type 2 diabetes mellitus\n• E10.9: Type 1 diabetes mellitus without complications"
        elif 'icd' in message.lower():
            response = "ICD-10-CM (International Classification of Diseases, 10th Revision, Clinical Modification) is used for medical diagnosis coding in the United States."
        elif 'cpt' in message.lower():
            response = "CPT (Current Procedural Terminology) codes are used to describe medical, surgical, and diagnostic services provided by healthcare professionals."
        else:
            response = f"Thank you for your question: '{message}'. This is a mock response from the MediPhi-MedCode assistant. In a real implementation, this would be answered by the medical coding AI model."

        return jsonify({
            "response": response,
            "status": "success"
        }), 200

    except Exception as e:
        return jsonify({"error": "Internal server error"}), 500

@app.route('/clear', methods=['POST'])
def clear_history():
    """Clear conversation history."""
    return jsonify({"status": "success", "message": "History cleared"}), 200

if __name__ == '__main__':
    print("Starting Medical UI Test Server...")
    print("Open http://localhost:5000 in your browser")
    app.run(host='0.0.0.0', port=5000, debug=True)