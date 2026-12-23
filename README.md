# MelissaCloudAPI-Databricks Python Package

## Overview

This package runs a Melissa Cloud API over a table in Databricks. It reads an input table,
sends the records to the API in batches, saves the results to an output table, and logs
each step. This lets developers call Melissa's cloud-based services directly from their
Databricks environment.

For more details about how to use the Melissa Databricks Package, please vist the [Melissa Docs](https://docs.melissa.com/software/databricks-notebooks-extras/databricks-package.html).

For details about the Melissa Cloud APIs, please click [here](https://docs.melissa.com/cloud-api/cloud-api/cloud-api-index.html).

## Features

- Batched API requests, with automatic retries for connection and temporary errors
- Results saved to a Delta output table, created automatically if it does not exist
- Optional step-by-step logging to a Delta log table
- Optional duplicate check that skips records already in the output table, so a rerun resumes where it stopped
- Recovery of records the API returned but that could not be saved, with `recover_unsaved()`, without new API calls

## Available APIs
- Business Coder
- Global Address Verification
- Global Email
- Global IP
- Global Name
- Global Phone
- People Business Search
- Personator Consumer
- Property
- SmartMover

## Requirements
- This package requires Databricks (Spark with Delta). It does not run in plain Python.

## Tested Environment
- Databricks serverless compute (Python 3.12)

## Getting Started

Explore Melissa’s Databricks Marketplace notebook listings for ready-to-use templates that you can access and run in your Databricks environment.

### Licensing

All Melissa cloud services require a license. This license is an encrypted series of letters, numbers, and symbols.
It can be either a Credit license or a Subscription license. Both use the same service,
so you do not need to change your code to move from one model to the other.

To learn more about how to set up a license key with Melissa, please click [here](https://docs.melissa.com/cloud-api/cloud-api/licensing.html).

Store your license key in a Databricks secret.

### Installation

```
%pip install melissadatacloudapi-databricks
```

### Usage

Create a `Config` in your notebook and pass it to `run`:

```python
from melissadatacloudapi-databricks import Config, GLOBAL_PHONE, run

run(GLOBAL_PHONE, Config(
    license_key=LICENSE_KEY,
    input_table="catalog.schema.input",
    output_table="catalog.schema.output",
    parameter_mapping={"record_id": "RecordId", "phone_number": "Phone", "country": "Country"},
    request_parameters={"options": "CallerID:True"},
    output_columns="ALL",
    log_to_table=True,
    log_table="catalog.schema.log",
    duplicate_check=False,
), spark=spark)
```

### Configuration

| Parameter | Description |
|---|---|
| `license_key` | Your Melissa license key. Required. |
| `input_table` | Table containing the records to process. Required. |
| `output_table` | Table the results are saved to. Created if it does not exist. Required. |
| `parameter_mapping` | Maps each record-level parameter to an input table column. Required. |
| `request_parameters` | Request-level parameters, such as `options`, SmartMover's `job_id` or People Business Search's `match_level` and `max_records`. Sent once with every batch. |
| `output_columns` | List or comma-separated string of output columns. Blank uses the product's default columns; `"ALL"` uses every column, including `Response` (the record's full response) and `Timestamp` (when it was saved). For Business Coder, Property, SmartMover and Personator Consumer, columns requested through the `columns` request parameter, such as `"GrpOriginal,Plus4"`, are added to the defaults. A group name includes all columns in that group. Property returns nested groups, so each field is saved as a column named `<Group>_<Field>`, such as `Parcel_FIPSCode`; request only the groups you need, since `GrpAll` adds about 300 columns. |
| `log_to_table` | When `True`, each step of the run is written to `log_table`. |
| `log_table` | Table for the run log. Required when `log_to_table` is `True`. |
| `duplicate_check` | When `True`, the run stops if the input has duplicate record IDs, and records already in the output table are skipped. |
| `save_every_records` | How many records to hold before saving to the output table. Default 15,000. If a run fails or is cancelled, held records are saved before it stops. |
| `jobs_table` | SmartMover only. Optional table for the job's CASS and NCOA report links, saved once per `JobID` and `PAFId` with the run ID and save time. The links always appear in the run summary. |

## Contact Us
For free technical support, please email us at DatabricksSupport@Melissa.com. 

For sales inquiries, contact DatabricksMarketplace@Melissa.com.
