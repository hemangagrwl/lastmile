# Start from an official Python base image (slim = smaller size)
FROM python:3.13-slim

# Set the working directory inside the container
WORKDIR /app

# Copy requirements first (Docker caches this layer — faster rebuilds)
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Expose the port Flask runs on
EXPOSE 5000

# Environment variable so Flask knows it's production
ENV FLASK_ENV=production

# Run the app with Gunicorn (production server, not flask dev server)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "--worker-class", "gthread", "--timeout", "120", "wsgi:app"]