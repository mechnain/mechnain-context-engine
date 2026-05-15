from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_self_host_contract():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "FROM python:3.11-slim" in dockerfile
    assert "pip install --no-cache-dir -r requirements.txt" in dockerfile
    assert "EXPOSE 8501" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "http://127.0.0.1:8501/_stcore/health" in dockerfile
    assert "--server.address=0.0.0.0" in dockerfile
    assert "--server.port=8501" in dockerfile


def test_compose_preserves_local_first_storage():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    assert "mechnain-context-engine:" in compose
    assert "8501:8501" in compose
    assert "./data:/app/data" in compose
    assert "./memory:/app/memory" in compose
    assert "OPENAI_API_KEY=${OPENAI_API_KEY:-}" in compose
    assert "OPENAI_MODEL=${OPENAI_MODEL:-}" in compose
    assert "restart: unless-stopped" in compose


def test_streamlit_config_is_headless_dark_and_local_port():
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")

    assert "headless = true" in config
    assert "port = 8501" in config
    assert "gatherUsageStats = false" in config
    assert 'base = "dark"' in config
    assert 'primaryColor = "#7dd3fc"' in config


def test_dockerignore_excludes_runtime_and_cache_files():
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")

    for pattern in [
        "__pycache__/",
        ".pytest_cache/",
        ".venv/",
        "*.sqlite",
        "data/raw_logs/*.md",
        "data/exports/*.md",
        "data/backups/*.sqlite",
    ]:
        assert pattern in dockerignore
