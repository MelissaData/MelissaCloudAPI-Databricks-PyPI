"""Product configuration for the Melissa Property Cloud API.

This module looks up property details (parcel, owner, tax, sale, size, structure and
valuation data) for addresses and parcels through the Melissa Property Cloud API
(`LookupProperty`). It describes the product as a single `Product` constant (see
`base.py`), which the rest of the package uses to build requests, choose output columns and
process records in the pipeline.

The API returns each group of fields as a nested object (for example `Parcel` or `Tax`).
The output table is flat, so every field becomes one column named `<Group>_<Field>`, such as
`Parcel_FIPSCode` or `PrimaryOwner_Name1Full`. Deprecated groups and fields are left out of
the columns, but the full response is still available in the `Response` column.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    _GROUPS: The response groups and their (non-deprecated) fields.
    PROPERTY: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Property Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `Property` client for sending requests to the Property Cloud API. Its default
        endpoint is `/v4/WEB/LookupProperty`.
    """

    from melissadatacloudapi.cloudapis.Property import Property

    return Property(license_key)


def _record_request(melissa_address_key=None, **params):
    """Builds one record-level request for the Property Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        melissa_address_key: The property MAK. It is passed to the request class as `mak`,
            which is sent as the `MAK` field.
        **params: The remaining record-level parameters (`record_id`, `account`,
            `address_key`, `address_line_1`, `address_line_2`, `apn`, `city`, `country`,
            `fips`, `free_form`, `postal_code`, `state`), which already match the request
            class argument names.

    Returns:
        A `PropertyRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import PropertyRecordRequest

    return PropertyRecordRequest(mak=melissa_address_key or "", **params)


def _post_request(records, customer_id, transmission_reference=None, options=None, columns=None):
    """Builds the request-level (POST body) object for the Property Cloud API.

    `TotalRecords` is set to the number of records, because the API rejects the request with
    GE02 when it is blank. The empty request-level lookup fields the SDK adds (`APN`, `FIPS`,
    `FreeForm`, `PropertyMAK`, `OwnerMAK`) are dropped, because those are record-level fields
    in the API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        records: The record-level requests to send.
        customer_id: The license key.
        transmission_reference: Sent as `TransmissionReference`.
        options: Sent as `Options`, e.g. "Desc:on,LatestMortgage:on".
        columns: Sent as `Columns`, e.g. "GrpAll".

    Returns:
        An object whose `to_dict()` returns the POST body.
    """

    from melissadatacloudapi.PostReqestBase import PropertyPostRequest

    class _PropertyBody(PropertyPostRequest):
        def to_dict(self):
            body = super().to_dict()

            for name in ("APN", "FIPS", "FreeForm", "PropertyMAK", "OwnerMAK"):
                body.pop(name, None)

            return body

    return _PropertyBody(
        customer_id=customer_id, records=records, transmission_reference=transmission_reference,
        options=options, columns=columns or "", total_records=str(len(records)),
    )


# The response groups and their fields, taken from the LookupProperty reference guide. Each
# group is returned as one nested object named after the group, requested through the
# columns parameter as Grp<Group>. Deprecated groups and fields are left out.
_GROUPS = (
    ("Parcel", (
        "AccountNumber", "AlternateAPN", "CBSACode", "CBSAName", "CensusBlock",
        "CensusBlockGrp", "CensusTract", "County", "FIPSCode", "FormattedAPN", "MapBook",
        "MapPage", "MetropolitanDivision", "MinorCivilDivisionCode", "MinorCivilDivisionName",
        "MSACode", "MSAName", "PreviousAPN", "TaxJurisdiction", "UnformattedAPN",
    )),
    ("Legal", (
        "Block1", "LegalDescription", "LotNumber1", "LotNumber2", "LotNumber3", "Phase",
        "Quarter", "QuarterQuarter", "Range", "Section", "Subdivision", "Township",
        "TractNumber", "Unit",
    )),
    ("PropertyAddress", (
        "Address", "AddressKey", "BaseMAK", "CarrierRoute", "City", "Latitude", "Longitude",
        "MAK", "PrivacyInfo", "State", "Zip",
    )),
    ("ParsedPropertyAddress", (
        "PostDirectional", "PreDirectional", "Range", "StreetName", "Suffix", "SuiteName",
        "SuiteRange",
    )),
    ("PrimaryOwner", (
        "CompanyFlag", "MelissaIdentityKey1", "MelissaIdentityKey2", "Name1First", "Name1Full",
        "Name1Last", "Name1Middle", "Name1Suffix", "Name2First", "Name2Full", "Name2Last",
        "Name2Middle", "Name2Suffix", "TrustFlag", "VestingType",
    )),
    ("OwnerAddress", (
        "Address", "BaseMAK", "CarrierRoute", "City", "FormatInfo", "MAK", "PrivacyInfo",
        "State", "Zip",
    )),
    ("LastDeedOwnerInfo", (
        "Name1First", "Name1Full", "Name1Last", "Name1Middle", "Name1Suffix", "Name2First",
        "Name2Full", "Name2Last", "Name2Middle", "Name2Suffix",
    )),
    ("CurrentDeed", (
        "LenderName", "MortgageAmount", "MortgageDate", "MortgageDueDate",
        "MortgageLoanTypeCode", "MortgageTerm", "MortgageTermCode", "SecondMortgageAmount",
        "SecondMortgageLoanTypeCode",
    )),
    ("Tax", (
        "AssessedImprovementsPerc", "AssessedValueImprovements", "AssessedValueLand",
        "AssessedValueTotal", "AssrLastUpdated", "LastTaxRollUpdate", "MarketImprovementsPerc",
        "MarketValueImprovements", "MarketValueLand", "MarketValueTotal", "MarketValueYear",
        "PropertyUseGroup", "PropertyUseMuni", "PropertyUseStandardized", "TaxBilledAmount",
        "TaxDelinquentYear", "TaxExemptionAdditional", "TaxExemptionDisabled",
        "TaxExemptionHomeowner", "TaxExemptionSenior", "TaxExemptionVeteran",
        "TaxExemptionWidow", "TaxFiscalYear", "TaxRateArea", "YearAssessed", "YearBuilt",
        "YearBuiltEffective", "ZonedCodeLocal",
    )),
    ("PropertyUseInfo", (
        "PropertyUseGroup", "PropertyUseMuni", "PropertyUseStandardized", "YearBuilt",
        "YearBuiltEffective", "ZonedCodeLocal",
    )),
    ("SaleInfo", (
        "AssessorLastSaleAmount", "AssessorLastSaleDate", "AssessorPriorSaleAmount",
        "AssessorPriorSaleDate", "DeedLastDocumentNumber", "DeedLastSaleDate",
        "DeedLastSaleDocumentBook", "DeedLastSaleDocumentPage", "DeedLastSalePrice",
        "LastOwnershipTransferDate", "LastOwnershipTransferDocumentNumber",
    )),
    ("PropertySize", (
        "Area1stFloor", "Area2ndFloor", "AreaBuilding", "AreaBuildingDefinitionCode",
        "AreaGross", "AreaLotAcres", "AreaLotSF", "AreaUpperFloors", "AtticArea", "AtticFlag",
        "BasementArea", "BasementAreaFinished", "BasementAreaUnfinished", "LotDepth",
        "LotWidth", "ParkingCarport", "ParkingCarportArea", "ParkingGarage",
        "ParkingGarageArea",
    )),
    ("Pool", (
        "Pool", "PoolArea", "SaunaFlag",
    )),
    ("IntStructInfo", (
        "Construction", "ConstructionFireResistanceClass", "FlooringMaterialPrimary",
        "Foundation", "InteriorStructure", "PlumbingFixturesCount", "SafetyFireSprinklersFlag",
    )),
    ("IntRoomInfo", (
        "BathCount", "BathPartialCount", "BedroomsCount", "BonusRoomFlag", "BreakfastNookFlag",
        "CellarFlag", "ExcerciseFlag", "FamilyCode", "GameFlag", "GreatFlag", "HobbyFlag",
        "LaundryFlag", "MediaFlag", "MudFlag", "OfficeArea", "OfficeFlag", "RoomsCount",
        "SafeRoomFlag", "SittingFlag", "StoriesCount", "StormFlag", "StudyFlag", "SunroomFlag",
        "UnitsCount", "UtilityArea", "UtilityCode",
    )),
    ("IntAmenities", (
        "AccessabilityElevatorFlag", "AccessabilityHandicapFlag", "CentralVacuumFlag",
        "EscalatorFlag", "Fireplace", "FireplaceCount", "IntercomFlag", "SecurityAlarmFlag",
        "SoundSystemFlag", "WetBarFlag",
    )),
    ("ExtStructInfo", (
        "Exterior1Code", "OverheadDoorFlag", "RoofConstruction", "RoofMaterial",
        "StormShutterFlag", "StructureStyle",
    )),
    ("ExtAmenities", (
        "BalconyArea", "BreezewayFlag", "DeckArea", "DeckFlag", "FeatureBalconyFlag",
        "PatioArea", "PorchArea", "PorchCode", "ViewDescription",
    )),
    ("ExtBuildings", (
        "BathHouseArea", "BathHouseFlag", "BoatHouseArea", "BoatHouseFlag", "BuildingsCount",
        "CabinArea", "CabinFlag", "CanopyArea", "CanopyFlag", "GazeboArea", "GazeboFlag",
        "GranaryArea", "GranaryFlag", "GreenHouseArea", "GreenHouseFlag", "GuestHouseArea",
        "GuestHouseFlag", "KennelArea", "KennelFlag", "LeanToArea", "LeanToFlag",
        "LoadingPlatformArea", "LoadingPlatformFlag", "MilkHouseArea", "MilkHouseFlag",
        "OutdoorKitchenFireplaceFlag", "PoleStructureArea", "PoleStructureFlag",
        "PoolHouseArea", "PoolHouseFlag", "PoultryHouseArea", "PoultryHouseFlag",
        "QuonsetArea", "QuonsetFlag", "ShedArea", "ShedCode", "SiloArea", "SiloFlag",
        "StableArea", "StableFlag", "StorageBuildingArea", "StorageBuildingFlag",
        "UtilityBuildingArea", "UtilityBuildingFlag",
    )),
    ("Utilities", (
        "HVACCoolingDetail", "HVACHeatingDetail", "HVACHeatingFuel", "MobileHomeHookupFlag",
        "SewageUsage", "WaterSource",
    )),
    ("Parking", (
        "DrivewayArea", "DrivewayMaterial", "ParkingSpaceCount", "RVParkingFlag",
    )),
    ("YardGardenInfo", (
        "ArborPergolaFlag", "ArenaFlag", "BoatLiftFlag", "CourtyardArea", "CourtyardFlag",
        "FenceArea", "FenceCode", "GolfCourseGreenFlag", "PondFlag", "SportsCourtFlag",
        "SprinklersFlag", "TennisCourtFlag", "TopographyCode", "WaterFeatureFlag",
    )),
    ("EstimatedValue", (
        "ConfidenceScore", "EstimatedMaxValue", "EstimatedMinValue", "EstimatedValue",
        "ValuationDate",
    )),
    ("Shape", (
        "WellKnownText",
    )),
)

# One (column, response object, field) entry for every field, e.g.
# ("Parcel_FIPSCode", "Parcel", "FIPSCode").
_FLAT_FIELDS = tuple(
    (f"{group}_{field}", group, field) for group, fields in _GROUPS for field in fields
)

# The Grp<Group> column groups, each holding the flat columns of that group.
_COLUMN_GROUPS = tuple(
    (f"Grp{group}", tuple(f"{group}_{field}" for field in fields)) for group, fields in _GROUPS
)

# Every flat column, in group order. GrpAll requests all of them.
_ALL_FLAT_COLUMNS = tuple(column for column, _, _ in _FLAT_FIELDS)

# Output columns that echo the request, then the record result.
_BASE_COLUMNS = (
    "RecordID", "InAccount", "InAddressKey", "InAddressLine1", "InAddressLine2", "InAPN",
    "InCity", "InCountry", "InFIPS", "InFreeForm", "InMAK", "InPostalCode", "InState",
    "Results",
)

# The Property product definition used by the rest of the package.
PROPERTY = Product(
    name="Property",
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
        "account", "address_key", "address_line_1", "address_line_2", "apn", "city",
        "country", "fips", "free_form", "melissa_address_key", "postal_code", "state",
        "columns", "options",
    ),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("columns", "options"),
    # Output columns used when Config.output_columns is blank.
    default_output_columns=_BASE_COLUMNS,
    # Output columns used when "ALL" is requested.
    all_output_columns=_BASE_COLUMNS + _ALL_FLAT_COLUMNS + ("Response", "Timestamp"),
    # Minimum sets of record-level inputs needed to process a record. A record needs at
    # least one complete combination.
    input_combinations=(
        ("address_key",),
        ("fips", "apn"),
        ("fips", "account"),
        ("melissa_address_key",),
        ("free_form",),
        ("address_line_1", "postal_code"),
        ("address_line_1", "city", "state"),
    ),
    # Groups of extra output columns. Each is included only when the columns parameter
    # requests its name. GrpAll includes every group.
    column_groups=(("GrpAll", _ALL_FLAT_COLUMNS),) + _COLUMN_GROUPS,
    # Maps each flat output column to the field of the response object it is read from.
    flat_fields=_FLAT_FIELDS,
    # Maximum number of records sent in one request.
    batch_size=100,
)
