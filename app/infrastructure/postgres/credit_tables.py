from sqlalchemy import BigInteger, DateTime, Numeric, Text, column, table


accounts = table(
    "accounts",
    column("user_id", Text()),
    column("balance", Numeric(18, 2)),
)
credit_operations = table(
    "credit_operations",
    column("user_id", Text()),
    column("payment_id", Text()),
    column("amount", Numeric(18, 2)),
    column("type", Text()),
    column("id", BigInteger()),
    column("created_at", DateTime(timezone=True)),
)
