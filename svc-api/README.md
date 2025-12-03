# API Service

FastAPI-based backend service for the Retail Shelf Intelligence system.

## Features

- RESTful API endpoints
- Health check endpoint
- Image upload handling
- Analytics aggregation
- Integration with CV and Rules services

## Development

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

## Docker

```bash
docker build -t retail-shelf-api .
docker run -p 8000:8000 retail-shelf-api
```

## API Documentation

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
