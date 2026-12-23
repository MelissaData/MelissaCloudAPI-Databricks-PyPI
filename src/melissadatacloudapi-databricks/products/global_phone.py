"""Product configuration for the Melissa Global Phone Cloud API.

This module verifies phone numbers
through the Melissa Global Phone Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    GLOBAL_PHONE: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Global Phone Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `GlobalPhone` client for sending requests to the Global Phone Cloud API.
    """

    from melissadatacloudapi.cloudapis.GlobalPhone import GlobalPhone

    return GlobalPhone(license_key)


def _record_request(**params):
    """Builds one record-level request for the Global Phone Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `GlobalPhoneRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import GlobalPhoneRecordRequest

    return GlobalPhoneRecordRequest(**params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the Global Phone Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `GlobalPhonePostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import GlobalPhonePostRequest

    return GlobalPhonePostRequest(**params)


# The Global Phone product definition used by the rest of the package.
GLOBAL_PHONE = Product(
    name="Global Phone",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=("record_id", "phone_number"),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=("country", "country_of_origin", "options"),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("options",),
    # Options string used when the user does not supply one. It verifies the phone number in
    # express mode and leaves caller ID and batch suggestions off.
    default_options="VerifyPhone:Express,CallerID:False,DefaultCallingCode:,EnableBatchSuggestion:False,TimeToWait:2",
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "InPhoneNumber", "InCountry", "Results",
        "PhoneNumber", "CountryAbbreviation", "InternationalPhoneNumber", "Carrier",
        "PhoneInternationalPrefix", "PhoneCountryDialingCode", "PhoneNationPrefix",
        "PhoneNationalDestinationCode", "PhoneSubscriberNumber",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InPhoneNumber", "InCountry", "PhoneNumber",
        "AdministrativeArea", "CountryAbbreviation", "CountryName", "Carrier", "CallerID",
        "DST", "InternationalPhoneNumber", "Language", "Latitude", "Locality", "Longitude",
        "PhoneInternationalPrefix", "PhoneCountryDialingCode", "PhoneNationPrefix",
        "PhoneNationalDestinationCode", "PhoneSubscriberNumber", "UTC", "TimeZoneCode",
        "TimeZoneName", "PostalCode", "Suggestions", "Results", "JSON_Response",
        "Timestamp",
    ),
    # Output column that holds each record's full JSON response.
    response_column="JSON_Response",    
    # Maximum number of records sent in one request.
    batch_size=100,
)
