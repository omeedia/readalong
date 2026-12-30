# Changelog

What changed for people using ReadAlong, newest first. Versions follow [semantic versioning](https://semver.org): the minor number goes up for new features or noticeable changes, the patch number for fixes only. The version shows at the bottom of the **Aa** menu. "Converter" changes reach a Mac through auto-update (within about 5 minutes) or by rerunning the install command. "App" changes arrive the next time the app is opened.

## 0.16.0 - 2026-12-30

### Changed
- **Flatter Home Screen icon, made to follow your icon style (app).** The icon is now a white book on one flat green, with no shading. iOS makes its own dark, clear and tinted versions of an icon, and a flat background should help it do that cleanly. It replaces the separate light and dark icons. To get it, remove ReadAlong from your Home Screen and add it again from Safari; you'll sign in and download books again, and your place and highlights sync back.

## 0.15.1 - 2026-12-30

### Fixed
- **The previous Home Screen icons are back (app).** The 0.15.0 icon was meant to follow your iPhone's icon style, but on a real iPhone it showed as a green book on a black tile. You get the green icon if you add ReadAlong in Light Mode and the dark one if you add it in Dark Mode, and it stays that way. If you added the app with the 0.15.0 icon, remove it and add it again from Safari; you'll sign in and download books again, and your place and highlights sync back.

## 0.15.0 - 2026-12-30

### Changed
- **Home Screen icon that follows your icon style (app).** The iPhone icon is now a green book with no background of its own, so iOS can put it on a white tile in Light, a dark one in Dark, and glass in Clear and Tinted. It replaces the separate light and dark icons, which stayed as they were when you added the app. This relies on recent iOS behaviour that Apple hasn't documented (reported on iOS 27.2); older versions show the book on black. An app you've already added keeps its old icon until you remove it and add ReadAlong again from Safari. The new copy has its own storage: sign in once and your place and highlights sync back, but downloaded books need downloading again.

## 0.14.0 - 2026-12-13

### Changed
- **Your place only moves when you mean it to (app).** Playing, pausing, tapping a sentence, stopping Scroll, or jumping to a chapter or highlight sets your place. Scrolling around to look back at something no longer moves it, so closing the app after browsing brings you back to where you were reading.
- **Another device's place is offered, not forced (app).** If you read further on another device, the book opens where you left it on this one and asks: "Newer place from another device · chapter · when", with **Jump** or **Stay**. Choosing Stay keeps this spot for every device.
- **Undo after a jump (app).** Jumping to a chapter, a highlight or another device's place shows **Undo** for a few seconds.

### Fixed
- **Places survive book updates and clock differences (app).** Your place is remembered by its sentence, so it still lands correctly after a book is updated with pictures or a new layout. Devices no longer compare clocks to decide which place is newest, so a device with the wrong time can't overwrite your place. Places saved before this version carry over.

## 0.13.2 - 2026-12-08

### Added
- **Tips (app).** The Aa menu ends with a short Tips list: Scroll gestures, how to highlight, and press-and-hold in the library. A one-time tip also appears the first time you switch to Scroll, and the first time Up next has more than one book. Each shows once per device.

## 0.13.1 - 2026-12-08

### Changed
- **Tap a sentence to mark your place in Scroll mode (app),** like when reading on your own. Tapping while the page is moving stops it and marks the sentence you tapped in yellow. Tapping while it's stopped moves the yellow marker there. Play resumes from your place. The moving page still has no highlight; the yellow only shows once it stops.

## 0.13.0 - 2026-12-08

### Changed
- **Scroll mode, like a teleprompter (app).** A **Listen | Scroll** switch sits on the player. In Scroll, play starts the page moving up at a steady words-per-minute pace (250 to start; the speed button cycles 150-500 wpm), with no sound and no moving highlight. Tap the page to pause or resume. Put a finger on it to hold it, drag to adjust, and it carries on from there when you let go. The back and forward buttons move a few lines, and the player shows time left at your pace. Your place keeps saving as you go, and switching to Listen picks up the audio at the line you're reading. This replaces the Silent option in the Aa menu.

## 0.12.1 - 2026-12-08

### Changed
- **Silent reading scrolls smoothly, without the moving highlight (app).** In Silent (auto-scroll), the page now glides steadily instead of jumping sentence by sentence, and the current sentence isn't highlighted. Your own highlights still show.

## 0.12.0 - 2026-12-08

### Added
- **Silent reading with auto-scroll (app).** **Aa › Reading › Silent (auto-scroll)** plays the book with the sound off: the current sentence stays highlighted and the page moves along by itself. It has its own speed (starting at 1.5×, up to 3×) on the usual speed button, so switching back to Listen keeps your listening speed. The screen stays awake while it's going, and the player shows "Silent" so you know why there's no sound.

## 0.11.4 - 2026-12-06

### Fixed
- **The library can't slide sideways any more (app).** On some iPhones the whole library could be dragged sideways, cutting off its left edge. The page now only scrolls up and down (the shelves still scroll sideways), and if it ever opens shifted, it snaps back.

## 0.11.3 - 2026-12-06

### Fixed
- **The app resets itself when it opens zoomed in (app).** If iOS opens the app zoomed in or leaves it zoomed after a rotation or fold, it snaps back to normal size. You can still pinch to zoom on purpose (0.11.1 blocked that, which made a stuck zoom impossible to undo).
- **Books that failed on a converter bug retry themselves (converter).** After the converter updates, your Mac moves books that failed because of a bug, not a bad file, back to the Inbox once. They reuse their already-made audio, so these retries are quick.

## 0.11.2 - 2026-12-06

### Fixed
- **Conversions no longer fail at "Packaging" (converter).** The 0.11.0 heat and stuck warnings had a bug that made every conversion fail as it finished. Fixed, and the converter now has a quick dry-run test that has to pass before changes go out.

## 0.11.1 - 2026-12-06

### Fixed
- **No accidental zooming (app).** Double-tapping, or rotating and folding the Duo, could leave the library zoomed in and shifted to one side. The app no longer zooms on double-tap or on its own. Use **Aa › Text size** to make the reading text bigger.

## 0.11.0 - 2026-12-06

### Added
- **Warnings when your Mac is hot, asleep or stuck (app + converter).** While converting, your Mac now checks in at least once a minute, including during packaging (shown as "Packaging · almost done"). The converting book's label turns orange with a short note when:
  - "No word from Mac for 12 min · asleep?": it hasn't checked in for 10 minutes, so it's probably asleep or offline.
  - "No progress for 35 min · stuck?": it's checking in but hasn't moved in 30 minutes. Restarting the converter fixes that.
  - "Mac is hot, going slower": macOS is slowing the processor for heat (the fanless MacBook Air does this under long conversions).

## 0.10.5 - 2026-12-06

### Fixed
- **Converter fixes apply between books (converter).** Your Mac used to check for converter updates only when it started working through the Inbox, so a long queue could run on old code for hours. It now checks after every book and restarts on the new code before starting the next one.

## 0.10.4 - 2026-12-06

### Fixed
- **Smoother rotating and unfolding (app).** While the screen changes size, the text fades out for a moment and comes back already at your sentence, instead of visibly jumping around as it reflows. Scrolling caused by the reflow no longer moves your "play from here" spot or saves a wrong place, and while listening the page doesn't try to glide to the next sentence mid-rotation.

## 0.10.3 - 2026-12-06

### Fixed
- **Player stays at the bottom after unfolding or rotating (app).** On the Duo, the player bar and the selection bar could get stuck halfway up the screen after the screen changed size. They now follow the actual visible screen.

## 0.10.2 - 2026-12-06

### Fixed
- **Books with captions but no pictures convert again (converter).** A book like *V.* that has picture captions but no images failed right at the end of converting. Fixed.

### Added
- **Try again on failed books (app).** A failed book's card has a **Try again** button that puts it back at the front of the queue. Your Mac reuses the audio it already made, so a retry is quick when the failure came at the end. Bug-type failures now say so in plain words instead of showing the raw error.

## 0.10.1 - 2026-12-05

### Fixed
- **Selection bar fits narrow screens (app).** On small screens such as the Duo's outer screen, the bar shows just Highlight, Share and Cancel instead of running off both edges.

## 0.10.0 - 2026-12-05

### Added
- **Share passages and highlights (app).** Select sentences and tap **Share**, or in a book's highlights tap the share icon on one highlight, or **Share all**. It opens your phone's share sheet (Messages, Mail, Notes and so on) with the quote, its chapter, and the book's title and author.

### Changed
- **The press-and-hold menu opens while you're still holding (app),** like iOS. Start moving your finger and it closes and the cover drags instead.

## 0.9.2 - 2026-12-05

### Changed
- **Up next is one list (app + converter).** Waiting books can be dragged in among books you can already read. Put one first and it also converts next, and once it's converted it keeps the spot you gave it. **Read next** in the press-and-hold menu works on waiting books too. Unplaced waiting books still sit at the end.

## 0.9.1 - 2026-12-05

### Changed
- **Press-and-hold menu looks like iOS (app).** The cover lifts, the page dims and blurs, and the options float next to the cover with icons, instead of a sheet sliding up from the bottom. Tap anywhere else to close it.

## 0.9.0 - 2026-12-05

### Added
- **Drag to reorder Up next (app).** Press and hold a cover until it lifts, then drag it along the shelf. Dragging a book you can read sets your reading order, which syncs across devices. Dragging a waiting book sets the order your Mac converts in. Hold and let go without moving to get the menu (Read next, Convert this next, Remove download) as before.

## 0.8.1 - 2026-12-05

### Changed
- **Covers for books still converting (app).** Books waiting or converting show their real cover, read straight from the EPUB in your Drive Inbox, instead of a plain title card.
- **Books on their way sit at the end of Up next (app),** after the books you can already read.

## 0.8.0 - 2026-12-05

### Added
- **Choose what you read next (app).** Press and hold a cover in Up next (or right-click on a computer) and tap **Read next** to move it to the front. It stays there until you start it or take it off the front, and the order syncs across your devices.
- **Choose what converts next (app + converter).** Press and hold a waiting book and tap **Convert this next**. Your Mac now re-checks the order after each book, so the change applies as soon as the current book finishes.
- **Remove download** is also in the press-and-hold menu.

### Changed
- **"Also reading" replaces the In progress shelf (app).** Under the Continue card, your other books in progress are compact rows with progress and time left, instead of a second row of covers repeating the first.

## 0.7.0 - 2026-12-05

### Changed
- **Books on their way show on the Up next shelf (app).** The book being converted and any waiting in the Inbox appear as faded covers at the front of **Up next**, labelled "Converting 43% · 1 h left", "Waiting · 2nd in line" or "Waiting for your Mac". They turn into normal books when ready. This replaces the converting card at the top of the library. Failed conversions still get their own card.

## 0.6.4 - 2026-12-05

### Fixed
- **Library and covers appear at once (app).** The library shows straight away from what the app already knows, instead of waiting for Drive and the converter status. Covers appear immediately: saved covers are reused instead of reloaded on every refresh, and a new book shows Drive's preview picture while its full cover downloads in the background.

## 0.6.3 - 2026-12-05

### Fixed
- **Readable names in the queue (app + converter).** The status card shows the book's real title from inside the EPUB instead of the download's file name, and waiting books are named without the "Author - … (2009, Publisher) - libgen.li" clutter.
- **Shorter titles on the library (app).** Covers and the Continue card leave out long subtitles ("Cribsheet" instead of "Cribsheet: A Data-Driven Guide to Better, More Relaxed Parenting…"). The full title still shows inside the book.
- **No wild time estimates at the start of a conversion (app).** The first few percent show "Estimating time left…" until the estimate settles.

## 0.6.2 - 2026-12-05

### Changed
- **Removed the explanation at the bottom of the library (app).** The Waiting card, the on-device tick and the empty-library message now cover it.

## 0.6.1 - 2026-12-05

### Changed
- **New books show up right away (app).** The app now looks at the Drive Inbox itself, so an EPUB you add appears as "Waiting: *Title*" straight away instead of after your Mac's next 5-minute check. While a book converts, the card shows what's next.
- **Failed conversions stay visible (app).** A book that couldn't be converted gets its own card with a short reason (for example a copy-protected or damaged file) until you dismiss it, instead of disappearing from the queue.

## 0.6.0 - 2026-12-05

### Changed
- **New library home (app).** A **Continue** card at the top picks up your current book, with a play button that starts listening in one tap. Below it, shelves fill themselves: **In progress**, **Up next** (added but not started), **Magazines** and **Finished**, each scrolling sideways with a **See all** link. A small tick on a cover means the book is on this device.
- **All books (app).** A grid of every book with search (title or author), filters (In progress, Not started, Finished, Magazines, On this device) and sorting (recently read, recently added, title, author, length). The grid adds columns on wider screens such as an unfolded Duo. To remove a download, open **On this device** and tap ✕ on the cover.
- **Search and Add buttons** sit at the top of the library, replacing the big Add an EPUB button.

## 0.5.2 - 2026-12-05

### Fixed
- **Downloads no longer interrupt your reading (app).** If you open another book while one is downloading, the download finishes quietly with a "downloaded" notice instead of switching you to it.
- **Switching books keeps each book's place (app).** Opening a book while another was open could save the first book's time as the new book's place, so it opened at a random spot. Each book now opens where you left it.

## 0.5.1 - 2026-12-05

### Fixed
- **Live progress bars (app + converter).** A book's download bar keeps moving even if the library refreshes mid-download. The conversion card now moves smoothly with a live time-left countdown: the Mac reports progress about every 15 seconds instead of once per chapter (which could be 10 minutes or more), and the app checks every 10 seconds while a book is converting.

## 0.5.0 - 2026-12-05

### Added
- **Dark Home Screen icon (app).** If your iPhone is in Dark Mode when you add ReadAlong to the Home Screen, you get a dark version of the icon that matches iOS's dark app icons. iOS keeps whichever icon it got when you added the app, so switch appearance first if you want the other one.

## 0.4.1 - 2026-12-05

### Fixed
- **Offline use (app).** A mistake in the 0.4.0 updates left the app's offline helper empty, so the app needed a connection to open. It opens offline again. Downloaded books were never affected.

## 0.4.0 - 2026-12-05

### Changed
- **New Home Screen icon (app).** A simpler open-book icon with one bold highlight and a soft glass-style gradient, designed to stay clear in iOS 26's Liquid Glass Dark, Tinted and Clear icon styles. iOS keeps the icon from when you added the app, so to get the new one, add ReadAlong to your Home Screen again from Safari. A new Home Screen copy has its own storage: sign in once and your place and highlights sync back, but downloaded books need downloading again. The source is in `design/icon.svg`.

### Fixed
- **"Play from here" picks the sentence you're actually reading (app).** When you scroll on your own, the starting point is now the first sentence that begins a little below the top bar, instead of the line half-hidden under it. That's also where the app keeps the spoken sentence while listening, so your place lands where your eyes are. The underline marking that sentence now appears only after 30 seconds without scrolling, so it stays out of the way while you read; Play still starts from there right away.
- **Rotating, folding or resizing keeps your place (app).** Turning the device, opening or closing a foldable, or resizing the window no longer jumps to a random spot. If you haven't scrolled away, it stays on the spoken sentence; otherwise it keeps the sentence you were reading in the same spot on screen. It holds that place through the whole rotation, since iOS moves the page again after the animation finishes.
- **App version (app).** The version (for example 0.4.0) shows at the bottom of the **Aa** menu, so you can check a device has the latest update.

## 0.3.0 - 2026-12-04

### Fixed
- **Reading position across devices (app).** Your place no longer gets overwritten by an older position from another device. A device now merges with the latest synced positions before saving, doesn't re-save a spot just because you closed or switched away from the app, and jumps to your newer place when you come back to a book you left open (you'll see "Moved to where you left off").

### Added
- **Original layout view (app + converter).** You can now read the publisher's own pages, with their typography, drop caps, image placement and styles, while the voice reads along: the current sentence is highlighted in place, and tapping a sentence jumps the audio there. Switch views under **Aa › Layout**. Magazines open in Original by default, and night mode darkens the pages while keeping photos in true color.
- **Inline images (app + converter).** Pictures appear where they belong in the text, and you can tap one to see it full screen. Photo credits are shown under the picture but not read aloud.
- **Magazine handling (converter).** Pull quotes are shown but not read twice. Sidebars are read at the end of their article under a "Sidebar" label. Labeled ads and masthead pages are skipped. Article titles come from each page's headline.
- **Upgrades for books you already converted (converter).** Older books get pictures and the Original layout added automatically, with no audio regenerated. The app shows "Pictures added · tap to update", and your place and highlights carry over.
- **Auto-update (converter).** The Mac checks the repo for a newer converter each run and installs it if it passes a basic check. To turn it off, add `"auto_update": false` to `~/ReadAlong/config.json`.

## 0.2.0 - 2026-12-03

### Added
- **Highlights (app).** Press and hold a sentence, tap more sentences to extend the selection, then save it. You can also highlight the sentence being read while listening. Highlights appear in a per-book list with jump-to, remove and Copy all, and sync across devices through Drive.
- **Book covers (app + converter).** Covers show in the library before a book is downloaded. When an EPUB has no usable cover, the app looks one up on Open Library (only the title and author are sent).
- **Sharing (repo).** One settings file per copy (`config.js`), a choice of Drive access level for personal Gmail accounts, a setup guide (`SETUP.md`) that Claude can follow, and an MIT license.

### Changed
- **Converter about 3× faster.** It now runs at normal priority, so macOS uses the Mac's faster cores.
- **Cleaner titles (app).** Messy download filenames display as the book's title, and "Author, First" names display as "First Author".
- **Less clutter read aloud (converter).** Pages like "Also by", "Praise for" and "About the Author" are no longer read.
- **App updates arrive on the next open** instead of after the browser's cache expires.

### Fixed
- **Installer:** no longer fails with "Bootstrap failed: 5" when the converter is busy.
- **Chapter list:** times line up when chapter names are long.

## 2026-12-02

### Added
- **First release.** A read-along web app (GitHub Pages) with sentence highlighting, speed control, a sleep timer, lock-screen controls and offline playback. Reading position syncs through Google Drive. A Mac converter turns DRM-free EPUBs dropped into `ReadAlong/Inbox` into read-along books using the open-source Kokoro voice.

### Changed
- **Kept out of search engines.** The app asks search engines not to list it.
- **"Open file" button removed.** All books now come through Drive.

## 0.1.0 - 2026-12-02

### Added
- **First version.** The reader app (read and listen with sentence-by-sentence highlighting, offline books, synced reading position) and the Mac converter that turns EPUBs dropped in the Drive Inbox into audio books.
