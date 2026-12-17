"""Frozen SQLAlchemy Core model for revision 001. Never edit after release."""
import sqlalchemy as sa

metadata = sa.MetaData()
timestamp = sa.DateTime(timezone=True)
money = sa.Numeric(18, 2)


def required(name, dtype=sa.Text):
    return sa.Column(name, dtype, nullable=False)


datasets = sa.Table(
    "datasets", metadata, sa.Column("dataset_id", sa.UUID, primary_key=True),
    required("name"), required("synthetic", sa.Boolean), required("seed", sa.Integer),
    required("generator_version"), required("cutoff", timestamp),
    sa.Column("digest", sa.String(64), unique=True, nullable=False),
    sa.Column("created_at", timestamp, server_default=sa.func.now(), nullable=False),
)
runs = sa.Table(
    "import_runs", metadata, sa.Column("run_id", sa.UUID, primary_key=True),
    sa.Column("dataset_id", sa.UUID, sa.ForeignKey("datasets.dataset_id", ondelete="SET NULL")),
    required("digest"), required("status"), required("summary", sa.JSON),
    sa.Column("created_at", timestamp, server_default=sa.func.now(), nullable=False),
)


def reference(parent, *keys):
    names = ["dataset_id", *keys]
    return sa.ForeignKeyConstraint(names, [f"{parent}.{n}" for n in names])


def entity(name, keys, *fields, indexes=()):
    table = sa.Table(
        name, metadata,
        sa.Column("dataset_id", sa.UUID, sa.ForeignKey("datasets.dataset_id", ondelete="CASCADE")),
        *fields, sa.PrimaryKeyConstraint("dataset_id", *keys.split()),
    )
    for col in table.c:
        if isinstance(col.type, sa.Numeric):
            table.append_constraint(sa.CheckConstraint(f"{col.name} >= 0 AND {col.name} < 'NaN'::numeric"))
    for key in indexes:
        sa.Index(f"ix_{name}_{key}", table.c.dataset_id, table.c[key])
    return table


def number(name):
    return required(name, sa.Integer)


def amount(name):
    return required(name, money)


def line_ref():
    return (number("order_id"), number("line_no"), reference("order_items", "order_id", "line_no"))


check = sa.CheckConstraint
unique = sa.UniqueConstraint
entity("customers", "customer_id", number("customer_id"), required("customer_code"),
       unique("dataset_id", "customer_code"))
entity("locations", "location_id", number("location_id"), required("city"),
       required("state"), required("postal_code"))
entity("products", "product_id", number("product_id"), required("sku"),
       required("name"), required("category"), unique("dataset_id", "sku"))
entity("orders", "order_id", number("order_id"), number("customer_id"), number("location_id"),
       required("ordered_at", timestamp), required("status"), required("method"),
       reference("customers", "customer_id"), reference("locations", "location_id"),
       check("method IN ('cod','prepaid')"),
       check("status IN ('delivered','returned','failed','cancelled')"),
       indexes=("customer_id", "location_id", "ordered_at", "status"))
entity("order_items", "order_id line_no", number("order_id"), number("line_no"),
       number("product_id"), number("quantity"), amount("unit_price"), amount("unit_cost"),
       amount("gst_rate"), amount("gst_amount"), check("quantity > 0 AND line_no > 0 AND gst_rate <= 100"),
       reference("orders", "order_id"), reference("products", "product_id"), indexes=("product_id",))
entity("discounts", "discount_id", number("discount_id"), *line_ref(), required("promotion"),
       amount("amount"), unique("dataset_id", "order_id", "line_no"))
entity("payments", "payment_event_id", number("payment_event_id"), number("order_id"),
       reference("orders", "order_id"), required("event"), required("event_at", timestamp),
       amount("principal"), amount("fee"), check("event IN ('capture','refund')"),
       unique("dataset_id", "order_id", "event"))
entity("shipments", "shipment_id", number("shipment_id"), number("order_id"),
       reference("orders", "order_id"), required("carrier"), required("direction"),
       required("outcome"), required("event_at", timestamp), amount("freight"), amount("fulfilment"),
       check("direction IN ('outbound','reverse') AND outcome IN ('delivered','failed','received')"),
       unique("dataset_id", "order_id", "direction"))
entity("returns", "return_id", number("return_id"), *line_ref(), number("quantity"),
       required("reason"), amount("recovered"), required("received_at", timestamp),
       check("quantity > 0"), unique("dataset_id", "order_id", "line_no"),
       unique("dataset_id", "order_id", "line_no", "return_id"))
entity("refund_lines", "refund_id", number("refund_id"), *line_ref(), number("return_id"),
       reference("returns", "order_id", "line_no", "return_id"),
       required("recognised_at", timestamp), amount("amount"),
       unique("dataset_id", "order_id", "line_no"))
