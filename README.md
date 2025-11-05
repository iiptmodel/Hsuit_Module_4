# MediPhi-MedCode: Production-Grade Medical Coding Assistant

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A production-grade medical coding assistant powered by Microsoft's MediPhi-MedCode model, designed for healthcare professionals to assist with ICD-10, CPT coding, and medical documentation review.

## 🌟 Features

### Core Functionality
- **Medical Coding Assistance**: ICD-10 and CPT code recommendations
- **4-bit Quantization**: Efficient memory usage for running on consumer hardware
- **Conversational Interface**: Natural language interaction with context preservation

### Production-Grade Features
- ✅ **Comprehensive Error Handling**: Custom exceptions and graceful error recovery
- ✅ **Structured Logging**: Rotating file logs with configurable levels
- ✅ **Input Validation**: Protection against prompt injection and malicious inputs
- ✅ **Rate Limiting**: Configurable request throttling
- ✅ **Performance Monitoring**: Real-time metrics and health checks
- ✅ **Configuration Management**: Environment variables and config file support
- ✅ **Type Safety**: Full type hints throughout the codebase
- ✅ **Comprehensive Testing**: Unit tests with >80% coverage
- ✅ **Security**: Input sanitization and validation

## 📋 Requirements

- Python 3.8 or higher
- CUDA-capable GPU (recommended) or CPU with sufficient RAM (16GB+)
- 8GB+ GPU memory for optimal performance

## 🚀 Quick Start

### Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/mediphi-medcode.git
cd mediphi-medcode
```

2. Create a virtual environment:
```bash
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

### Basic Usage

```bash
python med_code.py
```

### Configuration

#### Environment Variables

```bash
# Model Configuration
export MEDIPHI_MODEL_NAME="microsoft/MediPhi-MedCode"
export MEDIPHI_TEMPERATURE="0.7"
export MEDIPHI_MAX_TOKENS="512"

# Security Configuration
export MEDIPHI_MAX_INPUT_LENGTH="1000"
export MEDIPHI_RATE_LIMIT="10"

# Logging Configuration
export MEDIPHI_LOG_LEVEL="INFO"
export MEDIPHI_LOG_FILE="mediphi.log"

# Environment
export MEDIPHI_ENV="production"
```

#### Configuration File

Create a `config.json` file:

```json
{
  "model": {
    "name": "microsoft/MediPhi-MedCode",
    "temperature": 0.7,
    "max_new_tokens": 512
  },
  "security": {
    "max_input_length": 1000,
    "max_requests_per_minute": 10
  },
  "logging": {
    "level": "INFO",
    "log_file": "mediphi.log"
  }
}
```

## 📖 Usage Examples

### Interactive Chat

```
You: What is the ICD-10 code for type 2 diabetes?

MediPhi-MedCode: The ICD-10 code for type 2 diabetes mellitus 
is E11. More specific codes depend on whether there are 
complications...

You: What about with diabetic neuropathy?

MediPhi-MedCode: For type 2 diabetes with diabetic neuropathy, 
you would use E11.4x codes...
```

### Commands

- `clear` - Clear conversation history
- `metrics` - Show performance metrics
- `health` - Show system health status
- `quit` / `exit` - Exit the application

### Programmatic Usage

```python
from med_code import MediPhiChat
from config import AppConfig

# Initialize with custom config
config = AppConfig.from_env()
chat = MediPhiChat(config)

# Generate response
response = chat.generate_response("What is ICD-10 for hypertension?")
print(response)

# Get metrics
metrics = chat.get_metrics()
print(f"Success rate: {metrics['success_rate']:.1f}%")

# Health check
health = chat.health_check()
print(f"Status: {health['status']}")
```

## 🏗️ Architecture

```
mediphi-medcode/
├── med_code.py          # Main application
├── config.py            # Configuration management
├── exceptions.py        # Custom exceptions
├── logger.py            # Logging setup
├── validators.py        # Input validation and rate limiting
├── metrics.py           # Performance monitoring
├── test_mediphi.py      # Unit tests
├── requirements.txt     # Dependencies
├── README.md           # Documentation
├── Dockerfile          # Container definition
└── .env.example        # Environment variables template
```

## 🧪 Testing

Run the test suite:

```bash
# Run all tests
python -m pytest test_mediphi.py -v

# Run with coverage
python -m pytest test_mediphi.py --cov=. --cov-report=html

# Run specific test class
python -m pytest test_mediphi.py::TestValidators -v
```

## 📊 Monitoring

### Performance Metrics

The application tracks:
- Total requests processed
- Success/failure rates
- Average inference time
- Tokens generated per request
- Error counts by type

Access metrics in the chat:
```
You: metrics
```

Or programmatically:
```python
metrics = chat.get_metrics()
```

### Health Checks

Check system health:
```
You: health
```

Returns:
- Model load status
- Device information
- Conversation history length
- Overall health status

## 🔒 Security

### Input Validation
- Maximum input length enforcement
- Prompt injection detection
- Malicious pattern blocking
- Input sanitization

### Rate Limiting
- Configurable requests per minute
- Per-session rate limiting
- Automatic cooldown periods

### Logging
- Sensitive data filtering
- Rotating log files
- Configurable retention

## 🐳 Docker Deployment

Build and run with Docker:

```bash
# Build image
docker build -t mediphi-medcode .

# Run container
docker run -it --gpus all \
  -e MEDIPHI_LOG_LEVEL=INFO \
  -v $(pwd)/logs:/app/logs \
  mediphi-medcode
```

## 🔧 Configuration Reference

### ModelConfig
- `name`: Model identifier (default: "microsoft/MediPhi-MedCode")
- `max_input_length`: Maximum input tokens (default: 2048)
- `max_new_tokens`: Maximum tokens to generate (default: 512)
- `temperature`: Sampling temperature (default: 0.7)
- `top_p`: Nucleus sampling parameter (default: 0.9)
- `repetition_penalty`: Repetition penalty (default: 1.1)

### SecurityConfig
- `max_input_length`: Maximum input characters (default: 1000)
- `max_conversation_history`: Max messages to keep (default: 10)
- `enable_rate_limiting`: Enable/disable rate limiting (default: true)
- `max_requests_per_minute`: Rate limit threshold (default: 10)

### LoggingConfig
- `level`: Log level (default: "INFO")
- `log_file`: Log file path (default: "mediphi.log")
- `max_bytes`: Max log file size (default: 10MB)
- `backup_count`: Number of backup files (default: 5)

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## ⚠️ Disclaimer

This tool is designed to **assist** healthcare professionals with medical coding. 
Always verify codes with official coding manuals (ICD-10-CM, CPT) and consult 
with qualified medical coding specialists. This tool should not be used as the 
sole source for billing or medical coding decisions.

## 📄 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- Microsoft for the MediPhi-MedCode model
- Hugging Face for the transformers library
- The open-source community

## 📞 Support

For issues, questions, or contributions:
- Create an issue on GitHub
- Email: support@example.com
- Documentation: https://docs.example.com

## 🗺️ Roadmap

- [ ] REST API endpoint
- [ ] Web interface
- [ ] Batch processing mode
- [ ] Integration with EHR systems
- [ ] Multi-language support
- [ ] Fine-tuning capabilities
- [ ] Advanced analytics dashboard

---

**Note**: This is a demonstration project. Ensure compliance with HIPAA and other 
healthcare regulations when deploying in production environments.
