"""Generate the November 2025 coffee-brand reconciliation exercise."""
import argparse
import csv
import hashlib
import json
import random
import tempfile
from time import sleep
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
FIRST = date(2025, 10, 18)
NOV = date(2025, 11, 1)
DEC = date(2025, 12, 1)
LAST = date(2025, 12, 14)
CUTOFF = datetime.combine(LAST, time(23, 59, 59), NY)
BLACK_FRIDAY = date(2025, 11, 28)
GOOGLE = ("Brand search", "Non-brand search", "Shopping")
META = ("Prospecting", "Retargeting")


def days(start, end):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(value):
    return value.isoformat(timespec="seconds") if value else ""


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def before_cutoff(timestamp):
    return timestamp if timestamp and timestamp <= CUTOFF else None


@dataclass(frozen=True)
class Order:
    id: str
    customer: str
    created: datetime
    paid: datetime | None
    cancelled: datetime | None
    fulfilled: datetime | None
    test: bool
    product: str
    list_cents: int
    discount: int
    refunded_at: datetime | None
    refund: int
    event_captured: bool
    id_captured: bool

    @property
    def total(self):
        return self.list_cents - self.discount

    def exclusion(self):
        if self.test:
            return "test"
        if not self.paid:
            return "unpaid"
        if self.cancelled:
            age = self.cancelled.timestamp() - self.created.timestamp()
            if age <= 86400 and (not self.fulfilled or self.cancelled < self.fulfilled):
                return "early cancellation"
        return ""


@dataclass(frozen=True)
class Touch:
    order: str
    platform: str
    campaign: str
    kind: str
    at: datetime


def make_orders(rng):
    orders = []
    customers = []
    for day in days(FIRST, LAST):
        volume = rng.randint(22, 34)
        if BLACK_FRIDAY <= day <= DEC:
            volume *= 2
        for _ in range(volume):
            if not customers or rng.random() > 0.23:
                customer = f"C{len(customers) + 1:05}"
                customers.append(customer)
            else:
                customer = rng.choice(customers)
            created = datetime.combine(day, time(18), NY) + timedelta(seconds=rng.randrange(4 * 3600))
            paid = created + timedelta(minutes=rng.randint(0, 9)) if rng.random() < 0.95 else None
            test = rng.random() < 0.025
            roll = rng.random()
            cancelled = fulfilled = None
            if roll < 0.075:
                cancelled = created + timedelta(hours=rng.randint(1, 12))
            else:
                if paid:
                    fulfilled = created + timedelta(days=rng.randint(1, 3))
                if roll < 0.11:
                    cancelled = created + timedelta(days=4)
            pack = rng.random() < 0.32
            price = 4200 if pack else 1800
            discount = price // 5 if BLACK_FRIDAY <= day <= DEC and rng.random() < 0.7 else 0
            refund_at = None
            refund = 0
            if paid and (cancelled or rng.random() < 0.055):
                refund_at = (cancelled or created) + timedelta(days=rng.randint(1, 8))
                refund = price - discount if cancelled or rng.random() < 0.6 else (price - discount) // 2
            refund_at = before_cutoff(refund_at)
            orders.append(Order(
                f"O{len(orders) + 1:06}", customer, created, before_cutoff(paid),
                before_cutoff(cancelled), before_cutoff(fulfilled), test,
                "Replenishment pack" if pack else "Single bag", price, discount,
                refund_at, refund if refund_at else 0, rng.random() < 0.93, rng.random() < 0.95,
            ))
    return orders


def interaction(rng, day, platform):
    kind = "view" if platform == "Meta" and rng.random() < 0.22 else "click"
    lag = rng.choices(range(14), weights=[18, 11, 8, 6, 5, 4, 4, 3, 3, 3, 3, 2, 2, 2])[0]
    touch_day = day - timedelta(days=lag)
    # Some December orders follow the Black Friday campaign burst.
    if DEC <= day <= DEC + timedelta(days=6) and rng.random() < 0.35:
        touch_day = BLACK_FRIDAY
    return kind, datetime.combine(touch_day, time(rng.randrange(9, 17), rng.randrange(60)), NY)


def qualifies(touch, order):
    window = 30 if touch.platform == "Google" else (7 if touch.kind == "click" else 1)
    elapsed = order.paid.timestamp() - touch.at.timestamp()
    return 0 <= elapsed <= window * 86400


def make_histories(orders, rng):
    # A claim requires both an eligible touch and a successful platform match.
    touches, google = [], []
    by_day = defaultdict(list)
    for order in orders:
        if not order.paid:
            continue
        by_day[order.created.date()].append(order)
        if rng.random() < 0.70:
            kind, at = interaction(rng, order.created.date(), "Google")
            touch = Touch(order.id, "Google", rng.choice(GOOGLE), kind, at)
            touches.append(touch)
            if qualifies(touch, order) and rng.random() < 0.94:
                google.append(touch)
    google_ids = {t.order for t in google}
    seen_touches = set(touches)
    a, b = list(google), list(google)
    for day, group in by_day.items():
        rng.shuffle(group)
        day_meta = []
        selected = []
        for start in range(0, len(group), 2):
            if rng.random() >= 0.82:
                continue
            kind, at = interaction(rng, day, "Meta")
            campaign = rng.choice(META)
            eligible = []
            for order in group[start:start + 2]:
                touch = Touch(order.id, "Meta", campaign, kind, at)
                if touch not in seen_touches:
                    seen_touches.add(touch)
                    touches.append(touch)
                if qualifies(touch, order):
                    eligible.append(touch)
            if not eligible:
                continue
            if len(eligible) == 2 and rng.random() < 0.6:
                chosen = rng.choice(eligible)
                selected.append(chosen)
                day_meta.append((chosen.campaign, chosen.kind, chosen.at))
            else:
                selected.extend(eligible)
                day_meta.extend((t.campaign, t.kind, t.at) for t in eligible)
        if NOV <= day < DEC:
            # Reassign compatible November Meta claims to hit low (Run A) and high (Run B) overlap
            # without altering daily campaign/date aggregates or any analyst-facing export.
            non_google = [o for o in group if o.id not in google_ids]
            in_google = [o for o in group if o.id in google_ids]
            low_orders = (non_google + in_google)[:len(day_meta)]
            high_orders = (in_google + non_google)[:len(day_meta)]
            for order, (campaign, kind, at) in zip(low_orders, day_meta):
                touch = Touch(order.id, "Meta", campaign, kind, at)
                if touch not in seen_touches:
                    seen_touches.add(touch)
                    touches.append(touch)
                a.append(touch)
            for order, (campaign, kind, at) in zip(high_orders, day_meta):
                touch = Touch(order.id, "Meta", campaign, kind, at)
                if touch not in seen_touches:
                    seen_touches.add(touch)
                    touches.append(touch)
                b.append(touch)
        else:
            a.extend(selected)
            b.extend(selected)
    return touches, {"A": a, "B": b}


def write_csv(path, headers, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)


def order_rows(orders):
    for o in orders:
        status = "paid" if o.paid else ("voided" if o.cancelled else "pending")
        if o.refunded_at:
            status = "refunded" if o.refund == o.total else "partially_refunded"
        yield (o.id, o.customer, stamp(o.created), stamp(o.paid), stamp(o.cancelled),
               stamp(o.fulfilled), int(o.test), status, o.product, money(o.discount),
               money(o.total), stamp(o.refunded_at), money(o.refund))


def emit(root, label, orders, touches, claims):
    visible = root / "analyst" / label
    private = root / "answer_keys" / label
    visible.mkdir(parents=True)
    private.mkdir(parents=True)
    index = {o.id: o for o in orders}
    distinct = set()
    interaction_counts, conversion_counts = Counter(), Counter()
    hidden_rows = []
    inventory = set(touches)
    for t in claims:
        o = index[t.order]
        key = (t.platform, o.id)
        require(t in inventory and key not in distinct, "Invalid or duplicate claim")
        require(o.paid and qualifies(t, o), "Claim outside platform window")
        require(o.paid.astimezone(NY).date() == o.created.astimezone(NY).date(),
                "Conversion and Shopify creation are on different local days")
        distinct.add(key)
        interaction_counts[t.platform, t.campaign, t.at.date()] += 1
        conversion_counts[t.platform, t.campaign, o.paid.date()] += 1
        hidden_rows.append((o.id, t.platform, t.campaign, t.kind, stamp(t.at), stamp(o.paid)))

    write_csv(visible / "shopify_orders.csv",
              ["Id", "Customer ID", "Created at", "Paid at", "Cancelled at", "Fulfilled at",
               "Test", "Financial Status", "Lineitem name", "Discount Amount", "Total",
               "Refunded at", "Refunded Amount"], order_rows(orders))
    write_csv(visible / "ga4_purchase_events.csv",
              ["event_timestamp", "event_name", "transaction_id", "value", "currency"],
              ((int(o.paid.timestamp()) * 1000000, "purchase", o.id if o.id_captured else "",
                money(o.total), "USD") for o in orders if o.paid and o.event_captured))
    write_csv(visible / "google_ads.csv", ["Day", "Campaign", "Conversions", "Conversions (by conv. time)"],
              ((day, c, interaction_counts["Google", c, day], conversion_counts["Google", c, day])
               for day in days(FIRST, LAST) for c in GOOGLE))
    for mode, counts in [("impression", interaction_counts), ("conversion", conversion_counts)]:
        write_csv(visible / f"meta_{mode}.csv",
                  ["date_start", "date_stop", "campaign_name", "action_type", "value"],
                  ((day, day, c, "offsite_conversion.fb_pixel_purchase", counts["Meta", c, day])
                   for day in days(FIRST, LAST) for c in META))
    write_csv(private / "platform_claims.csv",
              ["order_id", "platform", "campaign", "interaction_type", "interaction_at", "conversion_at"],
              sorted(hidden_rows))
    november = [o for o in orders if NOV <= o.created.date() < DEC]
    exclusions = Counter(o.exclusion() for o in november)
    recorded = Counter(o.created.date() for o in november)
    lower = upper = g = m = 0
    for day in days(NOV, DEC - timedelta(days=1)):
        gd = sum(conversion_counts["Google", c, day] for c in GOOGLE)
        md = sum(conversion_counts["Meta", c, day] for c in META)
        require(max(gd, md) <= recorded[day], "Invalid daily claim population")
        lower += max(0, gd + md - recorded[day])
        upper += min(gd, md)
        g += gd
        m += md
    overlap = sum(("Google", o.id) in distinct and ("Meta", o.id) in distinct for o in november)
    inflow = outflow = raw_claims = 0
    for t in claims:
        click_in = NOV <= t.at.date() < DEC
        purchase_in = NOV <= index[t.order].paid.date() < DEC
        raw_claims += click_in
        inflow += purchase_in and not click_in
        outflow += click_in and not purchase_in
    x = inflow - outflow
    y = len(november) - exclusions[""]
    require(x == g + m - raw_claims and lower <= overlap <= upper, "Truth check failed")
    require(g + m - exclusions[""] == raw_claims - len(november) + x + y, "Gap does not reconcile")
    booked = [o for o in november if not o.exclusion()]
    key = dict(recorded=len(november), booked=len(booked), exclusions={k:v for k,v in exclusions.items() if k},
               later_cancelled_booked=sum(o.cancelled is not None for o in booked),
               refunded_booked=sum(o.refund > 0 for o in booked),
               refunded_booked_usd=money(sum(o.refund for o in booked)),
               aligned_google=g, aligned_meta=m, date_adjustment=x, eligibility_adjustment=y,
               boundary_in=inflow, boundary_out=outflow, lower=lower, upper=upper, overlap=overlap)
    (private / "truth.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    return key


def generate(destination, seed):
    if destination.exists():
        raise FileExistsError(f"Choose a new output directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    orders = make_orders(rng)
    touches, histories = make_histories(orders, rng)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp) / "case1"
        keys = {label: emit(root, label, orders, touches, claims) for label, claims in histories.items()}
        write_csv(root / "answer_keys" / "touchpoints.csv",
                  ["linked_order_id", "platform", "campaign", "interaction_type", "interaction_at"],
                  ((t.order, t.platform, t.campaign, t.kind, stamp(t.at)) for t in touches))
        a, b = (root / "analyst" / label for label in ("A", "B"))
        require({p.name for p in a.iterdir()} == {p.name for p in b.iterdir()}, "Export lists differ")
        hashes = {}
        for path in sorted(a.iterdir()):
            data = path.read_bytes()
            require(data == (b / path.name).read_bytes(), f"Run B mismatch: {path.name}")
            hashes[path.name] = hashlib.sha256(data).hexdigest()
        unique = keys["A"]["lower"] == keys["A"]["upper"]
        if not unique:
            require(keys["A"]["overlap"] != keys["B"]["overlap"], "No alternative overlap constructed")
        verification = dict(seed=seed, coverage=[str(FIRST), str(LAST)], timezone=NY.key,
                            cutoff=stamp(CUTOFF), identical_exports_sha256=hashes,
                            overlap_check="uniquely determined" if unique else "different hidden counts verified",
                            claim_windows_and_daily_population="passed", reconciliation="passed")
        (root / "verification.json").write_text(json.dumps(verification, indent=2) + "\n", encoding="utf-8")
        # A Windows indexer can briefly hold a handle on a newly written tree.
        for attempt in range(6):
            try:
                root.rename(destination)
                break
            except PermissionError:
                if destination.exists() or attempt == 5:
                    raise
                sleep(0.15 * (attempt + 1))
    print(f"Verified {len(hashes)} matching export pairs. Output: {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("case1-output"))
    parser.add_argument("--seed", type=int, default=202511)
    args = parser.parse_args()
    generate(args.out.resolve(), args.seed)

