"""Frozen PostgreSQL trigger DDL shared by migration ae410003 and create_all."""

from sqlalchemy import text

TABLES_V1 = (
    "countries",
    "indicators",
    "source_catalog",
    "normalized_observations",
    "release_calendar",
    "derived_metrics",
    "metric_versions",
)


def install_v1(execute):
    execute(
        text("INSERT INTO dataset_generation VALUES (1, 0, gen_random_uuid()::text)")
    )
    execute(
        text("""
        CREATE FUNCTION bump_dataset_v1() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP <> 'TRUNCATE' THEN
                IF NOT EXISTS (SELECT FROM changes) THEN RETURN NULL; END IF;
            END IF;
            UPDATE dataset_generation SET generation=generation+1 WHERE id=1;
            IF NOT FOUND THEN RAISE EXCEPTION 'Missing dataset generation'; END IF;
            RETURN NULL;
        END $$
    """)
    )
    for table in TABLES_V1:
        for op, ref in (
            ("INSERT", "NEW"),
            ("UPDATE", "NEW"),
            ("DELETE", "OLD"),
            ("TRUNCATE", None),
        ):
            transition = f"REFERENCING {ref} TABLE AS changes" if ref else ""
            execute(
                text(
                    f"CREATE TRIGGER dataset_{op} AFTER {op} ON {table} {transition} "
                    "FOR EACH STATEMENT EXECUTE FUNCTION bump_dataset_v1()"
                )
            )
