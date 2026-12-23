"""Product configuration for the Melissa Personator Consumer Cloud API.

This module verifies, standardizes and enriches consumer contact data
through the Melissa Personator Consumer Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    PERSONATOR_CONSUMER: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Personator Consumer Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `PersonatorConsumer` client for sending requests to the Personator Consumer Cloud API.
    """

    from melissadatacloudapi.cloudapis.PersonatorConsumer import PersonatorConsumer

    return PersonatorConsumer(license_key)


def _record_request(melissa_identity_key=None, **params):
    """Builds one record-level request for the Personator Consumer Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        melissa_identity_key: The Melissa Identity Key for the record. It is passed to the
            request class as `mik`.
        **params: The remaining record-level parameters, keyed by the names listed in
            `required_params` and `optional_params`.

    Returns:
        A `PersonatorConsumerRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import PersonatorConsumerRecordRequest

    return PersonatorConsumerRecordRequest(mik=melissa_identity_key, **params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the Personator Consumer Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `PersonatorConsumerPostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import PersonatorConsumerPostRequest

    return PersonatorConsumerPostRequest(**params)


# The Personator Consumer product definition used by the rest of the package.
PERSONATOR_CONSUMER = Product(
    name="Personator Consumer",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=("record_id",),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=(
        "actions",
        "address_line_1", "address_line_2", "age_approximate", "age_greater_than",
        "age_less_than", "birth_day", "birth_month", "birth_year", "city",
        "company_name", "country", "email_address", "first_name", "free_form",
        "full_name", "ip_address", "last_line", "last_name", "melissa_address_key",
        "melissa_identity_key", "phone_number", "postal_code", "state",
        "columns", "options",
    ),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("actions", "columns", "options"),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "MelissaAddressKey", "MelissaAddressKeyBase", "InCompany",
        "InFullName", "InEmail", "InPhone", "InAddressLine1", "InAddressLine2", "InCity",
        "InState", "InPostalCode", "InCountry", "InMelissaAddressKey",
        "InFirstName", "InLastName", "InIPAddress", "InMelissaIdentityKey", "Results",
        "CompanyName", "NameFull", "AddressLine1", "AddressLine2", "City", "State",
        "PostalCode", "AddressKey", "Reserved", "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InAddressLine1", "InAddressLine2", "InCity", "InCompany", "InCountry",
        "InEmail", "InFirstName", "InFullName", "InIPAddress", "InLastName", "InMelissaAddressKey",
        "InMelissaIdentityKey", "InPhone", "InPostalCode", "InState", "AddressExtras",
        "AddressKey", "AddressLine1", "AddressLine2", "City", "CompanyName",
        "EmailAddress", "MelissaAddressKey", "MelissaAddressKeyBase", "NameFull",
        "PhoneNumber", "PostalCode", "Results", "State", "DateLastConfirmed",
        "EstimatedHomeValue", "MedianHouseholdIncome", "MelissaIdentityKey", "MoveDate",
        "Occupation", "OwnRent", "PhoneCountryCode", "PhoneCountryName", "Plus4",
        "PrivateMailBox", "Suite", "AddressTypeCode", "CarrierRoute", "CityAbbreviation",
        "CountryCode", "CountryName", "DeliveryIndicator", "DeliveryPointCheckDigit",
        "DeliveryPointCode", "StateName", "UrbanizationName", "UTC", "CBSACode",
        "CBSADivisionCode", "CBSADivisionLevel", "CBSADivisionTitle", "CBSALevel",
        "CBSATitle", "CensusBlock", "CensusTract", "CongressionalDistrict", "CountyFIPS",
        "CountyName", "PlaceCode", "PlaceName", "CensusKey", "CountySubdivisionCode",
        "CountySubdivisionName", "ElementarySchoolDistrictCode",
        "ElementarySchoolDistrictName", "SecondarySchoolDistrictCode",
        "SecondarySchoolDistrictName", "StateDistrictLower", "StateDistrictUpper",
        "UnifiedSchoolDistrictCode", "UnifiedSchoolDistrictName", "Latitude", "Longitude",
        "ChildrenAgeRange", "CreditCardUser", "DateOfBirth", "DateOfDeath",
        "DemographicsGender", "DemographicsResults", "Education", "HouseholdIncome",
        "HouseholdSize", "LengthOfResidence", "MaritalStatus", "PoliticalParty",
        "PresenceOfChildren", "PresenceOfSenior", "DistanceAddressToIP", "IPAddress",
        "IPCity", "IPConnectionSpeed", "IPConnectionType", "IPContinent",
        "IPCountryAbbreviation", "IPCountryName", "IPDomainName", "IPISPName",
        "IPLatitude", "IPLongitude", "IPPostalCode", "IPProxyDescription", "IPProxyType",
        "IPRegion", "IPUTC", "Gender", "Gender2", "NameFirst", "NameFirst2", "NameLast",
        "NameLast2", "NameMiddle", "NameMiddle2", "NamePrefix", "NamePrefix2",
        "NameSuffix", "NameSuffix2", "Salutation", "AddressDeliveryInstallation",
        "AddressHouseNumber", "AddressLockBox", "AddressPostDirection",
        "AddressPreDirection", "AddressPrivateMailboxName", "AddressPrivateMailboxRange",
        "AddressRouteService", "AddressStreetName", "AddressStreetSuffix",
        "AddressSuiteName", "AddressSuiteNumber", "DomainName", "MailboxName",
        "TopLevelDomain", "AreaCode", "NewAreaCode", "PhoneExtension", "PhonePrefix",
        "PhoneSuffix", "RecordExtras", "Reserved", "Response", "Timestamp",
    ),
    # Maps In... output columns whose names differ from their request field to that
    # request field, e.g. ("InEmail", "EmailAddress").
    input_sources=(
        ("InCompany", "CompanyName"),
        ("InEmail", "EmailAddress"),
        ("InPhone", "PhoneNumber"),
        ("InMelissaIdentityKey", "MIK"),
    ),
    # Minimum sets of record-level inputs needed to process a record. A record needs at
    # least one complete combination.
    input_combinations=(
        ("address_line_1", "postal_code"),
        ("address_line_1", "city", "state"),
        ("address_line_1", "last_line"),
        ("email_address",),
        ("phone_number",),
        ("full_name",),
        ("ip_address",),
        ("free_form",),
        ("melissa_address_key",),
        ("melissa_identity_key",),
    ),
    # Groups of extra output columns. Each group is included only when the columns
    # parameter requests its name.
    column_groups=(
        ("GrpAddressDetails", (
            "AddressTypeCode", "CarrierRoute", "CityAbbreviation", "CountryCode",
            "CountryName", "DeliveryIndicator", "DeliveryPointCheckDigit",
            "DeliveryPointCode", "StateName", "UrbanizationName", "UTC",
        )),
        ("GrpCensus", (
            "CBSACode", "CBSADivisionCode", "CBSADivisionLevel", "CBSADivisionTitle",
            "CBSALevel", "CBSATitle", "CensusBlock", "CensusTract", "CongressionalDistrict",
            "CountyFIPS", "CountyName", "PlaceCode", "PlaceName",
        )),
        ("GrpCensus2", (
            "CensusKey", "CountySubdivisionCode", "CountySubdivisionName",
            "ElementarySchoolDistrictCode", "ElementarySchoolDistrictName",
            "SecondarySchoolDistrictCode", "SecondarySchoolDistrictName",
            "StateDistrictLower", "StateDistrictUpper", "UnifiedSchoolDistrictCode",
            "UnifiedSchoolDistrictName",
        )),
        ("GrpGeocode", ("Latitude", "Longitude")),
        ("GrpDemographicBasic", (
            "ChildrenAgeRange", "CreditCardUser", "DateOfBirth", "DateOfDeath",
            "DemographicsGender", "DemographicsResults", "Education", "HouseholdIncome",
            "HouseholdSize", "LengthOfResidence", "MaritalStatus", "PoliticalParty",
            "PresenceOfChildren", "PresenceOfSenior",
        )),
        ("GrpIPAddress", (
            "DistanceAddressToIP", "IPAddress", "IPCity", "IPConnectionSpeed",
            "IPConnectionType", "IPContinent", "IPCountryAbbreviation", "IPCountryName",
            "IPDomainName", "IPISPName", "IPLatitude", "IPLongitude", "IPPostalCode",
            "IPProxyDescription", "IPProxyType", "IPRegion", "IPUTC",
        )),
        ("GrpNameDetails", (
            "Gender", "Gender2", "NameFirst", "NameFirst2", "NameLast", "NameLast2",
            "NameMiddle", "NameMiddle2", "NamePrefix", "NamePrefix2", "NameSuffix",
            "NameSuffix2", "Salutation",
        )),
        ("GrpParsedAddress", (
            "AddressDeliveryInstallation", "AddressHouseNumber", "AddressLockBox",
            "AddressPostDirection", "AddressPreDirection", "AddressPrivateMailboxName",
            "AddressPrivateMailboxRange", "AddressRouteService", "AddressStreetName",
            "AddressStreetSuffix", "AddressSuiteName", "AddressSuiteNumber",
        )),
        ("GrpParsedEmail", ("DomainName", "MailboxName", "TopLevelDomain")),
        ("GrpParsedPhone", (
            "AreaCode", "NewAreaCode", "PhoneExtension", "PhonePrefix", "PhoneSuffix",
        )),
    ),
    # Extra output columns that belong to no group. Each is included only when the
    # columns parameter requests it by name.
    column_names=(
        "DateLastConfirmed", "EstimatedHomeValue", "MedianHouseholdIncome",
        "MelissaIdentityKey", "MoveDate", "Occupation", "OwnRent", "PhoneCountryCode",
        "PhoneCountryName", "Plus4", "PrivateMailBox", "Suite",
    ),
    # Maximum number of records sent in one request.
    batch_size=100,
)
