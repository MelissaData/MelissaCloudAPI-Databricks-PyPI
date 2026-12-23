"""Product configuration for the Melissa People Business Search Cloud API.

This module searches for people and businesses by name, company, phone number or address
through the Melissa People Business Search Cloud API (`docontactSearch`). It describes the
product as a single `Product` constant (see `base.py`), which the rest of the package uses to
build requests, choose output columns and process records in the pipeline.

People Business Search differs from the other products in two ways:
    * It takes one query per request, not a batch of records, so each input row is sent on its
      own (`single_request`).
    * One query can return several matches. Each match is saved as one output row, so an input
      record can have several rows with the same RecordID, or one row with empty match columns
      when nothing was found. The API does not return a record id, so the pipeline tags every
      match with the id of the record that was sent.

The API returns each group of fields as a nested object (`Address`, `CompanyName`, `Consumer`
and `Phone`). The output table is flat, so every field becomes one column named after the
field, such as `Address1` or `MelissaIdentityKey`. The full match is still available in the
`Response` column.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _send: Sends one query through the Cloud API client and returns the response text.
    _GROUPS: The response groups and their fields.
    PEOPLE_BUSINESS_SEARCH: The `Product` constant that ties the pieces above to the
        parameter and output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the People Business Search Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `PeopleBusinessSearch` client for sending requests to the People Business Search
        Cloud API.
    """

    from melissadatacloudapi.cloudapis.PeopleBusinessSearch import PeopleBusinessSearch

    return PeopleBusinessSearch(license_key)


def _record_request(record_id=None, **params):
    """Builds one record-level request for the People Business Search Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        record_id: The record identifier. The request class and the API have no record id, so
            it is not sent. The pipeline keeps it and adds it to the matches that come back.
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `PeopleBusinessSearchRecordRequest` describing a single query.
    """

    from melissadatacloudapi.RecordRequests import PeopleBusinessSearchRecordRequest

    return PeopleBusinessSearchRecordRequest(**params)


# Maps each record request attribute to the client setter that sets the same query field.
# The client uses shorter names for some of them, e.g. phone_number -> set_phone.
_SETTERS = (
    ("address_line_1", "set_address_line_1"),
    ("administrative_area", "set_administrative_area"),
    ("country", "set_country"),
    ("locality", "set_locality"),
    ("phone_number", "set_phone"),
    ("postal_code", "set_postal"),
    ("premise_number", "set_premises_number"),
    ("subpremises_number", "set_sub_premises_number"),
    ("thoroughfare_name", "set_thoroughfare_name"),
    ("thoroughfare_postdirection", "set_post_direction"),
    ("thoroughfare_predirection", "set_pre_direction"),
    ("thoroughfare_trailing_type", "set_trailing_type"),
    ("any_name", "set_any_name"),
    ("company_name", "set_company"),
    ("first_name", "set_first_name"),
    ("full_name", "set_full_name"),
    ("last_name", "set_last_name"),
    ("sub_user", "set_sub_user"),
)


def _send(client, request, request_params):
    """Sends one query through the People Business Search Cloud API client.

    Args:
        client: The `PeopleBusinessSearch` client from `_client`.
        request: The `PeopleBusinessSearchRecordRequest` from `_record_request`.
        request_params: The request-level parameters (`match_level`, `max_records`) and the
            `transmission_reference` to send with the query. Blank values are not sent.

    Returns:
        The response text.
    """

    for attribute, setter in _SETTERS:
        value = getattr(request, attribute, None)

        if value is not None and str(value).strip():
            getattr(client, setter)(value)

    for name in ("match_level", "max_records", "transmission_reference"):
        value = request_params.get(name)

        if value is not None and str(value).strip():
            getattr(client, f"set_{name}")(value)

    return client.process_request(client.parameters)


# The response groups and their fields, taken from the People Business Search reference
# guide. Each match returns one nested object per group.
_GROUPS = (
    ("Address", (
        "Address1", "DependentLocality", "Locality", "LocalityAlternates", "AdministrativeArea",
        "CountryCode", "CountryName", "Thoroughfare", "ThoroughfarePreDirection",
        "ThoroughfareName", "ThoroughfareTrailingType", "ThoroughfarePostDirection",
        "Premises", "PremiseType", "PremiseNumber", "SubPremises", "SubPremiseType",
        "SubPremiseNumber", "PostalCode", "PostalCodeSecondary", "MelissaAddressKey",
        "MelissaAddressKeyBase",
    )),
    ("CompanyName", ("CompanyName", "OtherCompanyNames", "MelissaEnterpriseKey")),
    ("Consumer", (
        "FullName", "FirstName", "MiddleName", "LastName", "Suffix", "OtherFullNames",
        "MelissaIdentityKey",
    )),
    ("Phone", ("Phone", "OtherPhones")),
)

# One (column, response object, field) entry for every field, e.g.
# ("Address1", "Address", "Address1"). The column names are unique across the groups.
_FLAT_FIELDS = tuple((field, group, field) for group, fields in _GROUPS for field in fields)

# Output columns that echo the request, then the result of the query.
_BASE_COLUMNS = (
    "RecordID", "InAnyName", "InCompanyName", "InFirstName", "InFullName", "InLastName",
    "InAddressLine1", "InLocality", "InAdministrativeArea", "InPostalCode", "InCountry",
    "InPhoneNumber", "ResultCode", "TotalRecords", "MatchLevel",
)

# The People Business Search product definition used by the rest of the package.
PEOPLE_BUSINESS_SEARCH = Product(
    name="People Business Search",
    # Factories that build the Cloud API client and the per-record request for this product.
    # The query is sent by `_send`, so there is no request-level (POST body) object.
    client=_client,
    record_request=_record_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=("record_id",),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=(
        "address_line_1", "administrative_area", "any_name", "company_name", "country",
        "first_name", "full_name", "last_name", "locality", "phone_number", "postal_code",
        "premise_number", "sub_user", "subpremises_number", "thoroughfare_name",
        "thoroughfare_postdirection", "thoroughfare_predirection",
        "thoroughfare_trailing_type",
        "match_level", "max_records",
    ),
    # Parameters sent once per request, not per record.
    request_params=("match_level", "max_records"),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=_BASE_COLUMNS + (
        "CompanyName", "FullName", "FirstName", "MiddleName", "LastName", "Suffix", "Phone",
        "Address1", "Locality", "AdministrativeArea", "PostalCode", "CountryCode",
        "MelissaAddressKey", "MelissaEnterpriseKey", "MelissaIdentityKey", "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=_BASE_COLUMNS + (
        "InPremiseNumber", "InSubpremisesNumber", "InThoroughfareName",
        "InThoroughfarePredirection", "InThoroughfarePostdirection",
        "InThoroughfareTrailingType", "InSubUser", "InMatchLevel", "InMaxRecords", "Version",
    ) + tuple(column for column, _, _ in _FLAT_FIELDS) + ("Response", "Timestamp"),
    # Maps each flat output column to the field of the response object it is read from.
    flat_fields=_FLAT_FIELDS,
    # Minimum sets of record-level inputs needed to process a record, from the reference
    # guide. A record needs at least one complete combination:
    #   A: address_line_1, locality, administrative_area and postal_code
    #   B: phone_number
    #   C: any of full_name, last_name, any_name or company_name, plus administrative_area
    #   D: any of full_name, last_name, any_name or company_name, plus postal_code
    input_combinations=(
        ("address_line_1", "locality", "administrative_area", "postal_code"),
        ("phone_number",),
        *((name, area) for name in ("full_name",  "last_name", "any_name", "company_name")
          for area in ("administrative_area", "postal_code")),
    ),
    # One query per request: each input row is sent on its own, and each match in the
    # response's Results becomes an output row. ResultCode holds the status of the query:
    # US01 (match found) and UE01 (no match) are not failures.
    single_request=True,
    send_single=_send,
    records_field="Results",
    error_code_field="ResultCode",
    ok_codes=("US01", "UE01"),
    # Maximum number of records sent in one request.
    batch_size=1,
)
