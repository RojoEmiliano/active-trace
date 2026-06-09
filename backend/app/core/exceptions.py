"""
core/exceptions.py — RESERVADO para C-02+ (handlers de excepciones estandarizados).

Este módulo será completado a partir del change C-02.
NO contiene lógica de manejo de errores en C-01.

Responsabilidades futuras (C-02+):
  - Excepciones de dominio base (DomainError, NotFoundError, ForbiddenError, etc.)
  - Exception handlers registrados en FastAPI para respuestas de error uniformes
  - Formato de error estándar: {"detail": "...", "code": "...", "field": "..."}
  - Manejo de ValidationError de Pydantic (422 con detalle de campos)
  - Logging automático de errores no esperados con contexto de request
"""
