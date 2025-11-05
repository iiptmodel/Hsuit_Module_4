FROM nvidia/cuda:11.8.0-base-ubuntu22.04

# Set working directory
WORKDIR /app

# Install Python and dependencies
RUN apt-get update && apt-get install -y \
    python3.10 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python packages
RUN pip3 install --no-cache-dir -r requirements.txt

# Copy application files
COPY *.py .
COPY .env.example .env

# Create logs directory
RUN mkdir -p /app/logs

# Set environment variables
ENV MEDIPHI_ENV=production
ENV MEDIPHI_LOG_FILE=/app/logs/mediphi.log

# Expose volume for logs
VOLUME ["/app/logs"]

# Run the application
CMD ["python3", "med_code.py"]
