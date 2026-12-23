"""Product configuration for the Melissa Global Email Cloud API.

This module verifies email addresses
through the Melissa Global Email Cloud API. It describes the product as a single
`Product` constant (see `base.py`), which the rest of the package uses to build requests,
choose output columns and process records in the pipeline.

Pieces in this file:
    _client: Builds the Cloud API client for this product from a license key.
    _record_request: Builds the per-record request object from record-level parameters.
    _post_request: Builds the request-level (POST body) object from request-level parameters.
    GLOBAL_EMAIL: The `Product` constant that ties the pieces above to the parameter and
        output column configuration.
"""

from .base import Product


def _client(license_key: str):
    """Builds the Global Email Cloud API client.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        license_key: The Melissa license key used to authenticate requests.

    Returns:
        A `GlobalEmail` client for sending requests to the Global Email Cloud API.
    """

    from melissadatacloudapi.cloudapis.GlobalEmail import GlobalEmail

    return GlobalEmail(license_key)


def _record_request(**params):
    """Builds one record-level request for the Global Email Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The record-level parameters, keyed by the names listed in `required_params`
            and `optional_params`.

    Returns:
        A `GlobalEmailRecordRequest` describing a single record.
    """

    from melissadatacloudapi.RecordRequests import GlobalEmailRecordRequest

    return GlobalEmailRecordRequest(**params)


def _post_request(**params):
    """Builds the request-level (POST body) object for the Global Email Cloud API.

    The import is deferred to the call so that the melissadatacloudapi package is only loaded
    when this product is actually used.

    Args:
        **params: The request-level parameters, keyed by the names listed in `request_params`.
            These are sent once per request rather than once per record.

    Returns:
        A `GlobalEmailPostRequest` that carries the request-level parameters.
    """

    from melissadatacloudapi.PostReqestBase import GlobalEmailPostRequest

    return GlobalEmailPostRequest(**params)


# The Global Email product definition used by the rest of the package.
GLOBAL_EMAIL = Product(
    name="Global Email",
    # Factories that build the Cloud API client, the per-record request and the
    # request-level (POST body) object for this product.
    client=_client,
    record_request=_record_request,
    post_request=_post_request,
    # Parameters that must be supplied for every record. The first one must be record_id.
    required_params=("record_id", "email"),
    # Parameters that may be supplied. Parameters also listed in request_params are sent
    # once per request instead of once per record.
    optional_params=("options",),
    # Parameters sent once per request in the POST body, not per record.
    request_params=("options",),
    # Options string used when the user does not supply one. It verifies the mailbox in
    # express mode and leaves WHOIS lookup and domain correction off.
    default_options="VerifyMailbox:Express,TimeToWait:5,WhoIsLookup:Off,DomainCorrection:Off",
    # Output columns used when Config.output_columns is blank.
    default_output_columns=(
        "RecordID", "InEmail", "Results", "EmailAddress", "EmailAgeEstimated", "BreachCount",
        "DeliverabilityConfidenceScore", "DomainName", "DomainTypeIndicator",
        "MailboxName", "PrivacyFlag", "TopLevelDomain", "TopLevelDomainName",
    ),
    # Output columns used when "ALL" is requested.
    all_output_columns=(
        "RecordID", "InEmail", "Results", "EmailAddress", "MailboxName", "DomainName",
        "DomainAuthenticationStatus", "TopLevelDomain", "TopLevelDomainName",
        "DateChecked", "EmailAgeEstimated", "DeliverabilityConfidenceScore",
        "DomainAgeEstimated", "DomainExpirationDate", "DomainCreatedDate",
        "DomainUpdatedDate", "DomainEmail", "DomainOrganization", "DomainAddress1",
        "DomainLocality", "DomainAdministrativeArea", "DomainPostalCode", "DomainCountry",
        "DomainCountryCode", "DomainAvailability", "DomainPrivateProxy", "PrivacyFlag",
        "MXServer", "DomainTypeIndicator", "BreachCount", "ActivityLevel", "Response",
        "Timestamp",
    ),
    # Maximum number of records sent in one request.
    batch_size=10,
)
