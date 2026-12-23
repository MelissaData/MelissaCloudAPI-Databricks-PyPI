"""
Settings for a run, and the checks that catch a bad setup before any credits are spent.

The pieces in this file:
  - Config                  : the settings passed to run() (license, tables, mapping, retries).
  - validate_config         : checks a Config against a Product and raises ValueError.
  - resolve_output_columns  : turns Config.output_columns into the final ordered column list.
  - requested_columns       : reads the columns request parameter.
  - split_names             : shared helper for list-or-comma-separated settings.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union

from .products.base import Product


def split_names(names: Union[str, List[str], None]) -> List[str]:
    """
    Split a list or comma-separated string into names, dropping blanks.

    Args:
        names: A list of names, a comma-separated string, or None.

    Returns:
        The names with surrounding whitespace removed and blanks left out.
    """
    names = names or []

    if isinstance(names, str):
        names = names.split(",")

    return [str(name).strip() for name in names if str(name).strip()]


def requested_columns(config: "Config", product: Product) -> List[str]:
    """
    Get the output columns requested by the columns request parameter.

    Groups expand to their columns and unknown names are dropped.

    Args:
        config: The run settings; its request_parameters may hold "columns".
        product: The product whose groups and requestable columns are matched.

    Returns:
        The requested column names in request order, without duplicates.
    """
    groups = {group.lower(): fields for group, fields in product.column_groups}
    known = {name.lower(): name for name in product.requestable_columns}
    columns: Dict[str, str] = {}

    for name in split_names(config.request_parameters.get("columns")):
        for field in groups.get(name.lower(), (known.get(name.lower(), ""),)):
            if field:
                columns.setdefault(field.lower(), field)

    return list(columns.values())


def resolve_output_columns(config: "Config", product: Product) -> List[str]:
    """
    Resolve the run's output columns from Config.output_columns.

    Matching is case-insensitive, groups expand to their columns, and duplicates are
    dropped. Group and named columns are only returned when the columns request
    parameter asks for them. With blank or "ALL", requested columns are added and
    unrequested ones are left out, since they would be empty. Explicitly listed names
    are used as given. RecordID is added if missing, since the run requires it.

    Args:
        config: The run settings.
        product: The product that defines the default, full and requestable columns.

    Returns:
        The ordered list of output column names for the run.
    """
    names = split_names(config.output_columns)
    groups = {group.lower(): fields for group, fields in product.column_groups}
    known = {name.lower(): name for name in product.every_output_column + product.requestable_columns}
    requestable = {name.lower() for name in product.requestable_columns}

    if not names or any(name.upper() == "ALL" for name in names):
        requested = requested_columns(config, product)
        base = list(product.every_output_column if names else product.default_output_columns)
        base = [name for name in base if name.lower() not in requestable]

        # Insert before the response column and Timestamp, which stay last.
        position = len(base)
        for name in (product.response_column, "Timestamp"):
            if name in base:
                position = min(position, base.index(name))

        names = base[:position] + requested + base[position:]

    columns: Dict[str, str] = {}

    for name in names:
        for column in groups.get(name.lower(), (name,)):
            columns.setdefault(column.lower(), known.get(column.lower(), column))

    if "recordid" not in columns:
        return ["RecordID", *columns.values()]

    return list(columns.values())


@dataclass
class Config:
    """
    Settings passed to run(). Build one per run; it is not changed while the run goes.

    Only the license key, the tables and parameter_mapping are required. Everything else
    has a default.
    """

    # The Melissa license key. Hidden from repr so it does not appear in logs or notebooks.
    license_key: str = field(repr=False)

    # The table to read records from, and the table results are appended to. They must be
    # different tables.
    input_table: str
    output_table: str

    # Record-level API parameter -> input column name. Blank skips an optional parameter.
    parameter_mapping: Dict[str, str]

    # Request-level API parameter -> value, sent with every batch, e.g.
    # {"options": "OptionName:Parameter,OptionName:Parameter"} or {"job_id": "..."}.
    # Blank skips an optional parameter.
    request_parameters: Dict[str, str] = field(default_factory=dict)

    # Log table, written only when log_to_table is True.
    log_table: Optional[str] = None
    log_to_table: bool = False

    # Jobs table for products with report links (e.g. SmartMover). Links are saved once
    # per JobID and PAFId.
    jobs_table: Optional[str] = None

    # When True, duplicate record ids in the input stop the run before sending, and
    # records already in the output table are skipped.
    duplicate_check: bool = False

    # Output columns in order, as a list or comma-separated string. Blank uses the
    # product defaults, "ALL" uses every column. Response holds the full record
    # response, Timestamp is the save time.
    output_columns: Union[str, List[str], None] = None

    # Records held in memory between saves to the output table. Fewer saves are faster.
    # Held records are saved on failure or cancel, but lost if the cluster stops.
    save_every_records: int = 15000

    # Retries for failed requests (max_retries) and failed saves (max_write_retries), with
    # the starting delay in seconds for each. The delay doubles after each retry.
    max_retries: int = 3
    retry_delay_seconds: float = 5
    max_write_retries: int = 2
    write_retry_delay_seconds: float = 3


def validate_config(config: Config, product: Product) -> None:
    """
    Validate the settings against the product before anything is sent.

    Checks, in order: required settings, the record and request parameters (missing,
    unknown, or in the wrong dict), the output columns, and that the tables are distinct.

    Args:
        config: The run settings to check.
        product: The product the settings are for.

    Raises:
        ValueError: If a setting is missing, unknown or conflicting. The message says
            which setting to fix.
    """
    required = ["license_key", "input_table", "output_table", "parameter_mapping"]

    if config.log_to_table:
        required.append("log_table")

    missing = [name for name in required if not getattr(config, name)]

    if missing:
        raise ValueError(
            f"Missing settings: {', '.join(missing)}. Set them in the Config before running."
        )

    if config.save_every_records < 1:
        raise ValueError("save_every_records must be at least 1.")

    for param in product.required_record_params:
        if not str(config.parameter_mapping.get(param, "")).strip():
            raise ValueError(f"Missing required parameter mapping: {param}")

    if product.input_combinations:
        mapped = {param for param, column in config.parameter_mapping.items() if str(column).strip()}

        if not any(set(combination) <= mapped for combination in product.input_combinations):
            options = "; ".join(" + ".join(combination) for combination in product.input_combinations)
            raise ValueError(
                f"{product.name} needs one of these input combinations mapped: {options}."
            )

    for param in product.required_request_params:
        if not str(config.request_parameters.get(param, "")).strip():
            raise ValueError(f"Missing required request parameter: {param}")

    # Reject unknown parameters, or ones in the wrong dict, instead of silently ignoring them.
    record_params = set(product.required_record_params) | set(product.optional_record_params)
    request_params = set(product.request_params)

    for param, column in config.parameter_mapping.items():
        if not str(column).strip() or param in record_params:
            continue

        if param in request_params:
            raise ValueError(
                f"'{param}' is a request-level parameter of {product.name}. "
                "Set it in request_parameters."
            )

        raise ValueError(
            f"'{param}' is not a parameter of {product.name}. "
            f"Use one of: {', '.join(sorted(record_params))}."
        )

    for param, value in config.request_parameters.items():
        if not str(value).strip() or param in request_params:
            continue

        if param in record_params:
            raise ValueError(
                f"'{param}' is a record-level parameter of {product.name}. "
                "Map it to a column in parameter_mapping."
            )

        raise ValueError(
            f"'{param}' is not a request-level parameter of {product.name}. "
            f"Use one of: {', '.join(sorted(request_params)) or 'none'}."
        )

    # Reject unknown output columns, since they would be saved as empty columns.
    valid = {
        name.lower(): name
        for name in (
            *product.every_output_column, *product.default_output_columns,
            *product.requestable_columns, *(group for group, _ in product.column_groups),
        )
    }
    unknown = [
        name for name in split_names(config.output_columns)
        if name.upper() != "ALL" and name.lower() not in valid
    ]

    if unknown:
        raise ValueError(
            f"Unknown output_columns for {product.name}: {', '.join(unknown)}. "
            f"Use ALL, a group name, or any of: {', '.join(valid.values())}."
        )

    if str(config.input_table).strip().lower() == str(config.output_table).strip().lower():
        raise ValueError("input_table and output_table are the same table. Use a different output table.")

    if config.jobs_table:
        if not product.report_links:
            raise ValueError(f"{product.name} has no report links. Leave jobs_table blank.")

        others = {
            "input_table": config.input_table, "output_table": config.output_table,
            "log_table": config.log_table if config.log_to_table else None,
        }

        for name, table in others.items():
            if table and str(table).strip().lower() == str(config.jobs_table).strip().lower():
                raise ValueError(f"jobs_table and {name} are the same table. Use a different jobs table.")

