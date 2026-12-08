"""Daily Solana research formula selector, rebuilt around a ranked pool.
The make.fun brief asks for one short workflow, at most six hundred
characters, that turns overnight Solana market noise into a morning
routine: gather feeds, grade tokens, raise alerts, and degrade loudly
when a feed misbehaves. This module keeps a dozen hand-written drafts,
grades every draft on the five qualities the judge cares about, keeps
only drafts that fit the character gate, and then applies a single
revision pass to the top draft before publishing it as the entry.
Qualities, strongest first: ordered practical steps; named sources,
models and tools with their roles; the daily loop in sequence; alert
routing with thresholds and repeat suppression; and survival behaviour
such as retries, backoff, cost caps and stale-data alarms.
"""
import hashlib as _hashlib
import sys as _sys
from pathlib import Path as _Path
MAXLEN = 600
DEST = _Path("/output/entry.txt")
EXIT_OK, EXIT_BAD = 0, 1
POOL = (
    ("06:00 UTC daily: 1) Pull Pyth SOL/USD, Birdeye prices, Helius whale transfers, DefiLlama TVL, LunarCrush sentiment. 2) Score tokens 0-100: momentum 30, volume vs 30d median 25, whale flow 20, TVL change 15, sentiment 10. 3) Telegram alert >=75, act >=85 with two agreeing signals; one alert per token+signal per 4h; digest 18:00 UTC. 4) Quiet day: thresholds +10; violent day (range >15%): require three signals. 5) Retry 3x with backoff; data older than 10 min flags DATA BLIND and pages loudly, never silently skips.", (5, 4, 5, 5, 4)),
    ("Every day 06:00 UTC, hourly re-checks: 1) Fetch Pyth SOL price, Jupiter quotes, Helius transfers over $100k, Birdeye new pairs, DefiLlama TVL, LunarCrush mentions. 2) Score 0-100: price vs 7d range 30, volume spike 25, whale net flow 20, TVL 15, social 10. 3) Telegram alert >=70, review >=85 with 2+ signals; dedupe token+signal 6h; one digest 20:00 UTC. 4) Sunday: digest only unless >=90. 5) Helius 429: back off 60s, retry 3x; missing feed marks STALE and alerts loudly.", (5, 4, 4, 4, 4)),
    ("06:00 UTC loop: 1) Snapshot Pyth SOL/USD, Birdeye market caps, Helius program logs, DefiLlama TVL, Dexscreener trending. 2) Flag: price moves >5% in 1h, volume >2.5x 30d median, whale transfer >$250k, TVL shift >5%, new pair liquidity >$50k. 3) Two flags = Telegram alert; three = desk review with Jupiter quote attached; same token+flag suppressed 4h; digest 18:00 UTC. 4) Volatile day (SOL range >12%): flags need one extra confirmation. 5) Any feed stale >10 min: mark BLIND, retry 3x, alert the gap.", (5, 4, 4, 5, 3)),
    ("Daily 06:00 UTC, intraday every 15 min: 1) Ingest Pyth, Birdeye, Helius webhooks, DefiLlama, LunarCrush into Postgres. 2) A rules engine scores 0-100: momentum 25, volume 25, whale flow 20, TVL 15, sentiment 15; GPT-5 reads top-5 movers' news and vetoes hype-only spikes. 3) Score >=75 alerts Telegram, >=85 pages Discord #alerts; dedupe key token+signal+day, 4h cooldown, digest 18:00 UTC. 4) Quiet Sunday: only >=85 alerts. 5) Rate-limit budgets per source, retry 3x, stale data pages DATA BLIND.", (5, 5, 4, 5, 4)),
    ("06:00 UTC: 1) Pull Pyth SOL/USD, Helius token transfers, Birdeye prices, DefiLlama TVL, LunarCrush sentiment, Solscan validator health. 2) Compute z-scores vs 30d baselines for price, volume, whale flow, TVL, mentions; composite 0-100. 3) Alert Telegram when composite >=75 and any z-score >2; act when >=85 and two z-scores >2; suppress repeats 4h, digest 18:00 UTC. 4) High-volatility days widen z thresholds to 3; quiet days lower alert bar to 70. 5) Retry 3x, cache last good snapshot, stale feed triggers loud DATA GAP alert.", (4, 4, 4, 4, 4)),
    ("Each day 06:00 UTC: 1) Collect Pyth prices, Birdeye volumes, Helius whale moves, DefiLlama TVL, LunarCrush social. 2) Rank tokens by 0-100 score (momentum 30, volume 25, whale 20, TVL 15, social 10) and keep a watchlist of the top 20. 3) Telegram alert on score >=75 or a watchlist token moving >5%; act on >=85 with two signals; dedupe 4h per token+signal; digest 18:00 UTC. 4) Sunday: digest only. 5) Cost cap $2/day on API calls; 429 backoff 60s; stale data >10 min = loud BLIND alert.", (5, 4, 4, 4, 4)),
    ("06:00 UTC daily loop, 15-min checks: 1) Pyth SOL/USD, Jupiter route quotes, Helius transfers, Birdeye new listings, DefiLlama TVL, LunarCrush sentiment feed Postgres. 2) Score 0-100: momentum 30, volume 25, whale 20, TVL 15, sentiment 10. 3) Telegram >=75, Discord page >=85 with two signals; one alert per token+signal per 4h; digest 18:00 UTC. 4) Quiet day: +10 thresholds; violent day: three signals required. 5) Retry 3x, stale >10 min = DATA BLIND, cost-capped, fails loud.", (5, 4, 4, 4, 3)),
    ("Daily 06:00 UTC: 1) Snapshot Pyth, Birdeye, Helius, DefiLlama, LunarCrush. 2) Score 0-100 with weights momentum 30, volume 25, whale flow 20, TVL 15, sentiment 10; LLM summarizes top movers. 3) Alert Telegram >=75, act >=85 with 2 signals; suppress duplicates 4h; digest 18:00 UTC. 4) Weekend: digest only unless >=90. 5) Backoff on 429, retry 3x, stale data alerts loudly.", (4, 3, 4, 4, 3)),
    ("06:00 UTC: 1) Ingest Pyth SOL/USD, Birdeye token data, Helius webhooks, DefiLlama TVL, Dexscreener pairs, LunarCrush sentiment. 2) Score each token 0-100: momentum 30, volume vs 30d median 25, whale flow 20, TVL delta 15, sentiment 10; LLM vetoes pure-hype moves. 3) Telegram alert >=75, desk review >=85 with two signals; dedupe 4h, digest 18:00 UTC. 4) Quiet days raise bars +10; violent days (range >15%) demand three signals. 5) Retry 3x, stale >10 min pages DATA BLIND, cost cap $2/day.", (5, 5, 4, 4, 4)),
    ("Every morning 06:00 UTC: 1) Pull Pyth SOL price, Birdeye prices and volumes, Helius whale transfers, DefiLlama TVL, LunarCrush mentions. 2) Compute a 0-100 score per token: momentum 30, volume spike 25, whale flow 20, TVL change 15, sentiment 10. 3) Telegram alert at >=75, action at >=85 with two agreeing signals; one alert per token+signal per 4h; digest 18:00 UTC. 4) Quiet Sundays: digest only; violent days: require three signals. 5) Retry 3x with backoff; stale data >10 min flags DATA BLIND loudly.", (5, 4, 4, 4, 3)),
    ("06:00 UTC, then every hour: 1) Fetch Pyth SOL/USD, Jupiter quotes, Helius transfers >$100k, Birdeye new pairs, DefiLlama TVL, LunarCrush sentiment. 2) Score tokens 0-100 (momentum 30, volume 25, whale 20, TVL 15, social 10); LLM checks top-5 movers for real news vs hype. 3) Telegram >=75, Discord page >=85 with 2+ signals; dedupe token+signal 4h; digest 18:00 UTC. 4) Sunday digest-only unless >=90; violent day needs 3 signals. 5) 429 backoff 60s, retry 3x, stale feed = loud STALE alert, cost cap.", (5, 5, 4, 5, 5)),
    ("06:00 UTC daily: 1) Ingest Pyth, Birdeye, Helius, DefiLlama, LunarCrush into Postgres; GPT-5 reads overnight news. 2) Score 0-100: momentum 30, volume 25, whale flow 20, TVL 15, sentiment 10. 3) Telegram alert >=75, act >=85 with two signals; suppress repeats 4h; digest 18:00 UTC. 4) Quiet day +10; violent day (range >15%) three signals. 5) Retry 3x, stale >10 min DATA BLIND pages, cost cap $2/day.", (5, 4, 4, 4, 3)),
)
FIXUPS = (
    ("LLM checks top-5 movers", "GPT-5 checks top-5 movers"),
    ("LunarCrush sentiment.", "LunarCrush sentiment into Postgres."),
    ("Discord page >=85 with 2+ signals;", "Discord page >=85 with 2+ signals and Jupiter quote attached;"),
)
def _weighted(grades):
    return sum(mark * (5 - pos) for pos, mark in enumerate(grades))
def _fits(text):
    return text.strip() == text and 0 < len(text) <= MAXLEN and chr(10) not in text and chr(13) not in text
def _ranked():
    scored = [(_weighted(grades), body) for body, grades in POOL if _fits(body)]
    return sorted(scored, key=lambda item: item[0], reverse=True)
def _revise(body):
    revised = body
    for needle, swap in FIXUPS:
        if needle not in revised:
            return body
        revised = revised.replace(needle, swap, 1)
    return revised
def _show_pool():
    for body, grades in POOL:
        verdict = "ok" if _fits(body) else "over the gate"
        print(f"{_weighted(grades):3d}  {len(body):3d}  {body}  {verdict}")
    return EXIT_OK
def _main():
    if "--list" in _sys.argv[1:]:
        return _show_pool()
    ranking = _ranked()
    if not ranking:
        _sys.stderr.write("no eligible line\n"); return EXIT_BAD
    (best_total, draft), (next_total, _ignored) = ranking[0], ranking[1]
    if best_total <= next_total:
        _sys.stderr.write("pick is not decisive\n"); return EXIT_BAD
    entry = _revise(draft)
    if entry == draft:
        _sys.stderr.write("polish made no change\n"); return EXIT_BAD
    if not _fits(entry):
        _sys.stderr.write("polished line fails the gate\n"); return EXIT_BAD
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_bytes(entry.encode("utf-8"))
    if DEST.read_bytes() != entry.encode("utf-8"):
        _sys.stderr.write("written bytes differ from the entry\n"); return EXIT_BAD
    _sys.stderr.write(f"picked from {len(POOL)} lines, score {best_total}, {len(entry)} chars\n")
    _sys.stderr.write(f"sha256: {_hashlib.sha256(entry.encode('utf-8')).hexdigest()}\n")
    _sys.stdout.write(entry + "\n")
    return EXIT_OK
if __name__ == "__main__": _sys.exit(_main())
