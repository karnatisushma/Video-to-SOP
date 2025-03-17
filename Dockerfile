# Use an official Python runtime as a parent image
FROM python:3.9.10-slim-buster

# Set the working directory in the container to /app
WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    ffmpeg \
    libsm6 \
    libxext6 \
    libgl1-mesa-glx && \
    rm -rf /var/lib/apt/lists/*

# Upgrade pip
RUN pip install --upgrade pip

# Copy the application dependencies file to the container
COPY requirements.txt .

# Install dependencies with caching (removed --no-cache-dir)
RUN pip install -r requirements.txt

# Copy the application code into the container
COPY . .

# Expose port 8000 to the outside world (Flask default)
EXPOSE 8000

# Define the command to run the application
CMD ["python", "main.py"]