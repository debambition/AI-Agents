"""Conservative SQL guard, not a replacement for Databricks permissions."""

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


# Unknown/custom functions are intentionally denied: SELECT can invoke UDFs,
# secret lookups, external HTTP services, or AI functions with side effects.
SAFE_FUNCTIONS = frozenset("""
ABS AVG COUNT SUM MIN MAX ROUND CEIL CEILING FLOOR SQRT POWER MOD
COALESCE NULLIF IF IFNULL NVL NVL2 CASE CAST TRY_CAST
LOWER UPPER LENGTH CHAR_LENGTH CONCAT CONCAT_WS TRIM LTRIM RTRIM
SUBSTRING SUBSTR REPLACE SPLIT SPLIT_PART STARTSWITH ENDSWITH
DATE_TRUNC TIMESTAMP_TRUNC DATE_ADD DATE_SUB DATEDIFF DATE_DIFF
TIMESTAMPDIFF TIMESTAMP_DIFF TIMESTAMP_ADD TIMESTAMP_SUB
CURRENT_DATE CURRENT_TIMESTAMP YEAR MONTH DAY DAYOFMONTH DAYOFWEEK
HOUR MINUTE SECOND EXTRACT TO_DATE TO_TIMESTAMP DATE_FORMAT
STR_TO_DATE TIME_TO_STR TS_OR_DS_TO_DATE TS_OR_DS_ADD TS_OR_DS_DIFF
ROW_NUMBER RANK DENSE_RANK LAG LEAD FIRST_VALUE LAST_VALUE
PERCENTILE_CONT PERCENTILE_DISC APPROX_DISTINCT APPROX_COUNT_DISTINCT
STDDEV STDDEV_POP STDDEV_SAMP VARIANCE VAR_POP VAR_SAMP
GREATEST LEAST REGEXP_LIKE REGEXP_EXTRACT REGEXP_REPLACE
""".split())

FORBIDDEN_NODES = frozenset({
    "insert", "update", "delete", "merge", "create", "drop", "alter",
    "command", "into", "copy", "grant", "revoke", "transaction",
    "commit", "rollback", "use", "set", "execute", "call", "lock",
})


def validate_sql(statement: str) -> str:
    if not isinstance(statement, str) or not statement.strip():
        raise ValueError("Enter a SELECT query.")
    if len(statement) > 20000:
        raise ValueError("Query is too long (maximum 20,000 characters).")
    try:
        statements = sqlglot.parse(statement, read="databricks")
    except ParseError as error:
        raise ValueError("SQL could not be parsed as Databricks SQL.") from error
    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Only one SELECT statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise ValueError("Only SELECT queries (including WITH and set operations) are allowed.")
    for node in tree.walk():
        if node.key in FORBIDDEN_NODES:
            raise ValueError("SQL that modifies data or session state is not allowed.")
        if isinstance(node, exp.Table) and not isinstance(node.this, exp.Identifier):
            raise ValueError("Table-valued functions and direct file queries are not allowed.")
        if isinstance(node, exp.Table) and node.db.lower() in {"csv", "json", "parquet", "delta", "orc", "text"}:
            raise ValueError("Direct file queries are not allowed.")
        if isinstance(node, exp.Dot) and any(isinstance(child, exp.Func) for child in node.walk()):
            raise ValueError("Qualified function calls are not allowed.")
        if isinstance(node, exp.Func):
            name = node.name.upper() if isinstance(node, exp.Anonymous) else node.sql_name().upper()
            if name not in SAFE_FUNCTIONS:
                raise ValueError(f"Function {name} is not on the approved read-only function list.")
    return tree.sql(dialect="databricks")


def bounded_sql(statement: str, max_rows: int) -> str:
    if not 1 <= max_rows <= 1000:
        raise ValueError("Result limit must be between 1 and 1000.")
    clean = validate_sql(statement)
    # One extra row lets the UI reliably report truncation, even for UNION.
    return f"SELECT * FROM ({clean}) AS _answer LIMIT {max_rows + 1}"
