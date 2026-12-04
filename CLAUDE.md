# Notes for Claude working in this repo

- **Setting someone up with their own copy:** follow SETUP.md step by step. Only `config.js` and the install command differ between copies. Don't edit the app or converter code to make a fork work.
- **Secrets:** never commit OAuth client secrets, tokens or `config.json`. The Desktop client secret goes only in the install command on the user's Mac.
- **User actions:** the user does Google and GitHub sign-ins, consent screens and agreement checkboxes, or approves them explicitly.
- **Pull requests to the upstream repo:** leave out `config.js` and any personal details (emails, Drive IDs, usernames). Changes must work with `driveAccess: 'full'` and `'app-files'`.
- **Layout:** the app is a single `index.html` (no build step) plus `sw.js`. When app files change, bump the cache version `V` in `sw.js` so installed copies update. The converter is `mac/readalong.py` (EPUB → book file), `mac/worker.py` (Drive Inbox loop) and `mac/install.sh`.
- **Book format:** an uncompressed zip with `book.json` (chapters → paragraphs; a paragraph is a list of [sentence, start, end] in seconds, or a display-only `{img}`, `{quote}` or `{label}`), `audio.m4a`, `cover.jpg`, `img/*` and optional `orig/*`. The app reads it with byte-range access, so keep entries uncompressed.
- **Original layout:** `orig/chNNN.html` holds the publisher's page body with each spoken sentence wrapped in `<span class="rs" data-i="N">`, where N is the sentence's index across the book. Resources are referenced as `zip:orig/<path>`. Each chapter's `orig` entry lists its CSS. The app renders each chapter in a shadow root, so publisher CSS can't leak into the app.
- **Changelog:** add every change people would notice to `CHANGELOG.md` (newest first, under today's date, as Added/Changed/Fixed, and say whether it's in the app, the converter or both), in the same commit as the change. Write for people using ReadAlong, not in code terms.
