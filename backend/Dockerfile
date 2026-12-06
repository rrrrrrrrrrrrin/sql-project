# Use Python 3.12 as the base image
# FROM selects the base image
FROM python:3.12-slim

# Prevent Python from generating unnecessary cache files
# ENV defines environment variables
ENV PYTHONDONTWRITEBYTECODE=1

# Ensure Python logs appear immediately in Docker
ENV PYTHONUNBUFFERED=1

# Set the working directory inside the container
WORKDIR /app

# Copy dependency list first into the image
COPY requirements.txt .

# Install Python dependencies
# RUN executes commands during image building
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

# Copy backend application files
COPY . .

# Create a non-root user for running the application
RUN addgroup --system app \
    && adduser --system --ingroup app app \
    && chown -R app:app /app

USER app

# FastAPI listens on port 8080
EXPOSE 8080

# Start the FastAPI application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
