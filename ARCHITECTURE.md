# MediPhi-MedCode System Architecture

## 🏗️ **High-Level Architecture Overview**

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           MediPhi-MedCode System                            │
│                          Medical Coding Assistant                           │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                        ┌───────────────┴───────────────┐
                        │                               │
            ┌───────────▼───────────┐       ┌───────────▼───────────┐
            │   Core Engine        │       │   Web Interface       │
            │   (med_code.py)      │       │   (static/, api.py)    │
            └─────────────────────┘       └─────────────────────┘
                        │                               │
            ┌───────────▼───────────┐       ┌───────────▼───────────┐
            │   Configuration      │       │   REST API Layer      │
            │   (config.py)        │       │   (Flask-based)       │
            └─────────────────────┘       └─────────────────────┘
                        │                               │
            ┌───────────▼───────────┐       ┌───────────▼───────────┐
            │   Security &         │       │   Frontend UI         │
            │   Validation         │       │   (HTML/CSS/JS)       │
            │   (validators.py)    │       └─────────────────────┘
            └─────────────────────┘
                        │
            ┌───────────▼───────────┐
            │   Monitoring &       │
            │   Observability      │
            │   (metrics.py,       │
            │    logger.py)        │
            └─────────────────────┘
                        │
            ┌───────────▼───────────┐
            │   Error Handling     │
            │   (exceptions.py)    │
            └─────────────────────┘
```

## 📋 **Component Breakdown**

### 1. **Core Engine (`med_code.py`)**
**Purpose**: Main business logic and AI model interface

**Key Classes**:
- `MediPhiChat`: Main orchestrator class
  - Model loading and inference
  - Conversation management
  - Response generation

**Responsibilities**:
- Load Microsoft's MediPhi-MedCode model with 4-bit quantization
- Handle conversation context and history
- Generate medical coding responses
- Provide CLI interface

**Architecture Pattern**: **Facade Pattern** - Single entry point for all AI operations

---

### 2. **Configuration Management (`config.py`)**
**Purpose**: Centralized configuration management

**Key Classes**:
- `AppConfig`: Main configuration container
- `ModelConfig`: AI model settings
- `SecurityConfig`: Security and validation settings
- `LoggingConfig`: Logging configuration

**Features**:
- Environment variable support
- JSON file configuration
- Configuration validation
- Type-safe settings

**Architecture Pattern**: **Configuration Object Pattern**

---

### 3. **Security & Validation (`validators.py`)**
**Purpose**: Input sanitization and security

**Key Classes**:
- `InputValidator`: Input validation and sanitization
- `RateLimiter`: Request rate limiting

**Security Features**:
- Prompt injection prevention
- Input length limits
- Rate limiting (requests per minute)
- Content filtering

**Architecture Pattern**: **Validation Pipeline Pattern**

---

### 4. **Monitoring & Observability (`metrics.py`, `logger.py`)**
**Purpose**: System monitoring and logging

**Key Components**:
- `Metrics`: Performance tracking
- `PerformanceMonitor`: Operation timing
- `setup_logger`: Structured logging

**Monitoring Features**:
- Request/response metrics
- Error tracking
- Performance timing
- Rotating log files

**Architecture Pattern**: **Observer Pattern** with metrics collection

---

### 5. **Error Handling (`exceptions.py`)**
**Purpose**: Structured error management

**Exception Hierarchy**:
```
MediPhiError (Base)
├── ModelLoadError
├── ModelInferenceError
├── InvalidInputError
├── ConfigurationError
├── RateLimitError
└── TokenLimitError
```

**Architecture Pattern**: **Exception Hierarchy Pattern**

---

### 6. **REST API Layer (`api.py`)**
**Purpose**: Web service interface

**Technology**: Flask + Flask-CORS

**API Endpoints**:
- `GET /`: Serve web UI
- `GET /health`: Health check
- `GET /metrics`: Performance metrics
- `POST /generate`: Generate response
- `POST /clear`: Clear history

**Features**:
- CORS support
- JSON responses
- Error handling
- Static file serving

**Architecture Pattern**: **REST API Pattern**

---

### 7. **Web Interface (`static/`)**
**Purpose**: User interface for medical professionals

**Components**:
- `index.html`: Main UI layout
- `style.css`: Medical-themed styling
- `app.js`: Frontend logic and API calls

**Features**:
- Real-time chat interface
- Health status dashboard
- Metrics visualization
- Responsive design
- Medical color scheme

**Architecture Pattern**: **SPA (Single Page Application)**

---

## 🔄 **Data Flow Architecture**

```
User Input
    ↓
Web UI (HTML/JS)
    ↓
REST API (Flask)
    ↓
Input Validation
    ↓
Rate Limiting
    ↓
MediPhiChat Core
    ↓
Model Inference
    ↓
Response Generation
    ↓
Metrics Recording
    ↓
Response Formatting
    ↓
API Response
    ↓
UI Update
```

## 🗂️ **File Structure & Dependencies**

```
medical/
├── 📄 med_code.py          # Core engine & CLI
├── 📄 api.py              # REST API server
├── 📄 config.py           # Configuration management
├── 📄 validators.py       # Security & validation
├── 📄 metrics.py          # Monitoring & metrics
├── 📄 logger.py           # Logging system
├── 📄 exceptions.py       # Error handling
├── 📄 test_server.py     # UI test server
├── 📁 static/             # Web interface
│   ├── 📄 index.html      # Main UI
│   ├── 📄 css/style.css   # Styling
│   └── 📄 js/app.js       # Frontend logic
├── 📄 requirements.txt    # Python dependencies
├── 📄 Dockerfile          # Containerization
├── 📄 setup.cfg          # Package config
└── 📄 *.md               # Documentation
```

## 🔗 **Dependency Relationships**

```
med_code.py
    ↓ imports
config.py ← validators.py ← exceptions.py
    ↓
metrics.py ← logger.py
    ↓
api.py (Flask server)
    ↓ serves
static/ (Web UI)
```

## 🚀 **Deployment Architecture**

### **Containerized Deployment**
```dockerfile
FROM nvidia/cuda:11.8.0-base-ubuntu22.04
├── Python 3.10 + pip
├── MediPhi-MedCode model (auto-downloaded)
├── Flask web server
└── Logging to mounted volumes
```

### **Environment Configuration**
- **Development**: Local CLI + optional API
- **Production**: Docker container + REST API
- **Cloud**: Kubernetes deployment with GPU support

## 🛡️ **Security Architecture**

### **Defense in Depth Layers**:
1. **Input Validation**: Length limits, content filtering
2. **Rate Limiting**: Request throttling per user
3. **Prompt Injection Prevention**: Pattern matching
4. **Error Handling**: No sensitive data leakage
5. **Logging**: Audit trail for all operations

### **Security Controls**:
- Environment-based configuration
- No hardcoded secrets
- Input sanitization
- CORS protection
- Request validation

## 📊 **Monitoring Architecture**

### **Metrics Collected**:
- Request count and success rates
- Response times and token counts
- Error types and frequencies
- Model performance metrics
- System health indicators

### **Logging Levels**:
- **DEBUG**: Detailed operation tracing
- **INFO**: Normal operations and metrics
- **WARNING**: Potential issues
- **ERROR**: Failures requiring attention
- **CRITICAL**: System-level failures

## 🔄 **Integration Points**

### **External Dependencies**:
- **Hugging Face Transformers**: Model loading and inference
- **PyTorch**: Deep learning framework
- **BitsAndBytes**: 4-bit quantization
- **Flask**: Web framework
- **CUDA**: GPU acceleration

### **Internal APIs**:
- **MediPhiChat.generate_response()**: Core AI functionality
- **MediPhiChat.health_check()**: System status
- **MediPhiChat.get_metrics()**: Performance data
- **InputValidator.validate_input()**: Security validation

## 🎯 **Design Patterns Used**

1. **Factory Pattern**: Configuration loading (`AppConfig.from_env()`)
2. **Singleton Pattern**: Global metrics and logger instances
3. **Observer Pattern**: Metrics collection and monitoring
4. **Strategy Pattern**: Different validation strategies
5. **Facade Pattern**: Simplified API for complex operations
6. **Template Method**: Standardized error handling
7. **Decorator Pattern**: Performance monitoring wrapper

## 📈 **Scalability Considerations**

### **Horizontal Scaling**:
- Stateless API design
- External model caching
- Load balancer friendly

### **Performance Optimizations**:
- 4-bit quantization for memory efficiency
- GPU acceleration support
- Response caching potential
- Async processing capabilities

### **Resource Management**:
- Automatic memory cleanup
- Connection pooling
- Rate limiting for resource protection

This architecture provides a robust, scalable, and secure foundation for medical coding assistance, with clear separation of concerns and comprehensive error handling throughout the system.</content>
<parameter name="filePath">f:\Projects\medical\ARCHITECTURE.md