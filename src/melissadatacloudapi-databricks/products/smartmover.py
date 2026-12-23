"""Product configuration for the Melissa SmartMover Cloud API.

This module checks addresses against change-of-address data
through the Melissa SmartMover Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    SMARTMOVER: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the SmartMover Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `SmartMover` client for sending requests to the SmartMover Cloud API.
    """

    from melissadatacloudapi.cloudapis.SmartMover import SmartMover

    return SmartMover(license_key)


def _record_request(**params):
    """Builds one record-level request for the SmartMover Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `SmartMoverRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import SmartMoverRecordRequest

    return SmartMoverRecordRequest(**params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the SmartMover Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `SmartMoverPostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import SmartMoverPostRequest

    return SmartMoverPostRequest(**params)


# The SmartMover product definition used by the rest of the package.
SMARTMOVER = Product(
    name="SmartMover",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=(
        "record_id",
        "job_id",
        "address_line_1",
    ),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=(
        "city",
        "state",
        "postal_code",
        "paf_id",
        "execution_id",
        "columns",
        "options",
        "opt_smart_mover_list_name",
        "company",
        "name_full",
        "name_first",
        "name_middle",
        "name_prefix",
        "name_suffix",
        "name_last",
        "urbanization",
        "address_line_2",
        "suite",
        "private_mailbox",
        "plus4",
        "country",
    ),
    # Parameters sent once per request in the POST body, not per record.
    request_params=(
        "job_id",
        "paf_id",
        "execution_id",
        "columns",
        "options",
        "opt_smart_mover_list_name",
    ),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "InAddressLine1", "InCity", "InState",
        "InPostalCode",
        "InCompany", "InNameFull", "InNameFirst", "InNameMiddle", "InNamePrefix",
        "InNameSuffix", "InNameLast", "InAddressLine2", "InSuite", "InPrivateMailbox",
        "InUrbanization", "InPlus4", "InCountry",
        "MelissaAddressKey", "BaseMelissaAddressKey", "Results",
        "AddressLine1", "AddressTypeCode", "CarrierRoute", "City", "CityAbbreviation",
        "CompanyName", "DeliveryIndicator", "MoveEffectiveDate", "MoveTypeCode",
        "PostalCode", "State", "Urbanization", "AddressExtras", "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InCompany", "InNameFull", "InNameFirst",
        "InNameMiddle", "InNamePrefix", "InNameSuffix", "InNameLast", "InPlus4", "InAddressLine1",
        "InAddressLine2", "InSuite", "InCity", "InState", "InPostalCode", "InPrivateMailbox", "InUrbanization",
        "InCountry", "AddressExtras", "AddressKey", "AddressLine1", "AddressLine2",
        "AddressTypeCode", "BaseMelissaAddressKey", "CarrierRoute", "City",
        "CityAbbreviation", "CompanyName", "CountryCode", "CountryName",
        "DeliveryIndicator", "DeliveryPointCheckDigit", "DeliveryPointCode",
        "MelissaAddressKey", "MoveEffectiveDate", "MoveTypeCode", "PostalCode", "Results",
        "State", "StateName", "Urbanization", "Response", "Timestamp", "NameFirst",
        "NameFull", "NameLast", "NameMiddle", "NamePrefix", "NameSuffix",
        "OriginalAddressLine1", "OriginalAddressLine2", "OriginalCity",
        "OriginalCityAbbreviation", "OriginalCountryCode", "OriginalPlus4",
        "OriginalPostalCode", "OriginalPrivateMailbox", "OriginalResults", "OriginalState",
        "OriginalStateName", "OriginalSuite", "OriginalUrbanization",
        "AddressDeliveryInstallation", "AddressHouseNumber", "AddressLockBox",
        "AddressPostDirection", "AddressPreDirection", "AddressPrivateMailboxName",
        "AddressPrivateMailboxRange", "AddressRouteService", "AddressStreetName",
        "AddressStreetSuffix", "AddressSuiteName", "AddressSuiteNumber",
        "StandardizedAddressLine1", "StandardizedAddressLine2",
        "StandardizedBaseMelissaAddressKey", "StandardizedCarrierRoute",
        "StandardizedCity", "StandardizedCityAbbreviation", "StandardizedCountryCode",
        "StandardizedDeliveryIndicator", "StandardizedDeliveryPointCheckDigit",
        "StandardizedDeliveryPointCode", "StandardizedMelissaAddressKey",
        "StandardizedPlus4", "StandardizedPostalCode", "StandardizedPrivateMailbox",
        "StandardizedResults", "StandardizedState", "StandardizedStateName",
        "StandardizedSuite", "StandardizedUrbanization", "DPVFootNotes", "MoveReturnCode",
        "Plus4", "PrivateMailbox", "Suite",
    ),
    # Groups of extra output columns. Each group is included only when the columns
    # parameter requests its name.
    column_groups=(
        ("GrpName", (
            "NameFirst", "NameFull", "NameLast", "NameMiddle", "NamePrefix", "NameSuffix",
        )),
        ("GrpOriginal", (
            "OriginalAddressLine1", "OriginalAddressLine2", "OriginalCity",
            "OriginalCityAbbreviation", "OriginalCountryCode", "OriginalPlus4",
            "OriginalPostalCode", "OriginalPrivateMailbox", "OriginalResults",
            "OriginalState", "OriginalStateName", "OriginalSuite", "OriginalUrbanization",
        )),
        ("GrpParsed", (
            "AddressDeliveryInstallation", "AddressHouseNumber", "AddressLockBox",
            "AddressPostDirection", "AddressPreDirection", "AddressPrivateMailboxName",
            "AddressPrivateMailboxRange", "AddressRouteService", "AddressStreetName",
            "AddressStreetSuffix", "AddressSuiteName", "AddressSuiteNumber",
        )),
        ("GrpStandardized", (
            "StandardizedAddressLine1", "StandardizedAddressLine2",
            "StandardizedBaseMelissaAddressKey", "StandardizedCarrierRoute",
            "StandardizedCity", "StandardizedCityAbbreviation", "StandardizedCountryCode",
            "StandardizedDeliveryIndicator", "StandardizedDeliveryPointCheckDigit",
            "StandardizedDeliveryPointCode", "StandardizedMelissaAddressKey",
            "StandardizedPlus4", "StandardizedPostalCode", "StandardizedPrivateMailbox",
            "StandardizedResults", "StandardizedState", "StandardizedStateName",
            "StandardizedSuite", "StandardizedUrbanization",
        )),
    ),
    # Extra output columns that belong to no group. Each is included only when the
    # columns parameter requests it by name.
    column_names=("DPVFootNotes", "MoveReturnCode", "Plus4", "PrivateMailbox", "Suite"),
    # Always sends NCOA (US Change of Address). The actions parameter is not a user setting.
    default_actions="NCOA",
    # Response-level report link fields, saved to the SmartMover jobs table.
    report_links=("CASSReportLink", "NCOAReportLink"),
    # Maximum number of records sent in one request.
    batch_size=100,
)
