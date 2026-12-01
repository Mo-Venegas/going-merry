# How This Was Built

Going Merry was built by its owner directing Claude in Claude Code, from November 2026, in short rounds: a screenshot, what felt
wrong, a change, screenshots at phone and desktop size, the owner's verdict. What that looked like in practice:

- **Taste written down, not guessed.** Every design verdict was quoted and dated, and a keep list stops later passes from
  "calming" away deliberate choices.
- **Tests that look.** A snapshot check renders every route against frozen data and compares screenshots; a links test drives
  the page with a real browser, mouse and touch.
- **Mistakes caught and kept.** One example: a layout script re-inserted its own sections in a loop (about 840 page changes a
  second), which made phones jump while scrolling. It was found from a phone screenshot, fixed, and a check for it was added.
- **Polite to other people's servers.** Requests go one at a time, and a busy answer (429 or 503) sets a cool-down for that
  site, honouring Retry-After.
