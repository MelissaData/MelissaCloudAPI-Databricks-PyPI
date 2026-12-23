"""Shared configuration model for Melissa Cloud API products.

Each product module in this package (Global Email, SmartMover, and so on) defines one `Product`
constant. A `Product` is a frozen description of how a Melissa Cloud API is called and what it
returns: the factories for the client and request objects, the accepted parameters, the output
columns and the batch size. The pipeline reads this configuration instead of hard-coding
product-specific behavior.
"""

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple


@dataclass(frozen=True)
class Product:
    """Stores product-specific configuration for a Melissa Cloud API.

    Instances are immutable and validated on creation (see `__post_init__`). The fields fall
    into these groups:

    * Identity and factories: `name`, `client`, `record_request` and `post_request`.
    * Single-query APIs: `single_request`, `send_single`, `records_field`, `error_code_field`
      and `ok_codes`.
    * Input parameters: `required_params`, `optional_params`, `request_params`,
      `input_sources` and `input_combinations`.
    * Output columns: `default_output_columns`, `all_output_columns`, `column_groups`,
      `column_names`, `flat_fields` and `response_column`.
    * Request defaults and limits: `default_options`, `default_actions`, `report_links` and
      `batch_size`.

    Attributes:
        name: Display name of the product, e.g. "Global Email".
        client: Factory that takes a license key and returns the Cloud API client.
        record_request: Factory that builds the per-record request object.
        post_request: Factory that builds the request-level (POST body) object.
    """

    # Display name of the product, e.g. "Global Email".
    name: str

    # Factories that build the Cloud API client (from a license key), the per-record request
    # and the request-level (POST body) object. Each product module imports its Melissa
    # classes lazily inside these factories.
    client: Callable[[str], Any]
    record_request: Callable[..., Any]

    # Parameters that must be supplied for every record. The first one must be record_id,
    # which identifies the record in the output.
    required_params: Tuple[str, ...]
    # Parameters that may be supplied. Names also listed in request_params are sent once per
    # request, and the rest are sent with each record.
    optional_params: Tuple[str, ...]

    # Output columns used when Config.output_columns is blank.
    default_output_columns: Tuple[str, ...]

    # Output columns used when "ALL" is requested. The default columns plus the response
    # column and Timestamp are used if this is empty (see every_output_column).
    all_output_columns: Tuple[str, ...] = ()

    # Extra output columns that belong to a group name, e.g. ("GrpName", ("NameFirst",
    # "NameLast")). Each group is included only when the columns parameter requests its name.
    column_groups: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()

    # Extra output columns that belong to no group, e.g. Plus4. Each is included only when
    # the columns parameter requests it by name.
    column_names: Tuple[str, ...] = ()

    # Maps flat output columns to nested response fields, as (column, response object, field),
    # e.g. ("Parcel_FIPSCode", "Parcel", "FIPSCode"). Used by products whose response nests
    # its fields in objects. Empty means the response fields are already flat.
    flat_fields: Tuple[Tuple[str, str, str], ...] = ()

    # Output column that holds each record's full JSON response. Products whose response
    # column has a different name, such as JSON_Response, override this.
    response_column: str = "Response"

    # Options string used when the user does not supply one, e.g. "VerifyMailbox:Express".
    default_options: str = ""
    # Actions string sent with every request, e.g. "NCOA" for SmartMover. Empty means none.
    default_actions: str = ""

    # Maps input column names to Cloud API response fields, e.g. ("InEmail", "EmailAddress").
    # Used for In... columns whose names differ from their request field.
    input_sources: Tuple[Tuple[str, str], ...] = ()

    # Minimum record-level input combinations required to process a record, e.g.
    # (("address_line_1", "postal_code"), ("email_address",)). A record needs at least one
    # complete combination.
    input_combinations: Tuple[Tuple[str, ...], ...] = ()

    # Parameters sent once per request in the POST body, not per record, e.g. "options". Each
    # must also appear in required_params or optional_params.
    request_params: Tuple[str, ...] = ()

    # Response-level report link fields, e.g. "CASSReportLink". Saved to the SmartMover jobs
    # table.
    report_links: Tuple[str, ...] = ()

    # Maximum number of records sent in one request. Must be at least 1.
    batch_size: int = 100

    # Factory that builds the request-level (POST body) object. Required unless
    # single_request is True.
    post_request: Optional[Callable[..., Any]] = None

    # True for APIs that take one query per request instead of a batch of records, such as
    # People/Business Search. Each input row is sent on its own (batch_size must be 1) and
    # each match in the response becomes one output row tagged with the input RecordID.
    single_request: bool = False

    # Single-request products only. Takes (client, record request, request-level parameters),
    # sends the query through the Cloud API client and returns the response text.
    send_single: Optional[Callable[[Any, Any, Dict[str, Any]], str]] = None

    # Response field that holds the records, and the field that holds the status code. The
    # defaults match the batch APIs. Single-request products override them, e.g. "Results"
    # and "ResultCode".
    records_field: str = "Records"
    error_code_field: str = "TransmissionResults"

    # Codes in error_code_field that are not failures, e.g. ("US01", "UE01"). When empty, any
    # code is treated as a failure.
    ok_codes: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validates the product configuration.

        Raises:
            ValueError: If the first required parameter is not record_id, if record_id is a
                request-level parameter, if a request-level parameter is not declared in
                required_params or optional_params, if batch_size is less than 1, or if the
                post_request, send_single or batch_size does not suit single_request.
        """
        if not self.required_params or self.required_params[0] != "record_id":
            raise ValueError("The first required parameter of a product must be record_id.")

        if "record_id" in self.request_params:
            raise ValueError("record_id cannot be a request-level parameter.")

        unknown = set(self.request_params) - set(self.required_params) - set(self.optional_params)

        if unknown:
            raise ValueError(
                f"Request-level parameters not in required_params or optional_params: "
                f"{', '.join(sorted(unknown))}."
            )

        if self.batch_size < 1:
            raise ValueError("The batch size of a product must be at least 1.")

        if self.single_request:
            if self.send_single is None:
                raise ValueError("A single-request product must define send_single.")

            if self.batch_size != 1:
                raise ValueError("The batch size of a single-request product must be 1.")
        elif self.post_request is None:
            raise ValueError("A product must define post_request unless it is a single-request product.")

        columns = [column.lower() for column, _, _ in self.flat_fields]

        if len(columns) != len(set(columns)):
            raise ValueError("The flat_fields of a product must have unique column names.")

    @property
    def every_output_column(self) -> Tuple[str, ...]:
        """Output columns used when "ALL" is requested.

        Returns:
            all_output_columns if it is set. Otherwise the default output columns followed by
            the response column and Timestamp.
        """
        return self.all_output_columns or self.default_output_columns + (self.response_column, "Timestamp")

    @property
    def requestable_columns(self) -> Tuple[str, ...]:
        """Output columns filled only when the columns parameter asks for them.

        Returns:
            The columns of every column group followed by the individually named columns.
        """
        return tuple(field for _, fields in self.column_groups for field in fields) + self.column_names

    @property
    def required_record_params(self) -> Tuple[str, ...]:
        """Required parameters sent with each record.

        Returns:
            The required parameters not listed in request_params.
        """
        return tuple(name for name in self.required_params if name not in self.request_params)

    @property
    def optional_record_params(self) -> Tuple[str, ...]:
        """Optional parameters sent with each record.

        Returns:
            The optional parameters not listed in request_params.
        """
        return tuple(name for name in self.optional_params if name not in self.request_params)

    @property
    def required_request_params(self) -> Tuple[str, ...]:
        """Required parameters sent once per request.

        Returns:
            The required parameters listed in request_params.
        """
        return tuple(name for name in self.required_params if name in self.request_params)

    @property
    def optional_request_params(self) -> Tuple[str, ...]:
        """Optional parameters sent once per request.

        Returns:
            The optional parameters listed in request_params.
        """
        return tuple(name for name in self.optional_params if name in self.request_params)
