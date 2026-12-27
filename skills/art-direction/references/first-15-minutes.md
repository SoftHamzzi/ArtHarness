# The first 15 minutes with a new person

The aim is to know what they like well enough to make it stronger. Speak their language. Ask only what someone without design training can answer: by pointing, choosing or telling. Never ask "what roughness" or "which style".

1. **Pictures (5 min).** Ask for five pictures they would be proud to have made and three they would never want. Any game, film, toy or room. Save them in `art-profile/pictures/`. For each one ask: "What must stay if everything else changes?" or "What bothers you?" Record at once, in their exact words:
   `taste.py like art-profile/pictures/1.png "the fat round corners" --reads edge=2 detail=-1`
   `--reads` is your guess of what the picture shows. It stays a guess until their answers confirm it.
   **Pictures without a reason?** Do not guess the reason. Record each with `""` and its `--maker`, then write down the competing readings of what they share, at most seven, each with what would be lost: `taste.py thread "round shapes, one strong colour" --without "Every colour is equally strong." --seen-in art-profile/pictures/1.png art-profile/pictures/4.png`. `taste.py ask` then finds the few questions that separate them.
2. **Pairs (6 min).** Run `taste.py pair` six times. Each shows the same lamp twice with one thing changed. Ask only the printed question, wait, record, then tell them the one small idea it prints. "Both" and "neither" are good answers.
3. **Words (3 min).** Take every unusual word they used ("cheap", "no soul", "tasty"). Run `taste.py say "<word>"` and ask. Do not skip the words that seem obvious to you.
4. **Read it back (1 min).** Run `taste.py show` and say it in one sentence per line. Ask: "What did I get wrong?" Record corrections with `taste.py mean`.

**Rules you find in the project** that nobody can quote from the person go in with `taste.py infer`. They guide nothing, and any picture or word of the person suspends them.

**Likes, saves and shares** on a post say how the public reacted, not what the person likes and not what is well made. Record them with `art.py reaction`, with the kind of post and anything it asked for in return.

Other people's pictures are for looking at only: do not copy parts, ship them, or give them to an image generator unless the person says so.

Then fill the facts in `art-profile/profile.toml`: camera and distance, engine, hard limits, who decides. Leave unknown lines empty.

Start real work now; the rest is learned on the way. Every later choice is recorded the same way. When `taste.py show` lists something as "went both ways", ask what it depends on.
