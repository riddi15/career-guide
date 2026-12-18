"""Print real MiniLM similarity scores so you can choose sensible thresholds (config.py -> thresholds).

    python calibrate.py                 # built-in phrases
    python calibrate.py "your phrase"   # your own phrases

For each phrase it lists the five closest skills and their cosine similarity. Look for: the score where a correct
single-skill phrase sits (semantic_direct), the gap to the runner-up (semantic_margin), and the score below which
results stop being related (semantic_suggest). Then put your values in ai_config.json.
"""
import sys
import config, core

PHRASES = sys.argv[1:] or ["Building websites using React", "creating interactive web pages", "neural nets", "container orchestration",
                           "analysing sales numbers", "writing firmware for sensors", "protecting servers from attackers", "cooking pasta"]
if not core.warmup():
    raise SystemExit(f"MiniLM not available: {core.semantic_status()['reason']}")
t = config.thresholds()
print(f"Current thresholds: direct {t['semantic_direct']} (margin {t['semantic_margin']}), suggest {t['semantic_suggest']}\n")
for p in PHRASES:
    c = core.semantic_candidates(p, 5)
    print(p)
    for s, v in c:
        tag = "DIRECT-eligible" if v >= t["semantic_direct"] else "suggested" if v >= t["semantic_suggest"] else ""
        print(f"   {v:.3f}  {s:<24}{tag}")
