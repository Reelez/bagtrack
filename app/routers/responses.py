"""Reusable OpenAPI `responses` declarations for error codes (api.md section 1.2)."""

from typing import Any

Responses = dict[int | str, dict[str, Any]]

UNAUTHORIZED: Responses = {401: {"description": "Missing or invalid credentials"}}
FORBIDDEN: Responses = {403: {"description": "Role not allowed"}}
NOT_FOUND: Responses = {404: {"description": "Not found or not owned by the caller"}}
CONFLICT: Responses = {409: {"description": "State or uniqueness conflict"}}
