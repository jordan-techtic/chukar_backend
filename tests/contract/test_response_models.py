"""Contract: response/DTO models must never reject data the database already holds.

Input constraints (max_length, min_length, pattern) belong on REQUEST schemas. When
they leak onto response models, a row that was stored legitimately (legacy data, a
wider column, an admin import) makes every read of it fail with a 500
ResponseValidationError. This test walks every model reachable from a route's
``response_model`` plus every ``app.schemas`` class named ``*Data``/``*Response``/
``*Item`` and fails on any string constraint.
"""

import importlib
import inspect
import pkgutil
import types
import typing
from typing import Any

from fastapi.routing import APIRoute
from pydantic import BaseModel
from pydantic.fields import FieldInfo

import app.schemas
from app.main import create_app

_DTO_SUFFIXES = ("Data", "Response", "Item")


def _iter_schema_models() -> list[type[BaseModel]]:
    models: list[type[BaseModel]] = []
    for module_info in pkgutil.walk_packages(app.schemas.__path__, app.schemas.__name__ + "."):
        module = importlib.import_module(module_info.name)
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseModel) and obj.__module__ == module.__name__:
                models.append(obj)
    return models


def _models_in_annotation(annotation: Any) -> list[type[BaseModel]]:
    found: list[type[BaseModel]] = []
    if inspect.isclass(annotation) and issubclass(annotation, BaseModel):
        found.append(annotation)
    for arg in typing.get_args(annotation):
        found.extend(_models_in_annotation(arg))
    return found


def iter_api_routes(routes: Any) -> typing.Iterator[APIRoute]:
    """Yield APIRoutes, descending into included routers (FastAPI may wrap them)."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
            continue
        nested = getattr(route, "original_router", None) or getattr(route, "app", None)
        nested_routes = getattr(nested, "routes", None)
        if nested_routes:
            yield from iter_api_routes(nested_routes)


def _route_response_models() -> set[type[BaseModel]]:
    roots: set[type[BaseModel]] = set()
    for route in iter_api_routes(create_app().routes):
        if route.response_model is not None:
            roots.update(_models_in_annotation(route.response_model))
        for extra in (route.responses or {}).values():
            model = extra.get("model") if isinstance(extra, dict) else None
            if model is not None:
                roots.update(_models_in_annotation(model))
    return roots


def _reachable(roots: set[type[BaseModel]]) -> set[type[BaseModel]]:
    seen: set[type[BaseModel]] = set()
    stack = list(roots)
    while stack:
        model = stack.pop()
        if model in seen:
            continue
        seen.add(model)
        for field in model.model_fields.values():
            stack.extend(_models_in_annotation(field.annotation))
    return seen


def _is_str_annotation(annotation: Any) -> bool:
    if annotation is str:
        return True
    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType):
        return any(_is_str_annotation(arg) for arg in typing.get_args(annotation))
    if origin is typing.Annotated:
        return _is_str_annotation(typing.get_args(annotation)[0])
    return False


def _string_constraints(field: FieldInfo) -> list[str]:
    problems: list[str] = []
    for meta in field.metadata:
        for attr in ("max_length", "min_length", "pattern"):
            if getattr(meta, attr, None) is not None:
                problems.append(attr)
    return sorted(set(problems))


def _dto_models() -> set[type[BaseModel]]:
    named = {m for m in _iter_schema_models() if m.__name__.endswith(_DTO_SUFFIXES)}
    return _reachable(_route_response_models() | named)


def test_route_response_models_discovered() -> None:
    """Sanity: the walk actually finds response models (guards against a silent no-op)."""
    assert len(_route_response_models()) >= 10


def test_response_models_have_no_input_string_constraints() -> None:
    offenders: list[str] = []
    for model in sorted(_dto_models(), key=lambda m: f"{m.__module__}.{m.__name__}"):
        for name, field in model.model_fields.items():
            if not _is_str_annotation(field.annotation):
                continue
            problems = _string_constraints(field)
            if problems:
                offenders.append(f"{model.__module__}.{model.__name__}.{name}: {problems}")
    assert not offenders, (
        "Response/DTO models must not constrain string length/pattern (stored data would "
        "500 on read). Move these constraints to the request schema:\n  "
        + "\n  ".join(offenders)
    )
