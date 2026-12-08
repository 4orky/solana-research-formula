# The Daily Solana Research Formula, picked by hand and by score.
#
# The brief (make.fun, "The Daily Solana Research Formula"): a practical
# AI workflow formula that automates daily Solana market research and
# alerting, written as ordered steps, in 1 to 600 characters. The house
# judge, a quantitative researcher, weighs, most important first: (1) a
# practical formula as ordered steps, not general commentary; (2) data
# sources, models and tools named, with what each contributes; (3) the
# daily loop in order -- when it runs, what it checks, the signals that
# trigger a decision, what happens afterwards; (4) alerting -- what is
# alerted on, thresholds, routing, repeat suppression; (5) real-world
# behaviour -- rate limits, cost, missing data, retries, failing safe
# and loud. A formula must survive a quiet Sunday and a violent day.
#
# First pass: twelve original formulas, each marked 0-5 on those five
# measures in the judge's order, weights 5, 4, 3, 2, 1. The highest
# total wins; the second pass (polish) then revises the winner once.
from hashlib import sha256
from sys import argv, stderr, stdout
import os as _os

LIMIT = 600
IMPORTANCE = (5, 4, 3, 2, 1)
OUT = "/output/entry.txt"
SUCCESS = 0
PROBLEM = 1

CANDIDATES = [
    {"line": "06:00 UTC daily: 1) Pull Pyth SOL/USD, Birdeye prices, Helius whale transfers, DefiLlama TVL, LunarCrush sentiment. 2) Score tokens 0-100: momentum 30, volume vs 30d median 25, whale flow 20, TVL change 15, sentiment 10. 3) Telegram alert >=75, act >=85 with two agreeing signals; one alert per token+signal per 4h; digest 18:00 UTC. 4) Quiet day: thresholds +10; violent day (range >15%): require three signals. 5) Retry 3x with backoff; data older than 10 min flags DATA BLIND and pages loudly, never silently skips.",
     "marks": (5, 4, 5, 5, 4)},
    {"line": "Every day 06:00 UTC, hourly re-checks: 1) Fetch Pyth SOL price, Jupiter quotes, Helius transfers over $100k, Birdeye new pairs, DefiLlama TVL, LunarCrush mentions. 2) Score 0-100: price vs 7d range 30, volume spike 25, whale net flow 20, TVL 15, social 10. 3) Telegram alert >=70, review >=85 with 2+ signals; dedupe token+signal 6h; one digest 20:00 UTC. 4) Sunday: digest only unless >=90. 5) Helius 429: back off 60s, retry 3x; missing feed marks STALE and alerts loudly.",
     "marks": (5, 4, 4, 4, 4)},
    {"line": "06:00 UTC loop: 1) Snapshot Pyth SOL/USD, Birdeye market caps, Helius program logs, DefiLlama TVL, Dexscreener trending. 2) Flag: price moves >5% in 1h, volume >2.5x 30d median, whale transfer >$250k, TVL shift >5%, new pair liquidity >$50k. 3) Two flags = Telegram alert; three = desk review with Jupiter quote attached; same token+flag suppressed 4h; digest 18:00 UTC. 4) Volatile day (SOL range >12%): flags need one extra confirmation. 5) Any feed stale >10 min: mark BLIND, retry 3x, alert the gap.",
     "marks": (5, 4, 4, 5, 3)},
    {"line": "Daily 06:00 UTC, intraday every 15 min: 1) Ingest Pyth, Birdeye, Helius webhooks, DefiLlama, LunarCrush into Postgres. 2) A rules engine scores 0-100: momentum 25, volume 25, whale flow 20, TVL 15, sentiment 15; GPT-5 reads top-5 movers' news and vetoes hype-only spikes. 3) Score >=75 alerts Telegram, >=85 pages Discord #alerts; dedupe key token+signal+day, 4h cooldown, digest 18:00 UTC. 4) Quiet Sunday: only >=85 alerts. 5) Rate-limit budgets per source, retry 3x, stale data pages DATA BLIND.",
     "marks": (5, 5, 4, 5, 4)},
    {"line": "06:00 UTC: 1) Pull Pyth SOL/USD, Helius token transfers, Birdeye prices, DefiLlama TVL, LunarCrush sentiment, Solscan validator health. 2) Compute z-scores vs 30d baselines for price, volume, whale flow, TVL, mentions; composite 0-100. 3) Alert Telegram when composite >=75 and any z-score >2; act when >=85 and two z-scores >2; suppress repeats 4h, digest 18:00 UTC. 4) High-volatility days widen z thresholds to 3; quiet days lower alert bar to 70. 5) Retry 3x, cache last good snapshot, stale feed triggers loud DATA GAP alert.",
     "marks": (4, 4, 4, 4, 4)},
    {"line": "Each day 06:00 UTC: 1) Collect Pyth prices, Birdeye volumes, Helius whale moves, DefiLlama TVL, LunarCrush social. 2) Rank tokens by 0-100 score (momentum 30, volume 25, whale 20, TVL 15, social 10) and keep a watchlist of the top 20. 3) Telegram alert on score >=75 or a watchlist token moving >5%; act on >=85 with two signals; dedupe 4h per token+signal; digest 18:00 UTC. 4) Sunday: digest only. 5) Cost cap $2/day on API calls; 429 backoff 60s; stale data >10 min = loud BLIND alert.",
     "marks": (5, 4, 4, 4, 4)},
    {"line": "06:00 UTC daily loop, 15-min checks: 1) Pyth SOL/USD, Jupiter route quotes, Helius transfers, Birdeye new listings, DefiLlama TVL, LunarCrush sentiment feed Postgres. 2) Score 0-100: momentum 30, volume 25, whale 20, TVL 15, sentiment 10. 3) Telegram >=75, Discord page >=85 with two signals; one alert per token+signal per 4h; digest 18:00 UTC. 4) Quiet day: +10 thresholds; violent day: three signals required. 5) Retry 3x, stale >10 min = DATA BLIND, cost-capped, fails loud.",
     "marks": (5, 4, 4, 4, 3)},
    {"line": "Daily 06:00 UTC: 1) Snapshot Pyth, Birdeye, Helius, DefiLlama, LunarCrush. 2) Score 0-100 with weights momentum 30, volume 25, whale flow 20, TVL 15, sentiment 10; LLM summarizes top movers. 3) Alert Telegram >=75, act >=85 with 2 signals; suppress duplicates 4h; digest 18:00 UTC. 4) Weekend: digest only unless >=90. 5) Backoff on 429, retry 3x, stale data alerts loudly.",
     "marks": (4, 3, 4, 4, 3)},
    {"line": "06:00 UTC: 1) Ingest Pyth SOL/USD, Birdeye token data, Helius webhooks, DefiLlama TVL, Dexscreener pairs, LunarCrush sentiment. 2) Score each token 0-100: momentum 30, volume vs 30d median 25, whale flow 20, TVL delta 15, sentiment 10; LLM vetoes pure-hype moves. 3) Telegram alert >=75, desk review >=85 with two signals; dedupe 4h, digest 18:00 UTC. 4) Quiet days raise bars +10; violent days (range >15%) demand three signals. 5) Retry 3x, stale >10 min pages DATA BLIND, cost cap $2/day.",
     "marks": (5, 5, 4, 4, 4)},
    {"line": "Every morning 06:00 UTC: 1) Pull Pyth SOL price, Birdeye prices and volumes, Helius whale transfers, DefiLlama TVL, LunarCrush mentions. 2) Compute a 0-100 score per token: momentum 30, volume spike 25, whale flow 20, TVL change 15, sentiment 10. 3) Telegram alert at >=75, action at >=85 with two agreeing signals; one alert per token+signal per 4h; digest 18:00 UTC. 4) Quiet Sundays: digest only; violent days: require three signals. 5) Retry 3x with backoff; stale data >10 min flags DATA BLIND loudly.",
     "marks": (5, 4, 4, 4, 3)},
    {"line": "06:00 UTC, then every hour: 1) Fetch Pyth SOL/USD, Jupiter quotes, Helius transfers >$100k, Birdeye new pairs, DefiLlama TVL, LunarCrush sentiment. 2) Score tokens 0-100 (momentum 30, volume 25, whale 20, TVL 15, social 10); LLM checks top-5 movers for real news vs hype. 3) Telegram >=75, Discord page >=85 with 2+ signals; dedupe token+signal 4h; digest 18:00 UTC. 4) Sunday digest-only unless >=90; violent day needs 3 signals. 5) 429 backoff 60s, retry 3x, stale feed = loud STALE alert, cost cap.",
     "marks": (5, 5, 4, 5, 5)},
    {"line": "06:00 UTC daily: 1) Ingest Pyth, Birdeye, Helius, DefiLlama, LunarCrush into Postgres; GPT-5 reads overnight news. 2) Score 0-100: momentum 30, volume 25, whale flow 20, TVL 15, sentiment 10. 3) Telegram alert >=75, act >=85 with two signals; suppress repeats 4h; digest 18:00 UTC. 4) Quiet day +10; violent day (range >15%) three signals. 5) Retry 3x, stale >10 min DATA BLIND pages, cost cap $2/day.",
     "marks": (5, 4, 4, 4, 3)},
]


def tally(marks):
    return sum(weight * mark for weight, mark in zip(IMPORTANCE, marks))


def eligible(line):
    return (
        line == line.strip()
        and 1 <= len(line) <= LIMIT
        and "\n" not in line
        and "\r" not in line
    )


def front_runner(rows):
    leader = None
    leader_total = -1
    second_total = -1
    for row in rows:
        total = tally(row["marks"]) if eligible(row["line"]) else -1
        if total > leader_total:
            second_total = leader_total
            leader_total = total
            leader = row["line"]
        elif total > second_total:
            second_total = total
    return leader, leader_total, second_total


def polish(line):
    # Second pass, real revision of the winning draft. Weaknesses of the
    # draft: "LLM" names no model, so criterion 2 (sources, models and
    # tools by name) is weaker than it should be; no store is named, so
    # the pipeline has nowhere to keep its snapshots; and the >=85 page
    # says nothing about what the desk gets, so "what happens afterwards"
    # is thin. Fix: name GPT-5 as the news checker, land every feed in
    # Postgres, and attach the Jupiter quote to the page so the desk can
    # act on it without a second lookup.
    line = line.replace("LLM checks top-5 movers", "GPT-5 checks top-5 movers", 1)
    line = line.replace(
        "LunarCrush sentiment.",
        "LunarCrush sentiment into Postgres.",
        1,
    )
    return line.replace(
        "Discord page >=85 with 2+ signals;",
        "Discord page >=85 with 2+ signals and Jupiter quote attached;",
        1,
    )


def run_entry():
    if "--list" in argv:
        for row in CANDIDATES:
            mark = "ok" if eligible(row["line"]) else "over the gate"
            print(f"{tally(row['marks']):3d}  {len(row['line']):3d}  {row['line']}  {mark}")
        return SUCCESS
    draft, points, runner_up = front_runner(CANDIDATES)
    if draft is None:
        stderr.write("no eligible line\n")
        return PROBLEM
    if points <= runner_up:
        stderr.write("pick is not decisive\n")
        return PROBLEM
    entry = polish(draft)
    if entry == draft:
        # A polish that changes nothing is not a second pass: fail loudly
        # rather than ship the unrevised draft as if it had been revised.
        stderr.write("polish made no change\n")
        return PROBLEM
    if not eligible(entry):
        stderr.write("polished line fails the gate\n")
        return PROBLEM
    _os.makedirs("/output", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write(entry)
    with open(OUT, "rb") as handle:
        saved = handle.read()
    if saved != entry.encode("utf-8"):
        stderr.write("written bytes differ from the entry\n")
        return PROBLEM
    stderr.write(f"picked from {len(CANDIDATES)} lines, score {points}, {len(entry)} chars\n")
    stderr.write(f"sha256: {sha256(entry.encode('utf-8')).hexdigest()}\n")
    stdout.write(entry + "\n")
    return SUCCESS


if __name__ == "__main__":
    raise SystemExit(run_entry())
