"""Product configuration for the Melissa Global IP Cloud API.

This module looks up location and network details for IP addresses
through the Melissa Global IP Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    GLOBAL_IP: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Global IP Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `GlobalIP` client for sending requests to the Global IP Cloud API.
    """

    from melissadatacloudapi.cloudapis.GlobalIP import GlobalIP

    return GlobalIP(license_key)


def _record_request(**params):
    """Builds one record-level request for the Global IP Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `GlobalIPRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import GlobalIPRecordRequest

    return GlobalIPRecordRequest(**params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the Global IP Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `GlobalIPPostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import GlobalIPPostRequest

    return GlobalIPPostRequest(**params)


# The Global IP product definition used by the rest of the package.
GLOBAL_IP = Product(
    name="Global IP",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=("record_id", "ip_address"),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=("options",),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("options",),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "InIPAddress", "Result", "City", "PostalCode", "Region", "Continent",
        "CountryName", "DomainName", "IPAddress", "ISPName", "Latitude", "Longitude",
        "DST", "TimeZoneCode", "UTC", "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InIPAddress", "Result", "City", "ConnectionSpeed", "ConnectionType",
        "Continent", "CountryAbbreviation", "CountryName", "DomainName", "DST",
        "IPAddress", "ISPName", "Latitude", "Longitude", "PostalCode", "ProxyDescription",
        "ProxyType", "Region", "TimeZoneCode", "TimeZoneName", "UTC", "Response",
        "Timestamp",
    ),
    # Maximum number of records sent in one request.
    batch_size=100,
)
