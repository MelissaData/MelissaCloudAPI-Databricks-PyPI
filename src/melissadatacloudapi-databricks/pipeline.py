"""
The run pipeline: reads an input table, sends the records to a Melissa Cloud API product in
batches, and saves the results to an output table. Use run() to process a table, and
recover_unsaved() if a save fails after the API has already returned (and billed) records.

High-level flow of run():
  0. START    - log the run settings.
  1. VALIDATE - check the config, and that existing output and jobs tables have every column
                the run writes. Done before any request so a bad setup fails for free.
  2. FETCH    - read the input table.
  3. CHECK    - table-level input checks in Spark, drop records already saved when
                duplicate_check is on, then validate and build each batch of requests.
  4. SEND     - POST one batch, retrying temporary failures, and verify the reply.
  5. SAVE     - hold each batch's rows and save them every save_every_records records.
  6. FINISH   - log and print the run summary. A failed or cancelled run saves what it
                holds first, then logs the failure.

The pieces in this file map onto that flow:
  - run / last_summary / recover_unsaved                : the public entry points.
  - validate_*, read_*, get_saved_record_ids            : steps 1 to 3 table checks.
  - fetch_input / select_pending / iter_batches         : steps 2 and 3.
  - build_request / input_fields / validate_batch       : turn input rows into API requests.
  - send_batch                                          : step 4.
  - to_output_row / hold_batch / save_held / save_rows  : step 5.
  - finish_run / fail_run                               : step 6.
"""

import json
import re
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, Iterator, List, Optional, Set, Tuple

from ._version import __version__
from .api import get_report_links, get_transmission_result, parse_response, post_with_retry
from .config import Config, validate_config
from .products.base import Product
from .context import RunContext, RunError, elapsed_ms, get_run_context

if TYPE_CHECKING:
    from pyspark.sql import DataFrame, Row

# API responses that failed to save, each with the values that were sent (the response
# does not echo them, and the In... columns need them). recover_unsaved() saves them.
# Each item is {"response": str, "request_inputs": dict, "batch_inputs": dict}.
unsaved_responses: List[Dict[str, Any]] = []


def sent_snapshot(ctx: RunContext, response: str) -> Dict[str, Any]:
    """Pair a response with the values sent for it, so its rows can be rebuilt later."""
    return {
        "response": response,
        "request_inputs": dict(ctx.request_inputs),
        "batch_inputs": dict(ctx.batch_inputs),
    }

# Current or most recent run.
last_run: Optional[RunContext] = None


# --- Output table --------------------------------------------------------------

def to_output_row(ctx: RunContext, record: Dict[str, Any]) -> Tuple[Any, ...]:
    """
    Convert one response record to an output row.

    Field matching is case-insensitive. Nested values are stored as JSON text, so every
    column is a string except Timestamp.

    Args:
        ctx: The run context, which holds the output columns and the values that were sent.
        record: One record from the API response.

    Returns:
        A tuple of values in the same order as ctx.output_columns.
    """

    # Convert a value to the string stored in the output table.
    def to_string(value: Any) -> Optional[str]:
        if value is None:
            return None
        return json.dumps(value) if isinstance(value, (dict, list)) else str(value)

    product = ctx.product
    fields = {name.lower(): value for name, value in record.items()}

    # In... columns echo the sent values, named "In" + the Cloud API field (e.g. InPostalCode).
    # The response column holds the full record. Timestamp is the save time.
    sent = {**ctx.request_inputs, **ctx.batch_inputs.get(str(record.get("RecordID")), {})}
    for name, value in sent.items():
        fields["in" + name.lower()] = value

    # Products with nested responses name flat columns after their group, e.g. Parcel_FIPSCode.
    if product.flat_fields:
        nested = {name.lower(): value for name, value in record.items() if isinstance(value, dict)}

        for column, group, field in product.flat_fields:
            values = {name.lower(): value for name, value in nested.get(group.lower(), {}).items()}
            fields[column.lower()] = values.get(field.lower())

    sent_by_name = {name.lower(): value for name, value in sent.items()}
    for column, source in product.input_sources:
        fields[column.lower()] = sent_by_name.get(source.lower())

    if product.response_column in ctx.output_columns:
        fields[product.response_column.lower()] = json.dumps(record, ensure_ascii=False, indent=4)
    fields["timestamp"] = datetime.now(timezone.utc)

    return tuple(
        fields["timestamp"] if name == "Timestamp" else to_string(fields.get(name.lower()))
        for name in ctx.output_columns
    )


def save_rows(
    ctx: RunContext, rows: List[Tuple[Any, ...]], table: Optional[str] = None, schema: Any = None,
) -> None:
    """
    Append rows to a table, creating it if needed.

    New output tables are clustered by RecordID, which keeps the duplicate check and
    recovery lookups fast.

    Args:
        ctx: The run context.
        rows: The rows to append, in column order.
        table: The table to write to. Defaults to the output table.
        schema: The schema of the rows. Defaults to the output table schema.
    """
    target = table or ctx.config.output_table
    writer = (
        ctx.spark.createDataFrame(rows, schema=schema or ctx.output_schema())
        .write.format("delta").mode("append")
    )

    if target == ctx.config.output_table and not ctx.spark.catalog.tableExists(target):
        writer = writer.clusterBy("RecordID")

    writer.saveAsTable(target)


def save_with_retry(
    ctx: RunContext, rows: List[Tuple[Any, ...]], table: Optional[str] = None, schema: Any = None,
) -> None:
    """
    Call save_rows() with retries and exponential backoff.

    Retries only repeat the save. They never call the API again, so no extra credits
    are spent.

    Args:
        ctx: The run context; its config sets the retry count and delay.
        rows: The rows to append, in column order.
        table: The table to write to. Defaults to the output table.
        schema: The schema of the rows. Defaults to the output table schema.

    Raises:
        Exception: The last save error, once Config.max_write_retries is used up.
    """
    config = ctx.config

    for attempt in range(config.max_write_retries + 1):
        try:
            save_rows(ctx, rows, table, schema)
            return
        except Exception as e:
            if attempt == config.max_write_retries:
                raise

            delay = config.write_retry_delay_seconds * 2 ** attempt
            ctx.log(
                "WRITE_RETRY", f"Save failed. Retry {attempt + 1} of {config.max_write_retries} in {delay}s.",
                severity="WARNING", show=True, error_source="databricks",
                error_class=type(e).__name__, error=ctx.clean(e),
            )
            time.sleep(delay)


def read_output_table(ctx: RunContext) -> Optional["DataFrame"]:
    """
    Read the output table.

    Returns:
        The output table as a DataFrame, or None if it does not exist.
    """
    return read_table(ctx, ctx.config.output_table)


def read_table(ctx: RunContext, table: str) -> Optional["DataFrame"]:
    """
    Read a table.

    tableExists can return True for a just-dropped table, so a not-found error on read
    also counts as missing.

    Args:
        ctx: The run context.
        table: The table name.

    Returns:
        The table as a DataFrame, or None if it does not exist.
    """
    if not ctx.spark.catalog.tableExists(table):
        return None

    try:
        df = ctx.spark.table(table)
        df.columns  # resolves the table, so a dropped one fails here
        return df
    except Exception as e:
        if "TABLE_OR_VIEW_NOT_FOUND" in str(e):
            return None
        raise


def get_saved_record_ids(ctx: RunContext) -> Set[str]:
    """
    Get the record ids already in the output table.

    Used to skip saved records on a rerun, and to avoid saving a recovered record twice.

    Returns:
        A set of RecordID values. Empty if the output table does not exist.
    """
    df = read_output_table(ctx)
    if df is None:
        return set()

    rows = df.select("RecordID").distinct().collect()

    return {row["RecordID"] for row in rows if row["RecordID"] is not None}


# --- Validation ----------------------------------------------------------------

def validate_output_table(ctx: RunContext) -> bool:
    """
    Validate the output table before the run starts.

    Returns:
        True if the table exists, False if it will be created.

    Raises:
        RunError: If the table exists but is missing columns the run writes.
    """
    return validate_table(ctx, "output", ctx.config.output_table, ctx.output_columns)


def validate_table(ctx: RunContext, kind: str, table: str, columns: List[str]) -> bool:
    """
    Check that an existing table has every column the run writes.

    Args:
        ctx: The run context.
        kind: What the table is for ("output" or "jobs"), used in the error message.
        table: The table name.
        columns: The columns the run will write.

    Returns:
        True if the table exists, False if it will be created.

    Raises:
        RunError: If the table exists but is missing any of the columns.
    """
    df = read_table(ctx, table)
    if df is None:
        return False

    existing = {name.lower() for name in df.columns}
    missing = [name for name in columns if name.lower() not in existing]

    # Fail now, otherwise the first save fails after credits are spent.
    if missing:
        raise RunError(
            f"The {kind} table {table} is missing columns: "
            f"{', '.join(missing)}. Drop the table so it is recreated, "
            "or add the columns.",
            "configuration",
        )

    return True


def validate_mapped_columns(ctx: RunContext, df: "DataFrame") -> None:
    """
    Check that every mapped column exists in the input table.

    Args:
        ctx: The run context; its config holds the parameter mapping.
        df: The input table.

    Raises:
        RunError: If a mapped column is not in the input table.
    """
    for param, column in ctx.config.parameter_mapping.items():
        # Blank mappings (optional parameters) are skipped.
        if str(column).strip() and column not in df.columns:
            raise RunError(
                f"Column '{column}' mapped to '{param}' was not found. "
                "Check the column name in the input table.",
                "configuration",
            )


def build_request(ctx: RunContext, row: "Row") -> Tuple[str, Any]:
    """
    Validate one input row and build its API request.

    Args:
        ctx: The run context.
        row: One row of the input table.

    Returns:
        A (record id, request) tuple. The record id is a string, to match RecordID in
        the output table.

    Raises:
        RunError: If a required parameter is empty in the row.
    """
    product = ctx.product
    mapping = ctx.config.parameter_mapping
    params: Dict[str, Any] = {}

    # Record-level parameters only, request-level ones go in the POST body.
    for param in product.required_record_params + product.optional_record_params:
        column = str(mapping.get(param, "")).strip()
        value = row[column] if column else None

        # Send only non-blank values.
        if value is not None and str(value).strip() != "":
            params[param] = value
        elif param in product.required_record_params:
            who = f"record_id '{params['record_id']}'" if params else "a record"
            raise RunError(
                f"Required parameter '{param}' (column '{column}') is empty for {who}.",
                "customer_data",
            )

    # Cast to string to match RecordID in the output table.
    params["record_id"] = str(params["record_id"])

    return params["record_id"], product.record_request(**params)


def input_fields(ctx: RunContext, row: "Row", record_id: str) -> Dict[str, Any]:
    """
    Get the record's raw mapped input values, blanks included, by Cloud API name.

    These feed the In... output columns, which echo what was sent.

    Args:
        ctx: The run context.
        row: One row of the input table.
        record_id: The record's id, as a string.

    Returns:
        A dict of Cloud API field name to input value.
    """
    product = ctx.product
    mapping = ctx.config.parameter_mapping
    values = {
        param: row[str(mapping[param]).strip()]
        for param in product.required_record_params + product.optional_record_params
        if str(mapping.get(param, "")).strip()
    }
    values["record_id"] = record_id

    return product.record_request(**values).to_dict()


# --- Steps ---------------------------------------------------------------------

def fetch_input(ctx: RunContext, df: Optional["DataFrame"]) -> "DataFrame":
    """
    Step 2: read the input table.

    Args:
        ctx: The run context.
        df: A DataFrame to use instead of reading Config.input_table, or None.

    Returns:
        The input DataFrame.

    Raises:
        RunError: If the input has no records.
    """
    ctx.step = "2_fetch input records"
    start = time.perf_counter()

    df = ctx.spark.table(ctx.config.input_table) if df is None else df
    ctx.input_count = df.count()

    if not ctx.input_count:
        raise RunError("The input table contains no records.", "customer_data")

    ctx.log(
        "INPUT_READ", f"Read {ctx.input_count} rows from {ctx.config.input_table}.",
        record_count=ctx.input_count, duration_ms=elapsed_ms(start),
    )

    return df


def select_pending(ctx: RunContext, df: "DataFrame") -> "DataFrame":
    """
    Step 3: run the table-level input checks in Spark and pick the rows to send.

    Row-level checks happen later, per batch, in validate_batch().

    Args:
        ctx: The run context.
        df: The input DataFrame.

    Returns:
        The rows still to send. With duplicate_check on, records already in the output
        table are left out, so a rerun resumes where it stopped.

    Raises:
        RunError: If a mapped column is missing, or the record ids are not unique.
    """
    from pyspark.sql import functions as F

    ctx.step = "3_check input table"
    start = time.perf_counter()
    config = ctx.config

    validate_mapped_columns(ctx, df)
    pending = df

    # Optional because it also reads the output table.
    if config.duplicate_check:
        record_id = F.col(f"`{config.parameter_mapping['record_id']}`").cast("string")
        repeated = (
            df.where(record_id.isNotNull()).groupBy(record_id.alias("id")).count()
            .where("count > 1").select("id").first()
        )

        if repeated:
            raise RunError(f"Duplicate record_id '{repeated['id']}'. Record IDs must be unique.", "customer_data")

        # Skip records already saved, so a rerun resumes where it stopped.
        saved = read_output_table(ctx)

        if saved is not None:
            saved_ids = saved.select(F.col("RecordID").alias("_saved_id")).where("_saved_id IS NOT NULL")
            pending = df.join(saved_ids, record_id == F.col("_saved_id"), "left_anti")

    ctx.pending_count = pending.count() if pending is not df else ctx.input_count
    ctx.skipped = ctx.input_count - ctx.pending_count

    ctx.log(
        "INPUT_CHECKED",
        f"{ctx.pending_count} records to send. {ctx.skipped} already in {config.output_table} and skipped.",
        record_count=ctx.pending_count, duration_ms=elapsed_ms(start),
        skipped=ctx.skipped, duplicate_check=config.duplicate_check,
    )

    # Flush now so log table problems surface early.
    ctx.flush()

    return pending


def iter_batches(ctx: RunContext, pending: "DataFrame") -> Iterator[List[Tuple[str, Any]]]:
    """
    Load all pending rows at once, then yield validated batches.

    Loading first means no Spark query stays open during the API calls. A bad row stops
    the run before its batch is sent.

    Args:
        ctx: The run context; the product sets the batch size.
        pending: The rows to send, from select_pending().

    Yields:
        One list of (record id, request) tuples per batch.
    """
    ctx.step = "3_load input"
    start = time.perf_counter()
    rows = pending.collect()

    ctx.log("INPUT_LOADED", f"Loaded {len(rows)} rows.", record_count=len(rows), duration_ms=elapsed_ms(start))

    size = ctx.product.batch_size

    for number, first in enumerate(range(0, len(rows), size), start=1):
        yield validate_batch(ctx, number, rows[first:first + size])


def validate_batch(ctx: RunContext, number: int, rows: List["Row"]) -> List[Tuple[str, Any]]:
    """
    Validate a batch of rows and build their requests.

    Args:
        ctx: The run context.
        number: The batch number, starting at 1.
        rows: The input rows in this batch.

    Returns:
        A list of (record id, request) tuples.

    Raises:
        RunError: If a row is missing a required value.
    """
    ctx.step = "3_validate batch"
    start = time.perf_counter()

    # Clear batch state so a validation error isn't logged against the previous batch.
    ctx.batch, ctx.batch_ids, ctx.response = {}, [], ""

    batch = [build_request(ctx, row) for row in rows]

    ctx.batch_inputs = {record_id: input_fields(ctx, row, record_id) for (record_id, _), row in zip(batch, rows)}

    # Flushed with the next save, no extra table write.
    ctx.batch = {"batch_number": number, "first_record_id": batch[0][0], "last_record_id": batch[-1][0]}
    ctx.log(
        "BATCH_VALIDATED", f"Validated batch {number}.",
        record_count=len(batch), duration_ms=elapsed_ms(start),
    )

    return batch


def send_batch(
    ctx: RunContext, number: int, position: str, batch: List[Tuple[str, Any]],
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Step 4: send one batch and verify the reply.

    Args:
        ctx: The run context.
        number: The batch number, starting at 1.
        position: A label such as "batch 2 of 5", used in messages.
        batch: The (record id, request) tuples to send.

    Returns:
        A (response text, records) tuple.

    Raises:
        RunError: If the request fails, or the API returns a different number of records
            or different record ids than were sent.
    """
    ctx.batch_ids = [record_id for record_id, _ in batch]
    ctx.batch = {
        "batch_number": number, "first_record_id": ctx.batch_ids[0], "last_record_id": ctx.batch_ids[-1],
    }
    ctx.response = ""
    ctx.step = "4_send POST request"

    # Log is flushed on save, not per request, to save time.
    ctx.log("BATCH_SENT", f"Sending {position}.", record_count=len(batch))
    ctx.batches_sent += 1
    ctx.batch_saved = False
    start = time.perf_counter()

    response = post_with_retry(ctx, [request for _, request in batch])
    ctx.response = response
    records = parse_response(ctx, response)

    ctx.log(
        "BATCH_RESPONSE", f"Received {len(records)} records for {position}.",
        record_count=len(records), duration_ms=elapsed_ms(start),
        transmission_result=get_transmission_result(response, ctx.product.error_code_field),
    )

    # A single-query product returns any number of matches for the one record sent.
    if not ctx.product.single_request and len(records) != len(batch):
        raise RunError(
            f"The API returned {len(records)} records for {len(batch)} sent. "
            f"{position.capitalize()} not saved.",
            "api",
        )

    returned_ids = {str(record.get("RecordID")) for record in records}

    if returned_ids != set(ctx.batch_ids):
        missing = sorted(set(ctx.batch_ids) - returned_ids)[:5]
        raise RunError(
            f"The API returned different record ids than were sent. "
            f"Missing: {missing}. {position.capitalize()} not saved.",
            "api",
        )

    return response, records


def hold_batch(ctx: RunContext, response: str, records: List[Dict[str, Any]]) -> None:
    """
    Step 5: hold a batch's output rows, and save once save_every_records are held.

    Args:
        ctx: The run context.
        response: The raw response, kept so it can be recovered if the save fails.
        records: The records from the response.
    """
    ctx.step = "5_save records"

    # Build rows now, while this batch's input values are available.
    ctx.held_rows.extend(to_output_row(ctx, record) for record in records)
    ctx.held_records += len(ctx.batch_ids)
    ctx.held_responses.append(sent_snapshot(ctx, response))
    ctx.batch_saved = True

    if len(ctx.held_rows) >= ctx.config.save_every_records:
        save_held(ctx)


def save_held(ctx: RunContext) -> None:
    """
    Save the held rows to the output table.

    On failure, keep their responses for recover_unsaved(), since the API already
    processed them, and raise the error.
    """
    if not ctx.held_rows:
        return

    ctx.step = "5_save records"
    start = time.perf_counter()
    count = len(ctx.held_rows)
    records = ctx.held_records

    # Every row in a save gets the same Timestamp.
    if "Timestamp" in ctx.output_columns:
        at = ctx.output_columns.index("Timestamp")
        now = datetime.now(timezone.utc)
        ctx.held_rows = [row[:at] + (now,) + row[at + 1:] for row in ctx.held_rows]

    try:
        save_with_retry(ctx, ctx.held_rows)
    except BaseException as e:
        keep_held(ctx, f"Could not save {count} records: {ctx.clean(e)}", type(e).__name__)
        raise

    ctx.saved += records
    ctx.saved_rows += count
    ctx.held_rows, ctx.held_responses, ctx.held_records = [], [], 0

    # A single-query product saves one row per match, so rows can outnumber records.
    rows_note = f" ({count} rows)" if count != records else ""

    # Flush the log with each save to keep it in step with the output table.
    ctx.log(
        "RECORDS_SAVED", f"Saved {records} records{rows_note}. {ctx.saved} records saved so far.",
        record_count=records, duration_ms=elapsed_ms(start),
    )
    ctx.flush()


def save_report_links(ctx: RunContext, response: str) -> None:
    """
    Store report links from the first response that has them.

    If a jobs table is set, the links are saved there once per JobID and PAFId. A failed
    save only warns, because the links still appear in the summary.

    Args:
        ctx: The run context.
        response: The raw response of the batch just sent.
    """
    from pyspark.sql import functions as F

    if ctx.report_links or not ctx.product.report_links:
        return

    ctx.report_links = get_report_links(ctx.product.report_links, response)
    table = ctx.config.jobs_table

    if not (ctx.report_links and table):
        return

    ctx.step = "5_save report links"
    start = time.perf_counter()

    # Job fields from the request. ListName is the field ending in "ListName", e.g.
    # SmartMover's OptionSmartMoverListName.
    sent = {name.lower(): value for name, value in ctx.request_inputs.items()}
    job = {
        "JobID": sent.get("jobid"),
        "PAFId": sent.get("pafid"),
        "ListName": next((value for name, value in sent.items() if name.endswith("listname")), None),
        "RunId": ctx.id,
    }
    job = {name: None if value is None else str(value) for name, value in job.items()}

    try:
        saved = read_table(ctx, table)

        if saved is not None and saved.where(
            F.col("JobID").eqNullSafe(job["JobID"]) & F.col("PAFId").eqNullSafe(job["PAFId"])
        ).limit(1).count():
            ctx.log(
                "JOB_LINKS_EXIST", f"Report links of job {job['JobID']} are already in {table}.",
                duration_ms=elapsed_ms(start),
            )
            return

        row = tuple(
            job.get(name, ctx.report_links.get(name)) for name in ctx.job_columns if name != "Timestamp"
        ) + (datetime.now(timezone.utc),)
        save_with_retry(ctx, [row], table, ctx.job_schema())
    except Exception as e:
        ctx.log(
            "JOB_LINKS_WRITE_FAILED",
            f"Could not save the report links to {table}: {ctx.clean(e)} They are in the summary.",
            severity="WARNING", show=True, error_source="databricks", error_class=type(e).__name__,
        )
        return

    ctx.log("JOB_LINKS_SAVED", f"Saved the report links of job {job['JobID']} to {table}.", duration_ms=elapsed_ms(start))


def keep_held(ctx: RunContext, reason: str, error_class: Optional[str] = None) -> None:
    """
    Keep unsaved responses for recover_unsaved().

    Each is also logged with its raw response so it can be recovered in a later session.

    Args:
        ctx: The run context.
        reason: Why the save failed, included in the log message.
        error_class: The name of the exception class, if any.
    """
    count = ctx.held_records
    unsaved_responses.extend(ctx.held_responses)
    ctx.unsaved += count

    for number, snapshot in enumerate(ctx.held_responses, start=1):
        ctx.log(
            "BATCH_WRITE_FAILED",
            f"{reason} The API already returned {count} records. Their responses are kept "
            f"for recovery ({number} of {len(ctx.held_responses)}).",
            severity="ERROR", raw_response=snapshot["response"], error_source="databricks",
            error_class=error_class, request_inputs=snapshot["request_inputs"],
            batch_inputs=snapshot["batch_inputs"],
        )

    ctx.held_rows, ctx.held_responses, ctx.held_records = [], [], 0
    ctx.flush()


def finish_run(ctx: RunContext) -> None:
    """Log and print the summary of a completed run."""
    ctx.step = "6_finish"
    ctx.batch = {}
    summary = ctx.summarize("Completed")

    ctx.log(
        "RUN_COMPLETED", f"Saved {ctx.saved} records. {ctx.skipped} skipped.",
        record_count=ctx.saved, duration_ms=elapsed_ms(ctx.timer), summary=summary,
    )
    ctx.print_summary(summary)


def fail_run(ctx: RunContext, e: BaseException) -> None:
    """
    Log and print the summary of a failed or cancelled run.

    Args:
        ctx: The run context.
        e: The exception that ended the run. A KeyboardInterrupt counts as a cancel.
    """
    cancelled = isinstance(e, KeyboardInterrupt)
    failed_step = ctx.step

    # Cancelled after the API replied but before the batch was held: keep the response
    # for recovery, since the records are already paid for.
    if cancelled and ctx.response and not ctx.batch_saved:
        try:
            parsed = len(parse_response(ctx, ctx.response))
            # Records sent, which is not the row count when a query can return several matches.
            kept = len(ctx.batch_ids) or parsed
            snapshot = sent_snapshot(ctx, ctx.response)
            unsaved_responses.append(snapshot)
            ctx.unsaved += kept
            ctx.log(
                "BATCH_WRITE_FAILED",
                f"Cancelled after the API returned {kept} records and before they were "
                "saved. The response is kept for recovery.",
                severity="ERROR", raw_response=ctx.response, record_count=kept,
                error_source="databricks", request_inputs=snapshot["request_inputs"],
                batch_inputs=snapshot["batch_inputs"],
            )
        except Exception:
            pass

    # Our own errors only need the license key masked, others get full cleaning.
    error_text = ctx.redact(e) if isinstance(e, RunError) else ctx.clean(e, 500)

    # Errors without a source in table steps (1, 2, 3, 5) are attributed to databricks.
    source = getattr(e, "source", "") or ("databricks" if failed_step[:1] in ("1", "2", "3", "5") else "unknown")

    summary = ctx.summarize("Cancelled" if cancelled else "Stopped")
    summary["Failed_step"] = failed_step
    summary["Error_source"] = None if cancelled else source

    # Skip raw_response if it was already logged as unsaved.
    ctx.log(
        "RUN_CANCELLED" if cancelled else "RUN_FAILED",
        f"Run {'cancelled' if cancelled else 'failed'} during '{failed_step}': {error_text}",
        severity="WARNING" if cancelled else "ERROR",
        raw_response=None if ctx.unsaved else ctx.response,
        record_count=ctx.saved, error_source=None if cancelled else source,
        error_class=type(e).__name__, summary=summary,
        record_ids=ctx.batch_ids if ctx.batch else None,
    )
    ctx.print_summary(summary)

    if ctx.unsaved:
        print(
            "The API already processed the unsaved records. Save them without new API "
            "calls with recover_unsaved()"
            + (f", or recover_unsaved('{ctx.id}') in a later session." if ctx.config.log_to_table else ".")
        )


# --- The run -------------------------------------------------------------------

def run(
    product: Product,
    config: Config,
    df: Optional["DataFrame"] = None,
    spark: Any = None,
    dbutils: Any = None,
) -> None:
    """
    Process every record in the input table and save the results to the output table.

    See the module docstring for the steps. Each step is logged, and written to the log
    table when Config.log_to_table is True. A summary is printed when the run ends.

    Args:
        product: The Melissa product to run, e.g. GLOBAL_NAME.
        config: The run settings.
        df: A DataFrame to use instead of reading Config.input_table.
        spark: The Spark session. Defaults to the active one.
        dbutils: The Databricks dbutils object, used to log the notebook path.

    Raises:
        ValueError: If the config is invalid.
        RunError: If the run fails. Records already returned by the API are saved
            first, or kept for recover_unsaved().
    """
    global last_run

    validate_config(config, product)

    if spark is None:
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()

    ctx = RunContext(product, config, spark, get_run_context(spark, dbutils))
    last_run = ctx

    try:
        # Step 0 - log the run settings
        ctx.step = "0_start"
        ctx.log(
            "RUN_STARTED", f"Run {ctx.id} started.",
            version=__version__, product=product.name, input_table=config.input_table,
            output_table=config.output_table,
            log_table=config.log_table if config.log_to_table else None,
            jobs_table=config.jobs_table, batch_size=product.batch_size, duplicate_check=config.duplicate_check,
            mapped_parameters=sorted(config.parameter_mapping),
            request_parameters=sorted(config.request_parameters),
            environment={name: value for name, value in ctx.context.items() if name != "user"},
        )

        # Step 1 - validate the setup
        ctx.step = "1_validate setup"
        output_exists = validate_output_table(ctx)

        if config.jobs_table:
            validate_table(ctx, "jobs", config.jobs_table, ctx.job_columns)

        ctx.log(
            "SETUP_VALIDATED",
            "Setup is valid. " + (
                f"{config.output_table} exists." if output_exists else f"{config.output_table} will be created, clustered by RecordID."
            ),
        )

        # Step 2 - read the input table
        df = fetch_input(ctx, df)

        # Step 3 - check the input and work out which records still need to be sent
        pending = select_pending(ctx, df)

        # Round up, so a partial last batch is counted.
        total = -(-ctx.pending_count // product.batch_size)

        print(
            f"Running: {ctx.pending_count} records in {total} batch(es). Run {ctx.id}."
            + (f" Steps are saved to {config.log_table}." if config.log_to_table else "")
        )

        # Steps 3 to 5 - for each batch: validate it, send it, then hold its rows to save
        for number, batch in enumerate(iter_batches(ctx, pending), start=1):
            position = f"batch {number} of {total}"
            response, records = send_batch(ctx, number, position, batch)
            hold_batch(ctx, response, records)
            save_report_links(ctx, response)

        # Step 6 - save whatever is still held, then log and print the summary
        save_held(ctx)
        finish_run(ctx)

    except BaseException as e:
        # On failure or cancel, save held rows first since they're paid for. If that
        # save fails, they are kept for recovery.
        try:
            save_held(ctx)
        except BaseException:
            pass

        fail_run(ctx, e)
        raise

    finally:
        # Flush remaining log entries, even on cancel.
        ctx.flush()

        if ctx.session is not None:
            ctx.session.close()


def last_summary() -> Dict[str, Any]:
    """
    Get the summary of the current or most recent run in this session.

    Returns:
        A copy of the summary dict, or an empty dict if no run has finished.
    """
    return dict(last_run.summary) if last_run else {}


def recover_unsaved(
    run_id: Optional[str] = None,
    product: Optional[Product] = None,
    config: Optional[Config] = None,
    spark: Any = None,
) -> int:
    """
    Save API responses that failed to save, without calling the API again.

    Without run_id, uses responses kept in this session. With run_id, reads them from the
    log table. Records already in the output table are skipped.

    Args:
        run_id: The id of an earlier run, from its summary or the log table.
        product: The product of the run. Defaults to the latest run's.
        config: The settings of the run. Defaults to the latest run's.
        spark: The Spark session. Defaults to the latest run's.

    Returns:
        The number of records saved.

    Raises:
        ValueError: If there is no earlier run to take settings from, or run_id is not
            a valid run id.
    """
    product = product or (last_run.product if last_run else None)
    config = config or (last_run.config if last_run else None)

    if product is None or config is None:
        raise ValueError("No run in this session. Pass the product and config.")

    spark = spark or (last_run.spark if last_run else None)

    if spark is None:
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()

    ctx = RunContext(product, config, spark)

    # Collect the responses to recover, from memory or from the log table.
    if run_id is None:
        snapshots = list(unsaved_responses)
    else:
        if not re.fullmatch(r"[0-9a-f]{12}", run_id):
            raise ValueError("Pass a run id from the log table, such as 'a1b2c3d4e5f6'.")

        rows = (
            spark.table(config.log_table)
            .where(f"run_id = '{run_id}' AND event = 'BATCH_WRITE_FAILED'")
            .select("raw_response", "details").collect()
        )
        snapshots = []
        for row in rows:
            if not row["raw_response"]:
                continue
            try:
                details = json.loads(row["details"] or "{}")
            except ValueError:
                details = {}
            snapshots.append({
                "response": row["raw_response"],
                "request_inputs": details.get("request_inputs") or {},
                "batch_inputs": details.get("batch_inputs") or {},
            })

    # Skip records already in the output table, so recovering twice does not duplicate rows.
    # The API response does not echo what was sent, so the In... columns are rebuilt from
    # the values kept with each response.
    saved_ids = get_saved_record_ids(ctx)
    output_rows = []
    missing_inputs = 0

    for snapshot in snapshots:
        ctx.request_inputs = snapshot["request_inputs"]
        ctx.batch_inputs = snapshot["batch_inputs"]

        if not (ctx.request_inputs or ctx.batch_inputs):
            missing_inputs += 1

        for record in parse_response(ctx, snapshot["response"]):
            if str(record.get("RecordID")) not in saved_ids:
                output_rows.append(to_output_row(ctx, record))

    if missing_inputs:
        print(
            f"Warning: {missing_inputs} response(s) have no sent values (logged by an older "
            "version), so their In... columns will be empty."
        )

    if output_rows:
        save_with_retry(ctx, output_rows)

    unsaved_responses.clear()
    print(f"Saved {len(output_rows)} recovered records to {config.output_table}.")

    return len(output_rows)
