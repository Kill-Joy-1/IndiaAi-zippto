"""Turns a plain-English question into SQL using fixed rules. No AI model is called.

Why no AI here: a language model can return a confident wrong number. These rules
either find a known measure or say they cannot answer, and the page always shows the SQL.
"""
import re

MEASURES = [  # (label, unit, SQL, words that ask for it) - first match wins, so specific ones come first
    ("Net GMV", "₹", "sum(gmv - refund_amount)::DOUBLE", r"net gmv|net sales|after refunds"),
    ("Refund rate", "%", "100.0 * sum(refund_amount)::DOUBLE / sum(gmv)::DOUBLE", r"refund\w*"),
    ("Night share of orders", "%", "100.0 * avg(is_night::INT)", r"night share|share of (?:night )?orders|(?:%|percent\w*) of orders"),
    ("Repeat rate", "%", None, r"repeat\w*|come back|order again"),
    ("Contribution margin per order", "₹", "avg(margin)::DOUBLE", r"margins?(?: per order)?|profitable|profit per order|profitability"),
    ("Total contribution margin", "₹", "sum(margin)::DOUBLE", r"total profit|total margin|profits?|loss(?:es)?|los(?:e|ing) money|cash"),
    ("On-time rate", "%", "100.0 * avg((delivered_minutes <= promised_minutes)::INT)", r"on[- ]?time|late deliver\w*|punctual\w*"),
    ("Average delivery time", "min", "avg(delivered_minutes)", r"delivery times?|how fast|minutes"),
    ("Average order value", "₹", "avg(gmv)::DOUBLE", r"aov|average orders?(?: values?| size)?|basket(?: size)?|order values?"),
    ("GMV", "₹", "sum(gmv)::DOUBLE", r"gmv|sales|revenue"),
    ("Customers", "", "count(DISTINCT customer_id)", r"customers?|users?|people"),
    ("Delivered orders", "", "count(*)", r"orders?|demand|deliveries"),
]
CITY = {"Bengaluru": r"bengaluru|bangalore|blr", "Mumbai": r"mumbai|bombay", "Gurugram": r"gurugram|gurgaon", "Hyderabad": r"hyderabad|hyd"}
BAND = {"2. Morning 06-11": r"mornings?", "3. Afternoon 11-17": r"afternoons?", "4. Evening 17-22": r"evenings?", "5. Late 22-24": r"late evenings?|late nights?"}
GROUP = {"free_delivery": r"free[- ]delivery(?: group)?|treatment(?: group)?", "control": r"control(?: group)?|paid delivery|paying"}
SPLIT = {"city": r"(?:by|per|each|every|which|what) (?:city|cities)|across cities", "week_no": r"(?:by|per|each|every|which|over) weeks?|weekly|trend",
         "hour_ist": r"(?:by|per|each|every|which|what) hours?|hourly", "hour_band": r"(?:by|per|each) (?:hour )?band",
         "store_id": r"(?:by|per|each|every|which|what) stores?", "experiment_group": r"(?:by|per|each|which) (?:experiment )?groups?",
         "period": r"night (?:vs\.?|versus|and|or|compared (?:to|with)) (?:the )?day|day (?:vs\.?|versus|and|or|compared (?:to|with)) (?:the )?night"}
FILLER = set("""a about all am and are at average avg be best biggest between by can compare compared did do does during each every for from get give had has have highest
how i in is it largest last launch least lowest many me most much night nights day days daytime number of on or our per placed please rate since show smallest tell than that the
their then there this to total us versus vs was we were what whats when where which who whole with worst zippto delivered value made make been order orders top each period
data week weeks city cities""".split())
CANNOT = r"\bwhy\b|\bshould\b|predict|forecast|next (?:week|month)|\bwill\b|recommend"


def parse(question):
    """Returns a dict with sql, params, title, unit, split and ignored words, or an 'error'."""
    text = " " + re.sub(r"[?!,;]", " ", question.lower()).strip() + " "
    if re.search(CANNOT, text):
        return {"error": "This page only looks up numbers. For decisions see **Settle it**, for reasons see **Experiment**, and for the future see **Forecast**."}
    rest = text

    def find(pattern):
        nonlocal rest
        hit = re.search(rf"(?<![\w-])(?:{pattern})(?![\w-])", rest)
        if hit:
            rest = rest[:hit.start()] + " " + rest[hit.end():]
        return hit

    split = next((c for c, p in SPLIT.items() if find(p)), None)
    where, params, notes = [], [], []

    def add(col, options, labels=None):
        chosen = [v for v, p in options.items() if find(p)]
        if chosen:
            where.append(f"{col} IN ({', '.join('?' * len(chosen))})")
            params.extend(chosen)
            notes.append(" and ".join((labels or {}).get(v, v) for v in chosen))
        return chosen

    cities = add("city", CITY)
    groups = add("experiment_group", GROUP, {"free_delivery": "free-delivery group", "control": "control group"})
    bands = add("hour_band", BAND, {k: k[3:] for k in BAND})
    share = re.search(MEASURES[2][3], text)
    if split != "period" and not share and not bands:
        if find(r"nights?|midnight"):
            where.append("is_night"); notes.append("night orders")
        elif find(r"days?|daytime"):
            where.append("NOT is_night"); notes.append("day orders")

    if find(r"before launch|pre[- ]launch"):
        where.append("NOT since_launch"); notes.append("before launch")
    elif w := find(r"weeks? (\d+)(?: ?(?:-|–|to|and) ?(\d+))?"):
        a, b = int(w[1]), int(w[2] or w[1])
        where.append("week_no BETWEEN ? AND ?"); params += [min(a, b), max(a, b)]
        notes.append(f"week {a}" if a == b else f"weeks {min(a, b)} to {max(a, b)}")
    elif find(r"(?:all|whole|entire) (?:16 weeks|time|period|data\w*)|16 weeks|overall"):
        notes.append("all 16 weeks")
    else:
        where.append("since_launch"); notes.append("since launch")

    measure = next((m for m in MEASURES if find(m[3])), None)
    if not measure:
        return {"error": "I could not tell which number you want. Try orders, GMV, average order value, margin, repeat rate, on-time or refund rate."}
    label, unit, expr, _ = measure
    if split is None:                            # naming two cities or groups means "compare them"
        split = "city" if len(cities) > 1 else "experiment_group" if len(groups) > 1 else None

    col = {"period": "CASE WHEN is_night THEN 'Night' ELSE 'Day' END"}.get(split, split)
    cond = " AND ".join(where) or "TRUE"
    source, value = f"orders\nWHERE {cond}", expr
    if label == "Repeat rate":
        value = "100.0 * avg((n >= 2)::INT)"
        source = f"(SELECT customer_id, {col + ' AS grp, ' if split else ''}count(*) AS n\n      FROM orders WHERE {cond} GROUP BY ALL)"
        col = "grp"
    if split:
        by_value = bool(re.search(r"\b(which|most|highest|best|biggest|largest|top|least|lowest|worst|smallest)\b", text))
        down = not re.search(r"\b(least|lowest|worst|smallest)\b", text)
        order = f"value {'DESC' if down else 'ASC'}" if by_value else "name"
        sql = f"SELECT {col} AS name, {value} AS value\nFROM {source}\nGROUP BY 1\nORDER BY {order}"
    else:
        sql = f"SELECT {value} AS value\nFROM {source}"
    ignored = [w for w in re.findall(r"[a-z][a-z'-]+|\d+", rest) if w not in FILLER]
    return {"sql": sql, "params": params, "title": f"{label}: {', '.join(notes)}", "unit": unit, "split": split, "ignored": ignored}
