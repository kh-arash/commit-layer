"""Uvicorn production bootstrap for the Property Operations deployment."""

from .composition import create_production_app

app = create_production_app()

__all__ = ["app"]
