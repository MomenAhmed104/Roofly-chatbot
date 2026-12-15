# Use an official Python runtime as a base image (matches the project's venv)
FROM python:3.13-slim

# Set the working directory inside the container
WORKDIR /app

# Copy the requirements file first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of your application code to the container.
# .dockerignore keeps .env, venv/ and other local files out of the image:
# pass secrets at runtime instead, e.g. `docker run --env-file .env ...`
COPY . .

# Expose the port that the FastAPI app runs on
EXPOSE 80

# Command to run your app using uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "80"]
