"""Hatch API."""

import json
import logging
from pathlib import Path
from typing import Any

import aiofiles
from aiohttp import ClientError, ContentTypeError

from .const import (
    DEFAULT_SAVE_ENABLED,
    DEFAULT_SAVE_LOCATION,
    MAX_IOT_VALUE,
    SENSITIVE_FIELD_NAMES,
)

_LOGGER = logging.getLogger(__name__)


def clean_dictionary_for_logging(dictionary: dict[str, Any]) -> dict[str, Any]:
    """Clean dictionary for loggign."""
    mutable_dictionary = dictionary.copy()
    for key in dictionary:
        if key.lower() in SENSITIVE_FIELD_NAMES:
            mutable_dictionary[key] = "***"
        if type(mutable_dictionary[key]) is dict:
            mutable_dictionary[key] = clean_dictionary_for_logging(
                mutable_dictionary[key].copy()
            )
        if type(mutable_dictionary[key]) is list:
            new_array = []
            for item in mutable_dictionary[key]:
                if type(item) is dict:
                    new_array.append(clean_dictionary_for_logging(item.copy()))
                else:
                    new_array.append(item)
            mutable_dictionary[key] = new_array

    return mutable_dictionary


def request_with_logging(func):
    """Request with logging."""

    async def request_with_logging_wrapper(*args, **kwargs):
        url = kwargs["url"]
        request_message = f"sending {url} request"
        headers = kwargs.get("headers")
        if headers is not None:
            request_message = request_message + f"headers: {headers}"
        json_body = kwargs.get("json_body")
        if json_body is not None:
            request_message = (
                request_message
                + f"sending {url} request with {clean_dictionary_for_logging(json_body)}"
            )
        _LOGGER.debug(request_message)
        response = await func(*args, **kwargs)
        _LOGGER.debug(
            "Response headers: %s", clean_dictionary_for_logging(response.headers)
        )
        try:
            response_json = await response.json()
            _LOGGER.debug(
                "Response JSON: %s", clean_dictionary_for_logging(response_json)
            )
        except ContentTypeError, ValueError:
            response_text = await response.text()
            _LOGGER.debug("response raw: %s", response_text)
        return response

    return request_with_logging_wrapper


def request_with_logging_and_errors(func):
    """Request with logging and errors."""

    async def request_with_logging_wrapper(*args, **kwargs):
        response = await func(*args, **kwargs)
        response_json = await response.json()
        if response_json.get("status") == "success":
            return response
        if response_json.get("errorCode") == 1001:
            _LOGGER.debug("error: session invalid")
            raise AuthError
        raise ClientError(f"api error:{response_json}")

    return request_with_logging_wrapper


def api_to_pct(value: int | None) -> int | None:
    """Convert API value to percent."""
    if value is None:
        return None
    return int((value * 100) / MAX_IOT_VALUE)


def pct_to_api(value: int | None) -> int | None:
    """Convert percent to API value."""
    if value is None:
        return None
    return int((value / 100) * MAX_IOT_VALUE)


def api_to_color(value: int | None) -> int | None:
    """Convert API value to color."""
    if value is None:
        return None
    return int((value * 255) / MAX_IOT_VALUE)


def color_to_api(value: int | None) -> int | None:
    """Convert color to API value."""
    if value is None:
        return None
    return int((value / 255) * MAX_IOT_VALUE)


def save_response(
    response: dict[str, Any],
    name: str = "response",
    save_response_enabled: bool = DEFAULT_SAVE_ENABLED,
) -> None:
    """Save response."""
    if save_response_enabled and response:
        if not Path(DEFAULT_SAVE_LOCATION).is_dir():
            _LOGGER.debug("Creating directory: %s", DEFAULT_SAVE_LOCATION)
            Path(DEFAULT_SAVE_LOCATION).mkdir()
        name = (
            name.replace("/", "_")
            .replace(".", "_")
            .replace("’", "")
            .replace(" ", "_")
            .lower()
        )
        file_path_name = f"{DEFAULT_SAVE_LOCATION}/{name}.json"
        _LOGGER.debug("Saving response to %s", file_path_name)
        with Path(file_path_name).open(mode="w", encoding="utf-8") as file:
            file.write(
                json.dumps(
                    response,
                    default=lambda o: "not-serializable",
                    indent=4,
                    sort_keys=True,
                )
            )


async def async_save_response(
    response: dict[str, Any],
    name: str = "response",
    save_response_enabled: bool = DEFAULT_SAVE_ENABLED,
) -> None:
    """Async save response."""
    if save_response_enabled and response:
        if not Path(DEFAULT_SAVE_LOCATION).is_dir():
            _LOGGER.debug("Creating directory: %s", DEFAULT_SAVE_LOCATION)
            Path(DEFAULT_SAVE_LOCATION).mkdir()
        name = (
            name.replace("/", "_")
            .replace(".", "_")
            .replace("’", "")
            .replace(" ", "_")
            .lower()
        )
        file_path_name = f"{DEFAULT_SAVE_LOCATION}/{name}.json"
        _LOGGER.debug("Saving response to %s", file_path_name)
        async with aiofiles.open(file_path_name, "w") as file:
            await file.write(
                json.dumps(
                    response,
                    default=lambda o: "not-serializable",
                    indent=4,
                    sort_keys=True,
                )
            )


class BaseError(ClientError):
    """BaseError."""


class AuthError(BaseError):
    """AuthError."""


class RateError(BaseError):
    """RateError."""
