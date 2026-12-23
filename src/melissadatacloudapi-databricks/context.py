"""
Holds everything that belongs to one run: settings, progress, counts, and the log.

A RunContext is created at the start of run() and passed to every step, so no step needs
global state. It also owns the log (printed and, optionally, written to a log table) and
builds the run summary.

The pieces in this file:
  - RunError         : the error type raised for any failure this package detects.
  - RunContext       : per-run state, schemas, text redaction, logging and the summary.
  - get_run_context  : reads the user, cluster and notebook details for the log.
  - elapsed_ms       : small timing helper.
  - LOG_FIELDS and related constants : the layout of the log table.
"""

import json
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from importlib import metadata
from typing import Any, Dict, List, Optional, Tuple

from pyspark.sql.types import LongType, StringType, StructField, StructType, TimestampType

from .config import Config, resolve_output_columns
from .products.base import Product


class RunError(RuntimeError):
    """
    An error raised by this package when a run cannot continue.

    The source attribute says where the problem came from, so a notebook or the log can
    tell a bad input from an outage. It is one of: customer_data, configuration,
    network, api, databricks.
    """

    def __init__(self, message: str, source: str = "") -> None:
        super().__init__(message)
        self.source = source


# Log table columns and types. There is one row per event. Extra fields go in the details
# column as JSON, and empty values are stored as null.
LOG_FIELDS = [
    ("run_id", StringType()), ("event_seq", LongType()), ("timestamp", TimestampType()),
    ("severity", StringType()), ("event", StringType()), ("step", StringType()),
    ("message", StringType()), ("batch_number", LongType()), ("record_count", LongType()),
    ("duration_ms", LongType()), ("error_source", StringType()),
    ("first_record_id", StringType()), ("last_record_id", StringType()),
    ("user", StringType()), ("details", StringType()), ("raw_response", StringType()),
]
LOG_COLUMNS = [name for name, _ in LOG_FIELDS]
LOG_SCHEMA = StructType([StructField(name, kind, True) for name, kind in LOG_FIELDS])

# Jobs table columns that come before the product's report link columns.
JOB_COLUMNS = ["JobID", "PAFId", "ListName", "RunId"]


def elapsed_ms(start: float) -> int:
    """
    Get the milliseconds elapsed since a time.perf_counter() value.

    Args:
        start: A value previously returned by time.perf_counter().

    Returns:
        The elapsed time, rounded to whole milliseconds.
    """
    return round((time.perf_counter() - start) * 1000)


def get_run_context(spark: Any, dbutils: Any = None) -> Dict[str, str]:
    """
    Get the user, cluster, runtime and notebook for this session, for the log.

    Every lookup is allowed to fail, because these details are only context. Anything
    that cannot be read comes back as an empty string instead of stopping the run.

    Args:
        spark: The active Spark session.
        dbutils: The Databricks dbutils object. If None, it is looked up from the
            notebook's IPython session.

    Returns:
        A dict with user, cluster_id, runtime, notebook_path, python and sdk_version.
    """

    # Run one lookup, returning "" if it raises or returns nothing.
    def attempt(read: Any) -> str:
        try:
            return str(read() or "")
        except Exception:
            return ""

    def notebook_path() -> str:
        found = dbutils

        if found is None:
            import IPython

            found = IPython.get_ipython().user_ns["dbutils"]

        return found.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()

    return {
        "user": attempt(lambda: spark.sql("SELECT current_user()").first()[0]),
        "cluster_id": attempt(lambda: spark.conf.get("spark.databricks.clusterUsageTags.clusterId")),
        "runtime": attempt(lambda: spark.conf.get("spark.databricks.clusterUsageTags.sparkVersion")),
        "notebook_path": attempt(notebook_path),
        "python": ".".join(str(part) for part in sys.version_info[:3]),
        "sdk_version": attempt(lambda: metadata.version("melissadatacloudapi")),
    }


class RunContext:
    """
    State for one run: settings, progress, counts and log.

    Create one per run and do not reuse it for a second run. It starts from a fresh run id,
    clock and counts each time.
    """

    def __init__(
        self, product: Product, config: Config, spark: Any, context: Optional[Dict[str, str]] = None,
    ) -> None:
        # What this run is doing: the product, the settings, the Spark session, and the
        # final ordered list of output columns.
        self.product = product
        self.config = config
        self.spark = spark
        self.output_columns = resolve_output_columns(config, product)

        # Run identity and timing. The run id is written to every log row and summary.
        self.id = uuid.uuid4().hex[:12]
        self.context = {"user": "", **(context or {})}
        self.start_time = datetime.now(timezone.utc)
        self.timer = time.perf_counter()

        # Log entries, how many are written to the log table, and whether writes still work.
        self.events: List[Dict[str, Any]] = []
        self.events_written = 0
        self.table_ok = True

        # Current step and batch.
        self.step = ""
        self.batch: Dict[str, Any] = {}
        self.batch_ids: List[str] = []
        self.batch_saved = True
        self.response = ""
        self.batch_inputs: Dict[str, Dict[str, Any]] = {}
        self.request_inputs: Dict[str, Any] = {}

        # Report links from the first response that has them.
        self.report_links: Dict[str, str] = {}

        # HTTP session reused across batches.
        self.session: Any = None

        # Output rows waiting to be saved, and their responses.
        self.held_rows: List[Tuple[Any, ...]] = []
        self.held_responses: List[Dict[str, Any]] = []
        # Input records behind the held rows. Equal to the row count, except for products
        # where one record can return several rows.
        self.held_records = 0

        # Summary counts, in input records. unsaved = records returned by the API but not
        # saved. saved_rows = output rows saved.
        self.input_count: Optional[int] = None
        self.pending_count: Optional[int] = None
        self.skipped = self.saved = self.saved_rows = self.batches_sent = self.unsaved = 0

        # Run summary, set when the run ends.
        self.summary: Dict[str, Any] = {}

    def output_schema(self) -> StructType:
        """
        Build the output table schema.

        Returns:
            A StructType with one nullable column per output column. All are strings
            except Timestamp.
        """
        return StructType([
            StructField(name, TimestampType() if name == "Timestamp" else StringType(), True)
            for name in self.output_columns
        ])

    @property
    def job_columns(self) -> List[str]:
        """
        Get the jobs table columns, in order.

        Returns:
            The job fields, then the product's report links, then Timestamp.
        """
        return JOB_COLUMNS + list(self.product.report_links) + ["Timestamp"]

    def job_schema(self) -> StructType:
        """
        Build the jobs table schema.

        Returns:
            A StructType with one nullable column per jobs column. All are strings
            except Timestamp.
        """
        return StructType([
            StructField(name, TimestampType() if name == "Timestamp" else StringType(), True)
            for name in self.job_columns
        ])

    # --- Text safety -----------------------------------------------------------

    def redact(self, text: Any) -> str:
        """
        Mask the license key, which can appear in exception text via the request URL.

        Args:
            text: Any value; it is converted to a string first.

        Returns:
            The text with the license key replaced by "[license]".
        """
        text = str(text)
        key = self.config.license_key

        return text.replace(str(key), "[license]") if key else text

    def clean(self, text: Any, limit: int = 300) -> str:
        """
        Make text safe to print or log: mask the license key and phone-like numbers,
        and truncate it. Use this on anything that may echo customer data back.

        Args:
            text: Any value; it is converted to a string first.
            limit: The most characters to keep before "..." is added.

        Returns:
            The cleaned, possibly truncated text.
        """
        # Skip digits that are part of a longer id, such as a UUID.
        text = re.sub(r"(?<![\w-])\+?\d[\d\s().\-]{6,}\d(?![\w-])", "[number]", self.redact(text))

        return text if len(text) <= limit else text[:limit] + "..."

    # --- Logging ---------------------------------------------------------------

    def log(
        self,
        event: str,
        message: str,
        severity: str = "INFO",
        show: bool = False,
        raw_response: Optional[str] = None,
        record_count: Optional[int] = None,
        duration_ms: Optional[int] = None,
        error_source: Optional[str] = None,
        **details: Any,
    ) -> None:
        """
        Record one event, tagged with the current step and batch.

        The event is always kept for the log table. It is printed only when show is
        True. A raw response goes to the log table only, never to the screen.

        Args:
            event: A short event code, e.g. "BATCH_RETRY".
            message: A readable description of what happened.
            severity: INFO, WARNING or ERROR.
            show: True to also print the event.
            raw_response: The full API response, kept in the log table only.
            record_count: How many records the event covers.
            duration_ms: How long the event took, in milliseconds.
            error_source: Where an error came from (see RunError).
            **details: Extra fields stored as JSON in the details column. Empty values
                are dropped.
        """
        now = datetime.now(timezone.utc)
        details = {key: value for key, value in details.items() if value not in (None, "")}
        message = self.redact(message)

        self.events.append({
            "run_id": self.id,
            "event_seq": len(self.events) + 1,
            "timestamp": now,
            "severity": severity,
            "event": event,
            "step": self.step,
            "message": message,
            "batch_number": self.batch.get("batch_number"),
            "record_count": record_count,
            "duration_ms": duration_ms,
            "error_source": error_source or None,
            "first_record_id": self.batch.get("first_record_id"),
            "last_record_id": self.batch.get("last_record_id"),
            "user": self.context["user"] or None,
            "details": self.redact(json.dumps(details, default=str)) if details else None,
            "raw_response": self.redact(raw_response) if raw_response else None,
        })

        if show:
            # Truncate long values on screen, the log table keeps them in full.
            shown = {"records": record_count, "ms": duration_ms, **details}
            shown_text = " ".join(
                f"{key}={str(value) if len(str(value)) <= 80 else str(value)[:80] + '...'}"
                for key, value in shown.items() if value not in (None, "")
            )
            print(f"{now:%H:%M:%S}  {severity:<7} {event:<18} {message}" + (f"  [{shown_text}]" if shown_text else ""))

    def flush(self) -> None:
        """
        Write log entries that are not yet in the log table.

        A log table problem never stops a run. On failure, warn once and turn off table
        logging for the rest of the run.
        """
        config = self.config

        if not (config.log_to_table and self.table_ok) or self.events_written >= len(self.events):
            return

        try:
            rows = [tuple(entry[column] for column in LOG_COLUMNS) for entry in self.events[self.events_written:]]
            (
                self.spark.createDataFrame(rows, schema=LOG_SCHEMA)
                .write.format("delta").mode("append")
                .option("mergeSchema", "true")
                .saveAsTable(config.log_table)
            )
            self.events_written = len(self.events)
        except Exception as e:
            self.table_ok = False
            print(
                f"Could not write to the log table {config.log_table}: {self.clean(e)}\n"
                "Table logging is turned off for this run. If the table was made by an "
                "earlier version, use a new log table name."
            )

    # --- Summary ---------------------------------------------------------------

    def summarize(self, status: str) -> Dict[str, Any]:
        """
        Build the run summary from the current counts.

        Args:
            status: How the run ended, e.g. "Completed" or "Failed".

        Returns:
            A dict of summary fields, including any report links. Counts that are not
            known yet, because the run stopped early, are None.
        """
        known = self.pending_count is not None
        links = {name: self.report_links.get(name) for name in self.product.report_links}

        # Rows differ from records only when one record can return several matches.
        rows = {"Output_rows_saved": self.saved_rows} if self.product.single_request else {}

        return {
            "RunId": self.id,
            "Status": status,
            "User": self.context["user"],
            "StartTime": self.start_time.isoformat(timespec="seconds"),
            "Time_elapsed": f"{time.perf_counter() - self.timer:.1f}s",
            "InputTable": self.config.input_table,
            "OutputTable": self.config.output_table,
            "Records_in_input": self.input_count,
            "Records_skipped": self.skipped if known else None,
            "Records_saved": self.saved,
            **rows,
            "Records_returned_not_saved": self.unsaved,
            "Records_not_processed": self.pending_count - self.saved - self.unsaved if known else None,
            "Batches_sent": self.batches_sent,
            "JobsTable": self.config.jobs_table or None,
            **links,
        }

    def print_summary(self, summary: Dict[str, Any]) -> None:
        """
        Print the run summary and keep it, so last_summary() can return it later.

        Args:
            summary: The dict returned by summarize().
        """
        self.summary = summary

        print(f"Run {summary['Status'].lower()}:")
        for name, value in summary.items():
            if name != "Status" and value not in (None, ""):
                print(f"  {name}: {value}")
