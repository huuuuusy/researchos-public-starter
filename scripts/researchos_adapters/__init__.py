"""Platform adapters for the ResearchOS kernel: read the Markdown research graph (``markdown_repo``),
plan the admission writes into it (``writeback``), stage and roll back writes (``filesystem_staging``),
keep the run-state ledger (``run_state``), build the bounded context pack and its receipt
(``context_pack``) and record local packets (dispatch).
"""
