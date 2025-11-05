# Development and Deployment Guide

## Table of Contents
1. [Development Setup](#development-setup)
2. [Running Tests](#running-tests)
3. [Code Quality](#code-quality)
4. [Deployment](#deployment)
5. [Monitoring](#monitoring)
6. [Troubleshooting](#troubleshooting)

## Development Setup

### Prerequisites
- Python 3.8+
- CUDA-capable GPU (recommended) or 16GB+ RAM
- Git

### Local Development

1. **Clone and setup environment:**
```bash
git clone <repository-url>
cd medical
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your settings
```

4. **Run the application:**
```bash
python med_code.py
```

## Running Tests

### Unit Tests
```bash
# Run all tests
python -m pytest test_mediphi.py -v

# Run specific test class
python -m pytest test_mediphi.py::TestValidators -v

# Run with coverage
python -m pytest test_mediphi.py --cov=. --cov-report=html
open htmlcov/index.html  # View coverage report
```

### Integration Tests
```bash
# Run examples (requires model to be loaded)
python examples.py
```

## Code Quality

### Linting
```bash
# Check code style
flake8 *.py

# Auto-format code
black *.py
```

### Type Checking
```bash
mypy *.py
```

### Pre-commit Checks
```bash
# Install pre-commit hooks (optional)
pip install pre-commit
pre-commit install

# Run manually
pre-commit run --all-files
```

## Deployment

### Docker Deployment

1. **Build image:**
```bash
docker build -t mediphi-medcode:latest .
```

2. **Run container:**
```bash
# With GPU support
docker run -it --gpus all \
  -e MEDIPHI_LOG_LEVEL=INFO \
  -v $(pwd)/logs:/app/logs \
  mediphi-medcode:latest

# CPU only
docker run -it \
  -e MEDIPHI_LOG_LEVEL=INFO \
  -v $(pwd)/logs:/app/logs \
  mediphi-medcode:latest
```

3. **Run with docker-compose:**
```yaml
# docker-compose.yml
version: '3.8'
services:
  mediphi:
    build: .
    runtime: nvidia
    environment:
      - MEDIPHI_LOG_LEVEL=INFO
      - MEDIPHI_ENV=production
    volumes:
      - ./logs:/app/logs
    stdin_open: true
    tty: true
```

```bash
docker-compose up
```

### Production Deployment

#### REST API Server

1. **Install API dependencies:**
```bash
pip install flask flask-cors gunicorn
```

2. **Run with Gunicorn:**
```bash
gunicorn -w 1 -b 0.0.0.0:5000 \
  --timeout 300 \
  --worker-class sync \
  api:app
```

3. **Nginx configuration:**
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 300s;
    }
}
```

#### Systemd Service

Create `/etc/systemd/system/mediphi.service`:

```ini
[Unit]
Description=MediPhi-MedCode Service
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/medical
Environment="PATH=/path/to/venv/bin"
ExecStart=/path/to/venv/bin/python med_code.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable mediphi
sudo systemctl start mediphi
sudo systemctl status mediphi
```

## Monitoring

### Logs

View logs:
```bash
tail -f mediphi.log

# With filtering
tail -f mediphi.log | grep ERROR
```

### Metrics

Monitor performance:
```python
from med_code import MediPhiChat

chat = MediPhiChat()
# ... use the chat ...

# Get metrics
metrics = chat.get_metrics()
print(f"Success rate: {metrics['success_rate']:.1f}%")
print(f"Avg inference time: {metrics['avg_inference_time_seconds']:.2f}s")
```

### Health Checks

```bash
# If using API
curl http://localhost:5000/health

# Response:
# {
#   "status": "healthy",
#   "model_loaded": true,
#   "device": "cuda:0"
# }
```

## Troubleshooting

### Common Issues

#### 1. CUDA Out of Memory
**Error:** `CUDA out of memory`

**Solutions:**
- Reduce `max_new_tokens` in config
- Use CPU instead: `export CUDA_VISIBLE_DEVICES=""`
- Ensure no other processes are using GPU

#### 2. Model Download Issues
**Error:** `Connection error when downloading model`

**Solutions:**
```bash
# Set cache directory
export TRANSFORMERS_CACHE=/path/to/cache

# Use mirror (China)
export HF_ENDPOINT=https://hf-mirror.com

# Download manually
python -c "from transformers import AutoModel; AutoModel.from_pretrained('microsoft/MediPhi-MedCode')"
```

#### 3. Import Errors
**Error:** `ModuleNotFoundError`

**Solutions:**
```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Check virtual environment
which python  # Should point to venv
```

#### 4. Rate Limit Errors
**Error:** `Rate limit exceeded`

**Solutions:**
- Wait for cooldown period
- Increase rate limit in config
- Use `clear` command to reset

### Debug Mode

Enable debug logging:
```bash
export MEDIPHI_LOG_LEVEL=DEBUG
export MEDIPHI_ENV=development
python med_code.py
```

### Performance Tuning

#### Optimize Inference Speed

1. **Use GPU:**
```bash
# Check GPU availability
python -c "import torch; print(torch.cuda.is_available())"
```

2. **Adjust generation parameters:**
```python
config.model.max_new_tokens = 256  # Shorter responses
config.model.temperature = 0.5     # More deterministic
```

3. **Reduce conversation history:**
```python
config.security.max_conversation_history = 5
```

#### Optimize Memory Usage

1. **Use quantization:**
```python
config.model.load_in_4bit = True  # Already default
```

2. **Clear conversation regularly:**
```python
chat.clear_history()
```

### Security Hardening

1. **Update blocked patterns:**
```python
config.security.blocked_patterns.append(r"custom_pattern")
```

2. **Adjust rate limiting:**
```python
config.security.max_requests_per_minute = 5  # Stricter limit
```

3. **Enable all security features:**
```python
config.security.enable_rate_limiting = True
config.security.max_input_length = 500  # Shorter limit
```

## Backup and Recovery

### Backup Conversation History
```python
import json

# Save history
with open('conversation_backup.json', 'w') as f:
    json.dump(chat.conversation_history, f)

# Restore history
with open('conversation_backup.json', 'r') as f:
    chat.conversation_history = json.load(f)
```

### Backup Logs
```bash
# Rotate logs
tar -czf logs_$(date +%Y%m%d).tar.gz mediphi.log*
```

## Performance Benchmarks

Typical performance on different hardware:

| Hardware | Inference Time | Memory Usage |
|----------|---------------|--------------|
| RTX 3090 | 1-2s | 6GB VRAM |
| RTX 3060 | 2-4s | 8GB VRAM |
| CPU (16GB RAM) | 10-20s | 12GB RAM |

## Support

For issues or questions:
1. Check logs: `tail -f mediphi.log`
2. Run health check: `chat.health_check()`
3. Check metrics: `chat.get_metrics()`
4. Enable debug mode
5. Create GitHub issue with logs

---

Last updated: 2025-10-26
