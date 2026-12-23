"""Product configuration for the Melissa Business Coder Cloud API.

This module verifies, standardizes and enriches business data (company name, address,
phone, firmographics and contacts) through the Melissa Business Coder Cloud API. It describes
the product as a single `Product` constant (see `base.py`), which the rest of the package
uses to build requests, choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    BUSINESS_CODER: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Business Coder Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `BusinessCoder` client for sending requests to the Business Coder Cloud API.
    """

    from melissadatacloudapi.cloudapis.BusinessCoder import BusinessCoder

    return BusinessCoder(license_key)


def _record_request(
    record_id=None, address_line_1=None, address_line_2=None, company_name=None,
    country=None, free_form=None, melissa_address_key=None, melissa_enterprise_key=None,
    phone_number=None, postal_code=None, stock_ticker=None, web_address=None, **params,
):
    """Builds one record-level request for the Business Coder Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        record_id: The record identifier. It is passed to the request class as `rec`.
        address_line_1: Passed to the request class as `a1`.
        address_line_2: Passed to the request class as `a2`.
        company_name: Passed to the request class as `comp`.
        country: Passed to the request class as `ctry`.
        free_form: Passed to the request class as `freeform`.
        melissa_address_key: Passed to the request class as `mak`.
        melissa_enterprise_key: Passed to the request class as `mek`.
        phone_number: Passed to the request class as `phone`.
        postal_code: Passed to the request class as `postal`.
        stock_ticker: Passed to the request class as `stock`.
        web_address: Passed to the request class as `web`.
        **params: The remaining record-level parameters (`city`, `state`), which already
            match the request class argument names.

    Returns:
        A `BusinessCoderRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import BusinessCoderRecordRequest

    return BusinessCoderRecordRequest(
        rec=record_id, a1=address_line_1, a2=address_line_2, comp=company_name,
        ctry=country, freeform=free_form, mak=melissa_address_key,
        mek=melissa_enterprise_key, phone=phone_number, postal=postal_code,
        stock=stock_ticker, web=web_address, **params,
    )


def _post_request(records, customer_id, transmission_reference=None, options=None, columns=None):
    """Builds the request-level (POST body) object for the Business Coder Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        records: The record-level requests to send.
        customer_id: The license key. It is passed to the request class as `id`.
        transmission_reference: Passed to the request class as `t`.
        options: Passed to the request class as `opt`.
        columns: Passed to the request class as `cols`.

    Returns:
        A `BusinessCoderPostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import BusinessCoderPostRequest

    return BusinessCoderPostRequest(
        records, id=customer_id, t=transmission_reference, opt=options, cols=columns,
    )


# The Business Coder product definition used by the rest of the package.
BUSINESS_CODER = Product(
    name="Business Coder",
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
        "address_line_1", "address_line_2", "city", "company_name", "country",
        "free_form", "melissa_address_key", "melissa_enterprise_key", "phone_number",
        "postal_code", "state", "stock_ticker", "web_address",
        "columns", "options",
    ),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("columns", "options"),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "InAddressLine1", "InAddressLine2", "InCity", "InState",
        "InPostalCode", "InCountry", "InCompany", "InPhone", "InStock", "InWeb",
        "InFreeform", "InMelissaAddressKey", "InMelissaEnterpriseKey", "Results",
        "CompanyName", "CurrentCompanyName", "AddressLine1", "Suite", "City", "State",
        "PostalCode", "MelissaEnterpriseKey", "TotalContacts", "Timestamp",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InAddressLine1", "InAddressLine2", "InCity", "InState",
        "InPostalCode", "InCountry", "InCompany", "InPhone", "InStock", "InWeb",
        "InFreeform", "InMelissaAddressKey", "InMelissaEnterpriseKey", "Results",
        "CompanyName", "CurrentCompanyName", "AddressLine1", "Suite", "City", "State",
        "PostalCode", "MelissaEnterpriseKey", "TotalContacts",
        "CountryCode", "CountryName", "DeliveryIndicator", "MelissaAddressKey",
        "MelissaAddressKeyBase", "Plus4",
        "EIN", "NAICSCode1", "NAICSCode2", "NAICSCode3", "SICCode1", "SICCode2", "SICCode3",
        "NAICSDescription1", "NAICSDescription2", "NAICSDescription3",
        "SICDescription1", "SICDescription2", "SICDescription3",
        "Latitude", "Longitude",
        "CensusBlock", "CensusTract", "CountyFIPS", "CountyName", "PlaceCode", "PlaceName",
        "Contacts", "EmployeesEstimate", "LocationType", "Phone", "SalesEstimate",
        "StockTicker", "WebAddress", "Response", "Timestamp",
    ),
    # Maps In... output columns whose names differ from their request field to that
    # request field, e.g. ("InCompany", "Comp").
    input_sources=(
        ("InAddressLine1", "A1"),
        ("InAddressLine2", "A2"),
        ("InPostalCode", "Postal"),
        ("InCountry", "Ctry"),
        ("InCompany", "Comp"),
        ("InPhone", "Phone"),
        ("InStock", "Stock"),
        ("InWeb", "Web"),
        ("InFreeform", "Freeform"),
        ("InMelissaAddressKey", "Mak"),
        ("InMelissaEnterpriseKey", "Mek"),
    ),
    # Minimum sets of record-level inputs needed to process a record. A record needs at
    # least one complete combination.
    input_combinations=(
        ("address_line_1", "city", "state", "postal_code"),
        ("free_form",),
        ("phone_number",),
        ("stock_ticker",),
        ("web_address",),
    ),
    # Groups of extra output columns. Each group is included only when the columns
    # parameter requests its name.
    column_groups=(
        ("GrpAddressDetails", (
            "CountryCode", "CountryName", "DeliveryIndicator", "MelissaAddressKey",
            "MelissaAddressKeyBase", "Plus4",
        )),
        ("GrpBusinessCodes", (
            "EIN", "NAICSCode1", "NAICSCode2", "NAICSCode3", "SICCode1", "SICCode2",
            "SICCode3",
        )),
        ("GrpBusinessDescription", (
            "NAICSDescription1", "NAICSDescription2", "NAICSDescription3",
            "SICDescription1", "SICDescription2", "SICDescription3",
        )),
        ("GrpGeoCode", ("Latitude", "Longitude")),
        ("GrpCensus", (
            "CensusBlock", "CensusTract", "CountyFIPS", "CountyName", "PlaceCode",
            "PlaceName",
        )),
    ),
    # Extra output columns that belong to no group. Each is included only when the
    # columns parameter requests it by name.
    column_names=(
        "Contacts", "EmployeesEstimate", "LocationType", "Phone", "SalesEstimate",
        "StockTicker", "WebAddress",
    ),
    # Maximum number of records sent in one request.
    batch_size=100,
)
