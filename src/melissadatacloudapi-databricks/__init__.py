"""
Run Melissa Cloud API products (name, phone, address, email, IP,
move, business and property verification) over a Databricks table. Use it to clean and enrich contact data
without writing request, batching or retry code yourself.

High-level flow of a notebook that uses this package:
  1. PICK      - choose a product constant (e.g. GLOBAL_ADDRESS_VERIFICATION).
  2. CONFIGURE - build a Config: license key, input/output tables, and the mapping from
                 Melissa parameters to your input columns.
  3. RUN       - call run(product, config, df, spark, dbutils). It validates the setup,
                 reads the input table, sends records to the API in batches, and saves
                 the results to the output table.
  4. INSPECT   - last_summary() reports how the run went. recover_unsaved() saves any
                 responses that were received but could not be written.

Public API exported here:
  - run / last_summary / recover_unsaved : the run entry point and its helpers.
  - Config                               : the settings passed to run().
  - Product and the product constants    : the per-product configuration.
  - RunError                             : the error raised when a run fails.
  - __version__                          : the package version.
"""

from ._version import __version__
from .config import Config
from .pipeline import last_summary, recover_unsaved, run
from .products import Product, GLOBAL_NAME, GLOBAL_PHONE, GLOBAL_ADDRESS_VERIFICATION, PERSONATOR_CONSUMER, GLOBAL_EMAIL, SMARTMOVER, GLOBAL_IP, BUSINESS_CODER, PROPERTY, PEOPLE_BUSINESS_SEARCH
from .context import RunError

__all__ = [
    "__version__", "Config", "RunError", "Product", "run", "recover_unsaved", "last_summary",
    "GLOBAL_NAME", "GLOBAL_PHONE", "GLOBAL_ADDRESS_VERIFICATION", 
    "PERSONATOR_CONSUMER", "GLOBAL_EMAIL", "SMARTMOVER", "GLOBAL_IP", "BUSINESS_CODER", "PROPERTY",
    "PEOPLE_BUSINESS_SEARCH",
]
