"""Privacy rules, enforced by code on every query: aggregates only, groups under 10 hidden.

This reduces risk but is not a guarantee: comparing two allowed results can still
reveal something about a small group.
"""
import sqlglot
from sqlglot import exp

MIN_GROUP = 10
TABLES = {"visite", "pazienti"}
SAFE_AGGREGATES = (exp.Count, exp.Sum, exp.Avg, exp.Stddev)   # never return one person's value
PRIVATE = {"id_paziente", "id_visita", "data_visita"}
# The only things allowed inside count/sum/avg: columns and simple conditions (no arithmetic)
INSIDE_AGGREGATE = (exp.Column, exp.Identifier, exp.Literal, exp.Star, exp.Distinct, exp.Cast,
                    exp.DataType, exp.Paren, exp.Predicate, exp.Connector, exp.Not, exp.Case,
                    exp.If, exp.Boolean, exp.Null, exp.Neg, exp.Tuple)


class Blocked(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


def source_of(query):
    source = query.args.get("from_") or query.args.get("from")
    require(source, "the query needs a FROM clause")
    return source.this


def is_group_key(item, position, keys):
    expr = item.unalias()
    return any(k == expr or k.sql() == item.alias_or_name or k.sql() == str(position) for k in keys)


def check_private_columns(query):
    """Identifiers and dates may be counted, joined or grouped, never used to pick someone out."""
    names = {t.alias_or_name for t in query.find_all(exp.Table)} | TABLES
    for column in query.find_all(exp.Column):
        require(column.name not in names, "a whole row cannot be used as a value")
        if column.name not in PRIVATE:
            continue
        parent = column.parent
        if column.name == "data_visita":
            # year(data_visita), or a range that starts and ends on whole years
            bound = parent.expression if isinstance(parent, (exp.GTE, exp.LT, exp.LTE)) else None
            first_day, last_day = isinstance(parent, (exp.GTE, exp.LT)), isinstance(parent, exp.LTE)
            whole_year = (isinstance(bound, exp.Literal) and parent.this is column and
                          ((first_day and bound.this.endswith("-01-01")) or
                           (last_day and bound.this.endswith("-12-31"))))
            extract = column.find_ancestor(exp.Extract)
            year_part = extract and extract.this.name.upper() == "YEAR"
            ok = column.find_ancestor(exp.Year) or year_part or whole_year
        else:
            join_key = (isinstance(parent, exp.EQ) and column.find_ancestor(exp.Join)
                        and isinstance(parent.left, exp.Column) and isinstance(parent.right, exp.Column)
                        and parent.left.name == parent.right.name)
            subquery_output = (isinstance(parent, exp.Select) and column.arg_key == "expressions"
                               and parent is not query)
            # id_paziente IN (SELECT id_paziente ...): links two tables, names nobody
            member = (isinstance(parent, exp.In) and parent.this is column
                      and parent.args.get("query") is not None and not parent.expressions)
            ok = (join_key or member or subquery_output or isinstance(parent, exp.Group)
                  or column.find_ancestor(exp.Count))
        require(ok, f"{column.name} cannot be used this way")
    for alias in query.find_all(exp.Alias):
        require(alias.alias not in PRIVATE, "identifier names cannot be reused")
    for alias in query.find_all(exp.TableAlias):
        require(not alias.columns, "columns cannot be renamed")


def check_subquery_outputs(query):
    """A subquery may return columns and summaries, not computed values that isolate a person."""
    for select in query.find_all(exp.Select):
        if select is query:
            continue
        for item in select.expressions:
            value = item.unalias()
            if isinstance(value, exp.Column):
                continue
            require(isinstance(value, exp.AggFunc) and not value.find(exp.Case, exp.If, exp.Predicate),
                    "subqueries may return only columns and plain summaries")


def patient_counter(query):
    """How to count patients in the query's FROM: returns (count expression, condition -> SQL)."""
    source = source_of(query)
    if isinstance(source, exp.Table):
        counted = f"DISTINCT {source.alias_or_name}.id_paziente"
    else:
        require(isinstance(source, exp.Subquery) and isinstance(source.this, exp.Select), "unsupported FROM")
        inner = source.this
        if "id_paziente" in inner.named_selects:
            counted = "DISTINCT id_paziente"
        else:
            group = inner.args.get("group")
            require(group and [k.name for k in group.expressions] == ["id_paziente"],
                    "the subquery must select id_paziente or group by it")
            counted = "*"
    return f"count({counted})"


def guard(sql: str):
    """Check the query and add hidden counts. Returns (safe_sql, number of hidden columns)."""
    statements = sqlglot.parse(sql, read="duckdb")
    require(len(statements) == 1 and isinstance(statements[0], exp.Select), "only one SELECT is allowed")
    query = statements[0]
    require(not query.args.get("with_") and not query.args.get("with"), "WITH is not supported")
    for table in query.find_all(exp.Table):
        require(table.name in TABLES and not table.db, "unknown table")
    require(not query.find(exp.Columns), "COLUMNS() is not supported")
    check_private_columns(query)
    check_subquery_outputs(query)

    group = query.args.get("group")
    keys = list(group.expressions) if group else []
    require(not group or keys, "list the GROUP BY columns")

    counts, conditions = [], []
    for position, item in enumerate(query.expressions, start=1):
        require(not item.find(exp.Subquery, exp.Select, exp.Window), "no subqueries in the output")
        if is_group_key(item, position, keys):
            require(not {c.name for c in item.find_all(exp.Column)} & {"id_paziente", "id_visita"},
                    "identifiers cannot be shown")
            continue
        aggregates = list(item.find_all(exp.AggFunc))
        require(aggregates and all(isinstance(a, SAFE_AGGREGATES) for a in aggregates),
                "only count, sum, avg and stddev may be returned")
        for column in item.find_all(exp.Column):
            require(column.find_ancestor(exp.AggFunc, exp.Filter), "individual values cannot be returned")
        for aggregate in aggregates:
            whole = aggregate.parent if isinstance(aggregate.parent, exp.Filter) else aggregate
            for node in aggregate.this.walk() if aggregate.this else []:
                require(isinstance(node, INSIDE_AGGREGATE), "no calculations inside an aggregate")
            if isinstance(aggregate, (exp.Count, exp.Sum)):
                counts.append(whole.copy())   # checked even if wrapped in round() or arithmetic
            if isinstance(whole, exp.Filter):
                conditions.append(whole.expression.this)
            for case in aggregate.find_all(exp.Case):
                require(case.this is None, "use CASE WHEN <condition>")
                conditions += [branch.this for branch in case.args["ifs"]]
            body = aggregate.this
            while isinstance(body, (exp.Cast, exp.Paren)):
                body = body.this
            if isinstance(body, (exp.Predicate, exp.Connector, exp.Not)):
                conditions.append(body)

    counter = patient_counter(query)
    # Every condition inside an aggregate must itself match 0 or at least MIN_GROUP patients
    hidden = counts + [sqlglot.parse_one(f"{counter} FILTER (WHERE {c.sql(dialect='duckdb')})", read="duckdb")
                       for c in conditions]
    hidden.append(sqlglot.parse_one(counter, read="duckdb"))   # last: patients behind the row
    safe = query.select(*[exp.alias_(h, f"_hidden{i}") for i, h in enumerate(hidden)])
    return safe.sql(dialect="duckdb"), len(hidden)


def hide_small_groups(rows: list, extra: int):
    """Drop rows about fewer than MIN_GROUP patients. Returns (visible rows, hidden count)."""
    visible = [row[:-extra] for row in rows
               if row[-1] >= MIN_GROUP
               and not any(v is not None and 0 < v < MIN_GROUP for v in row[-extra:-1])]
    return visible, len(rows) - len(visible)
