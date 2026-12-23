"""
Talks to the Melissa Cloud API: sends one batch of records, retries temporary failures,
and turns the raw response text into records.

High-level flow for one batch:
  1. SEND   - post_records() builds the POST body and sends it over a shared HTTP session.
  2. RETRY  - post_with_retry() repeats the send, with exponential backoff, while
              should_retry() says the failure is a connection problem or temporary error.
  3. PARSE  - parse_response() checks TransmissionResults and returns the records.

The pieces in this file map onto that flow:
  - post_records / post_with_retry / should_retry : steps 1 and 2.
  - parse_response                                : step 3.
  - get_transmission_result / get_report_links    : small readers for the raw response text.

Failures are returned as text (matching the Melissa SDK) rather than raised until the
retries run out, at which point a RunError is raised.

Products that take one query per request (Product.single_request, e.g. People/Business
Search) are sent through the SDK client by the product's own send_single function instead of
as a POST body, and parse_response turns each match into a record.
"""

import json
import re
import time
from typing import Any, Dict, List, Tuple

from ._version import __version__
from .context import RunContext, RunError

# Sent with every request so Melissa can identify traffic from this package. Not user-settable.
TRANSMISSION_REFERENCE = json.dumps(
    {"product": "DatabricksNotebooks", "version": __version__}, separators=(",", ":"),
)

# Patterns used to decide whether a failed request is worth retrying.
# Retryable errors: connection failures, 429 and 5xx. Other HTTP errors (e.g. 401) are not retried.
CONNECTION_ERROR = re.compile(
    r"connectionpool|connection (aborted|reset|refused|broken)|max retries exceeded"
    r"|timed out|name resolution|getaddrinfo|name or service not known"
    r"|remote end closed",
    re.IGNORECASE,
)
TEMPORARY_HTTP_ERROR = re.compile(r"\s*(429 Client Error|5\d\d Server Error)")
ANY_HTTP_ERROR = re.compile(r"\s*\d{3} (Client|Server) Error")

# (connect, read) timeouts in seconds. Exceeding either counts as a retryable connection
# error. The SDK has no timeout.
REQUEST_TIMEOUT = (30, 300)

# Melissa transmission codes for temporary server errors.
TEMPORARY_CODES = {"SE01"}


def get_transmission_result(response: str, field: str = "TransmissionResults") -> str:
    """
    Get the status code from a raw response.

    A regular expression is used instead of json.loads so this also works on error text
    that is not valid JSON.

    Args:
        response: The raw response text from the API.
        field: The response field that holds the code (Product.error_code_field).

    Returns:
        The field's value, or an empty string if it is not present.
    """
    match = re.search(rf'"{re.escape(field)}"\s*:\s*"([^"]*)"', response)

    return match.group(1) if match else ""


def get_report_links(fields: Tuple[str, ...], response: str) -> Dict[str, str]:
    """
    Get non-empty report links from a raw response, upgrading http to https.

    Args:
        fields: The names of the report link fields to look for (Product.report_links).
        response: The raw response text from the API.

    Returns:
        A dict of field name to link, holding only the links that are present. Empty if
        the response is not a JSON object.
    """
    try:
        data = json.loads(response)
    except json.JSONDecodeError:
        return {}

    links = {name: str(data.get(name) or "").strip() for name in fields} if isinstance(data, dict) else {}

    return {
        name: re.sub(r"^http://", "https://", link, flags=re.IGNORECASE)
        for name, link in links.items() if link
    }


def post_records(ctx: RunContext, requests: List[Any]) -> str:
    """
    Send one batch to the API once, with no retries.

    Args:
        ctx: The run context, which holds the config, the product and the HTTP session.
        requests: The record requests to send in this batch.

    Returns:
        The response text, or the error text if the request failed.
    """
    config = ctx.config
    client = ctx.product.client(config.license_key)

    # Request-level values go in the POST body. Blank values are not sent.
    values = {name: value for name, value in config.request_parameters.items() if str(value).strip()}

    # Single-query products send one record through the SDK client, which builds and sends
    # the request itself. Errors are returned as text, like the batch path.
    if ctx.product.single_request:
        # Request-level fields by Cloud API name (match_level -> MatchLevel), for the In...
        # output columns.
        ctx.request_inputs = {
            "".join(part.capitalize() for part in name.split("_")): value for name, value in values.items()
        }

        try:
            return ctx.product.send_single(
                client, requests[0], {**values, "transmission_reference": TRANSMISSION_REFERENCE},
            )
        except Exception as ex:
            return str(ex)

    if "options" not in values and ctx.product.default_options:
        values["options"] = ctx.product.default_options

    if "actions" not in values and ctx.product.default_actions:
        values["actions"] = ctx.product.default_actions

    body = ctx.product.post_request(
        records=requests, customer_id=config.license_key,
        transmission_reference=TRANSMISSION_REFERENCE, **values,
    ).to_dict()

    # Request-level fields by Cloud API name, for the In... output columns. Excludes the
    # license key and transmission reference.
    ctx.request_inputs = {
        name: value for name, value in body.items()
        if name.lower() not in ("records", "customerid", "transmissionreference", "id", "t")
    }

    # Reuse one HTTP session for the run instead of the SDK's per-request connection.
    import requests as http

    if ctx.session is None:
        ctx.session = http.Session()

    try:
        reply = ctx.session.post(
            f"{client.base_url}{client.endpoint}", data=json.dumps(body),
            headers={"Content-Type": "application/json"}, timeout=REQUEST_TIMEOUT,
        )
        reply.raise_for_status()
        return reply.text
    except Exception as ex:
        # Return the error text, e.g. "429 Client Error: ...", matching SDK behavior.
        return str(ex)


def should_retry(response: str, field: str = "TransmissionResults") -> bool:
    """
    Decide whether a response is a failure worth retrying.

    Args:
        response: The raw response text, or error text, from post_records().
        field: The response field that holds the status code (Product.error_code_field).

    Returns:
        True for a connection failure, a 429 or 5xx HTTP error, or a temporary
        TransmissionResults code. False for success and for permanent errors.
    """
    if TEMPORARY_HTTP_ERROR.match(response):
        return True

    # Other HTTP errors (e.g. 401) are not retried.
    if ANY_HTTP_ERROR.match(response):
        return False

    codes = {code.strip() for code in get_transmission_result(response, field).split(",")}

    return bool(CONNECTION_ERROR.search(response)) or bool(codes & TEMPORARY_CODES)


def post_with_retry(ctx: RunContext, requests: List[Any]) -> str:
    """
    Send a batch, retrying connection and temporary errors with exponential backoff.

    The delay doubles after each retry, starting at Config.retry_delay_seconds.

    Args:
        ctx: The run context.
        requests: The record requests to send in this batch.

    Returns:
        The response text from the first attempt that does not need a retry. This can
        still be a permanent error; parse_response() handles that.

    Raises:
        RunError: If the request still fails after Config.max_retries retries.
    """
    config = ctx.config

    for attempt in range(config.max_retries + 1):
        response = post_records(ctx, requests)

        if not should_retry(response, ctx.product.error_code_field):
            return response

        source = "network" if CONNECTION_ERROR.search(response) else "api"

        if attempt < config.max_retries:
            delay = config.retry_delay_seconds * 2 ** attempt
            ctx.log(
                "BATCH_RETRY", f"Retry {attempt + 1} of {config.max_retries} in {delay}s.",
                severity="WARNING", show=True, error_source=source,
                transmission_result=get_transmission_result(response, ctx.product.error_code_field),
                response=ctx.clean(response),
            )
            time.sleep(delay)

    raise RunError(
        f"The API request failed after {config.max_retries} retries. Response: {ctx.clean(response)}",
        source,
    )


def parse_response(ctx: RunContext, response: str) -> List[Dict[str, Any]]:
    """
    Parse a response and return its records.

    For single-query products (Product.single_request) the response has no record ids, and
    a query can return several matches. Each match becomes one record, tagged with the id of
    the record that was sent and with the response-level fields (ResultCode, TotalRecords,
    Version). A query with no matches gives one record holding only those fields, so the
    input record still gets an output row.

    Args:
        ctx: The run context, used to clean error text before it is raised.
        response: The raw response text from the API.

    Returns:
        The list of record dicts in the response.

    Raises:
        RunError: If the response is not valid JSON, the status code is not one of the
            product's ok_codes, or a batch response has no records.
    """
    product = ctx.product
    field = product.error_code_field

    try:
        data = json.loads(response)
        records = data.get(product.records_field)
        # A missing or null code means no error.
        code = str(data.get(field) or "").strip()
    except (json.JSONDecodeError, AttributeError):
        raise RunError(f"The API returned an error: {ctx.clean(response)}", "api") from None

    failed = [part.strip() for part in code.split(",") if part.strip() and part.strip() not in product.ok_codes]

    if failed:
        raise RunError(
            f"The API rejected the request ({field} {code}): {ctx.clean(response)}", "api",
        )

    if product.single_request:
        # The one record sent in this request. Recovery rebuilds batch_inputs from the log.
        record_id = (ctx.batch_ids or list(ctx.batch_inputs))[:1]
        shared = {
            "RecordID": record_id[0] if record_id else None, field: code,
            "TotalRecords": data.get("TotalRecords"), "Version": data.get("Version"),
        }

        return [{**shared, **match} for match in records or [{}]]

    if not records:
        raise RunError(f"The API returned no records: {ctx.clean(response)}", "api")

    return records
