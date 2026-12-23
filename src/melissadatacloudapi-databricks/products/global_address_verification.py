"""Product configuration for the Melissa Global Address Verification Cloud API.

This module validates and standardizes international addresses
through the Melissa Global Address Verification Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    GLOBAL_ADDRESS_VERIFICATION: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Global Address Verification Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `GlobalAddressVerification` client for sending requests to the Global Address Verification Cloud API.
    """

    from melissadatacloudapi.cloudapis.GlobalAddressVerification import GlobalAddressVerification

    return GlobalAddressVerification(license_key)


def _record_request(**params):
    """Builds one record-level request for the Global Address Verification Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `GlobalAddressVerificationRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import GlobalAddressVerificationRecordRequest

    return GlobalAddressVerificationRecordRequest(**params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the Global Address Verification Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `GlobalAddressVerificationPostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import GlobalAddressVerificationPostRequest

    return GlobalAddressVerificationPostRequest(**params)


# The Global Address Verification product definition used by the rest of the package.
GLOBAL_ADDRESS_VERIFICATION = Product(
    name="Global Address Verification",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=(
        "record_id",
        "address_line_1",
    ),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=(
        "locality",
        "administrative_area",
        "postal_code",
        "country",
        "options",
        "last_name",
        "organization",
        "address_line_2",
        "address_line_3",
        "address_line_4",
        "address_line_5",
        "address_line_6",
        "address_line_7",
        "address_line_8",
        "double_dependent_locality",
        "dependent_locality",
        "sub_administrative_area",
        "sub_national_area",
    ),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("options",),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID",
        "InLastName", "InOrganization", "InAddressLine1", "InAddressLine2", "InAddressLine3",
        "InAddressLine4", "InAddressLine5", "InAddressLine6", "InAddressLine7",
        "InAddressLine8", "InDoubleDependentLocality", "InDependentLocality", "InLocality",
        "InSubAdministrativeArea", "InAdministrativeArea", "InPostalCode",
        "InSubNationalArea", "InCountry",
        "MelissaAddressKey", "MelissaAddressKeyBase", "Results",
        "FormattedAddress", "CountryName", "Latitude", "Longitude", "JSON_Response",
        "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID",
        "InLastName", "InOrganization", "InAddressLine1", "InAddressLine2", "InAddressLine3",
        "InAddressLine4", "InAddressLine5", "InAddressLine6", "InAddressLine7",
        "InAddressLine8", "InDoubleDependentLocality", "InDependentLocality", "InLocality",
        "InSubAdministrativeArea", "InAdministrativeArea", "InPostalCode",
        "InSubNationalArea", "InCountry",
        "Results", "FormattedAddress", "Organization", "AddressLine1",
        "AddressLine2", "AddressLine3", "AddressLine4", "AddressLine5", "AddressLine6",
        "AddressLine7", "AddressLine8", "SubPremises", "DoubleDependentLocality",
        "DependentLocality", "Locality", "SubAdministrativeArea", "AdministrativeArea",
        "PostalCode", "PostalCodeType", "AddressType", "AddressKey", "SubNationalArea",
        "CountryName", "CountryISO3166_1_Alpha2", "CountryISO3166_1_Alpha3",
        "CountryISO3166_1_Numeric", "CountrySubdivisionCode", "Thoroughfare",
        "ThoroughfarePreDirection", "ThoroughfareLeadingType", "ThoroughfareName",
        "ThoroughfareTrailingType", "ThoroughfarePostDirection", "DependentThoroughfare",
        "DependentThoroughfarePreDirection", "DependentThoroughfareLeadingType",
        "DependentThoroughfareName", "DependentThoroughfareTrailingType",
        "DependentThoroughfarePostDirection", "Building", "PremisesType", "PremisesNumber",
        "SubPremisesType", "SubPremisesNumber", "PostBox", "Latitude", "Longitude",
        "DeliveryIndicator", "MelissaAddressKey", "MelissaAddressKeyBase",
        "PostOfficeLocation", "SubPremiseLevel", "SubPremiseLevelType",
        "SubPremiseLevelNumber", "SubBuilding", "SubBuildingType", "SubBuildingNumber",
        "UTC", "DST", "DeliveryPointSuffix", "CensusKey", "Extras", "JSON_Response",
        "Timestamp",
    ),
    # Output column that holds each record's full JSON response.
    response_column="JSON_Response",
    # Maximum number of records sent in one request.
    batch_size=100,
)
 