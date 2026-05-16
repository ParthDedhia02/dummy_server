# 🚀 Premium Dummy Server

A high-performance FastAPI application boilerplate, managed with [uv](https://github.com/astral-sh/uv) by Astral.

## ✨ Features

- **Lightning Fast**: Powered by FastAPI and Python 3.13.
- **Modern Tooling**: Managed by `uv` for ultra-fast dependency resolution and environment management.
- **Modular Structure**: Ready-to-use router patterns for scalable development.
- **Auto-Docs**: Interactive API documentation via Swagger UI.

## 🛠️ Getting Started

### Prerequisites

Ensure you have `uv` installed:
```bash
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Installation

1. Clone the repository (if not already done).
2. Install dependencies:
   ```bash
   uv sync
   ```

### Running the Server

Start the development server with auto-reload:
```bash
uv run fastapi dev app/main.py
```

The server will be available at:
- API: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- Interactive Docs (Swagger): [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Alternative Docs (ReDoc): [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

## 📁 Project Structure

```text
dummy_server/
├── app/
│   ├── main.py          # Application entry point
│   ├── routers/         # API Route handlers
│   │   ├── __init__.py
│   │   └── items.py     # Sample items router
│   └── __init__.py
├── pyproject.toml       # Project dependencies and metadata
└── uv.lock              # Locked dependency versions
```

## 🧪 Testing the API

You can test the sample endpoints:
- `GET /`: Welcome message.
- `GET /items/`: List all items.
- `GET /items/1`: Get a specific item.
