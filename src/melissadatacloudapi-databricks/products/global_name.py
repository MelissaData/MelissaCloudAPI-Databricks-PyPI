"""Product configuration for the Melissa Global Name Cloud API.

This module parses and verifies personal names
through the Melissa Global Name Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    GLOBAL_NAME: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Global Name Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `GlobalName` client for sending requests to the Global Name Cloud API.
    """

    from melissadatacloudapi.cloudapis.GlobalName import GlobalName

    return GlobalName(license_key)


def _record_request(**params):
    """Builds one record-level request for the Global Name Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `GlobalNameRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import GlobalNameRecordRequest

    return GlobalNameRecordRequest(**params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the Global Name Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `GlobalNamePostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import GlobalNamePostRequest

    return GlobalNamePostRequest(**params)


# The Global Name product definition used by the rest of the package.
GLOBAL_NAME = Product(
    name="Global Name",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=("record_id", "full_name"),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=("company", "country", "options"),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("options",),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "InCompany", "InFullName", "Company", "NamePrefix",
        "NameFirst", "NameMiddle", "NameLast", "NameSuffix", "NameNickname", "Gender",
        "Salutation", "Results", "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InCompany", "InFullName", "Company", "NamePrefix",
        "NameFirst", "NameMiddle", "NameLast", "NameSuffix", "NameNickname",
        "NameProfTitle", "Gender", "NamePrefix2", "NameFirst2", "NameMiddle2", "NameLast2",
        "NameSuffix2", "NameNickname2", "NameProfTitle2", "Gender2", "Salutation",
        "Extras", "Results", "Response", "Timestamp",
    ),
    # Maximum number of records sent in one request.
    batch_size=100,
)
