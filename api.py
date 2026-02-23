"""
API wrapper for MediPhi-MedCode (optional REST API endpoint).

This module provides a Flask-based REST API for the MediPhi-MedCode assistant.
Useful for deploying as a web service.

Install additional dependencies:
    pip install flask flask-cors
"""

from flask import Flask, request, jsonify, send_from_directory, Response, stream_with_context
from flask_cors import CORS
from typing import Optional
import logging
import json

try:
    from med_code import MediPhiChat
    from config import AppConfig
    from exceptions import InvalidInputError, RateLimitError, ModelInferenceError
    MODEL_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import MediPhi components: {e}")
    print("Running in mock mode for UI testing")
    MODEL_AVAILABLE = False
    
    # Mock classes for testing
    class MockMediPhiChat:
        def health_check(self):
            return {
                "status": "healthy",
                "model_loaded": True,
                "memory_usage": "Mock",
                "uptime": "Mock"
            }
        
        def get_metrics(self):
            return {
                "total_requests": 0,
                "successful_responses": 0,
                "error_responses": 0,
                "avg_response_time": 0,
                "recent_queries": []
            }
        
        def generate_response(self, message, max_length=None):
            return f"This is a mock response to: '{message}'. The MediPhi-MedCode model is not loaded."
        
        def clear_history(self):
            pass
    
    class MockAppConfig:
        @classmethod
        def from_env(cls):
            return cls()
    
    class MockInvalidInputError(Exception):
        pass
    
    class MockRateLimitError(Exception):
        pass
    
    class MockModelInferenceError(Exception):
        pass
    
    MediPhiChat = MockMediPhiChat
    AppConfig = MockAppConfig
    InvalidInputError = MockInvalidInputError
    RateLimitError = MockRateLimitError
    ModelInferenceError = MockModelInferenceError


# Initialize Flask app
app = Flask(__name__, static_url_path='/static', static_folder='static')
CORS(app)

# Initialize chat instance
config = AppConfig.from_env()
chat = None

# Initialize the chat instance
try:
    chat = MediPhiChat(config)
    logging.info("MediPhiChat initialized")
except Exception as e:
    logging.warning(f"Failed to initialize MediPhiChat: {e}")
    chat = MediPhiChat(config)  # This will use the mock if import failed


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    if chat is None:
        return jsonify({"status": "initializing"}), 503
    
    health_data = chat.health_check()
    return jsonify({
        "status": health_data.get("status", "healthy"),
        "details": health_data
    }), 200


@app.route('/', methods=['GET'])
def index():
    """Serve the main UI page."""
    return send_from_directory('static', 'index.html')


@app.route('/metrics', methods=['GET'])
def metrics():
    """Metrics endpoint."""
    if chat is None:
        return jsonify({"error": "Model not initialized"}), 503
    
    return jsonify(chat.get_metrics()), 200


@app.route('/generate', methods=['POST'])
def generate():
    """
    Generate a response.
    
    Request body:
        {
            "message": "What is ICD-10 for diabetes?",
            "max_tokens": 512  # optional
        }
    """
    if chat is None:
        return jsonify({"error": "Model not initialized"}), 503
    
    try:
        data = request.get_json()
        
        if not data or 'message' not in data:
            return jsonify({"error": "Missing 'message' in request body"}), 400
        
        message = data['message']
        max_tokens = data.get('max_tokens', None)
        
        response = chat.generate_response(message, max_length=max_tokens)
        
        return jsonify({
            "response": response,
            "status": "success"
        }), 200
        
    except InvalidInputError as e:
        return jsonify({"error": str(e), "type": "invalid_input"}), 400
    
    except RateLimitError as e:
        return jsonify({"error": str(e), "type": "rate_limit"}), 429
    
    except ModelInferenceError as e:
        return jsonify({"error": str(e), "type": "inference_error"}), 500
    
    except Exception as e:
        logging.error(f"Unexpected error: {e}", exc_info=True)
        return jsonify({"error": "Internal server error"}), 500


@app.route('/generate_stream', methods=['POST'])
def generate_stream():
    """
    Generate a streaming response using Server-Sent Events (SSE).
    
    Request body:
        {
            "message": "What is ICD-10 for diabetes?",
            "max_tokens": 512  # optional
        }
    
    Returns:
        Server-Sent Events stream with tokens as they are generated.
    """
    if chat is None:
        return jsonify({"error": "Model not initialized"}), 503
    
    try:
        data = request.get_json()
        
        if not data or 'message' not in data:
            return jsonify({"error": "Missing 'message' in request body"}), 400
        
        message = data['message']
        max_tokens = data.get('max_tokens', None)
        
        def generate_sse():
            """Generator function for Server-Sent Events."""
            try:
                for token in chat.generate_response_stream(message, max_length=max_tokens):
                    # Send each token as a Server-Sent Event
                    yield f"data: {json.dumps({'token': token})}\n\n"
                
                # Send completion event
                yield f"data: {json.dumps({'done': True})}\n\n"
                
            except InvalidInputError as e:
                yield f"data: {json.dumps({'error': str(e), 'type': 'invalid_input'})}\n\n"
            
            except RateLimitError as e:
                yield f"data: {json.dumps({'error': str(e), 'type': 'rate_limit'})}\n\n"
            
            except ModelInferenceError as e:
                yield f"data: {json.dumps({'error': str(e), 'type': 'inference_error'})}\n\n"
            
            except Exception as e:
                logging.error(f"Streaming error: {e}", exc_info=True)
                yield f"data: {json.dumps({'error': 'Internal server error'})}\n\n"
        
        return Response(
            stream_with_context(generate_sse()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'X-Accel-Buffering': 'no',
                'Connection': 'keep-alive'
            }
        )
        
    except Exception as e:
        logging.error(f"Unexpected error: {e}", exc_info=True)
        return jsonify({"error": "Internal server error"}), 500


@app.route('/clear', methods=['POST'])
def clear_history():
    """Clear conversation history."""
    if chat is None:
        return jsonify({"error": "Model not initialized"}), 503
    
    chat.clear_history()
    return jsonify({"status": "success", "message": "History cleared"}), 200


def run_api(host='0.0.0.0', port=5000, debug=False):
    """Run the API server."""
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    run_api(debug=True)
