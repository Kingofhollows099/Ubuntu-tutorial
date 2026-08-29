# Bingo Solver

A camera-driven bingo assistant that scans and tracks many physical bingo
cards at once, assigns each one a short letter ID (A, B, C, ... AA, AB, ...),
and tells you the moment any of them wins as you type in the numbers being
called.

- **Multi-board scanning**: point the camera at a table of cards (several in
  one shot, or one at a time over several scans) and every card gets
  registered automatically, with duplicate re-scans recognized and skipped.
- **Up to 50+ boards** tracked simultaneously (configurable, no hard ceiling
  from the ID scheme — it extends to `AA`, `AB`, ... beyond `Z`).
- **Type the calls** ("B7", "N33", "O61", ...) as they're announced; every
  tracked board is checked and marked automatically.
- **Multiple win conditions**: any line (default), four corners, blackout,
  letter X, postage stamp — switch mid-game with `pattern <name>`.
- **Instant notification** (console banner + terminal bell + optional OS
  desktop notification) the moment a board bingos.
- **Real camera or simulated camera**: development and testing use a
  `SimulatedCamera` that procedurally generates valid bingo cards and feeds
  them through the exact same detection/OCR/tracking pipeline a real webcam
  would use — no physical camera or printed cards required to develop
  against. A `LiveCamera` backed by OpenCV's `VideoCapture` is a drop-in
  swap for actual hardware.

## How it works

```
camera frame (1+ physical cards in view)
        │
        ▼
BoardDetector      finds each card as a quadrilateral, perspective-warps it
(OpenCV)           flat, then locates the card's own printed grid lines to
                   crop past any header band/serial number above the numbers
        │
        ▼
GridReader + OCR   slices the grid into 25 cells, reads each cell's number,
(Tesseract)        validates it against its B/I/N/G/O column range
        │
        ▼
BoardTracker       fingerprints the card by its 24 numbers so re-scanning
                   the same physical card never creates a duplicate;
                   assigns a fresh letter ID to genuinely new cards
        │
        ▼
CallEngine         marks a called number across every tracked board and
                   checks each one against the active win pattern(s)
        │
        ▼
Notifier           announces a bingo (console + bell + desktop notification)
```

## Install

```bash
# System dependency for OCR:
sudo apt-get install -y tesseract-ocr

# Python dependencies:
pip install -e .
# or: pip install -r requirements.txt
```

## Usage

Run with a simulated camera (no hardware needed) to try it out:

```bash
python -m bingo_solver.cli --camera simulated --sim-boards 10 --sim-boards-per-frame 3
```

Run against a real webcam:

```bash
python -m bingo_solver.cli --camera live --camera-index 0
```

Then, in the shell:

```
bingo> scan                 # capture a frame, register/detect boards in view
bingo> scan                 # scan again to add more cards (e.g. move the camera)
bingo> boards                # list tracked boards and how many cells are marked
bingo> show A                 # print board A's grid with marks highlighted
bingo> call B7                 # mark B7 across every tracked board
bingo> call N33
bingo> closest 5             # boards nearest to winning under the active pattern
bingo> pattern four-corners  # switch win condition
bingo> history                 # numbers called so far
bingo> remove C                 # stop tracking a card that's been taken off the table
bingo> quit
```

The moment a call completes a board's win pattern, you'll see:

```
==================================================
  BINGO!  Board C completed Row 3
==================================================
```

### Non-interactive demo

`python -m bingo_solver.demo` runs the whole pipeline end-to-end against a
simulated camera (generate cards → scan several frames → call numbers →
report the first bingo) and prints the winning board, useful as a quick
smoke test.

### CLI options

| Flag | Default | Meaning |
|---|---|---|
| `--camera {live,simulated}` | `simulated` | Real webcam vs. synthetic dev/test feed |
| `--camera-index N` | `0` | OpenCV device index for `--camera live` |
| `--sim-boards N` | `6` | How many synthetic cards to generate |
| `--sim-boards-per-frame N` | `3` | Cards visible per simulated camera frame |
| `--seed N` | random | Seed for synthetic card generation |
| `--max-boards N` | `50` | Cap on simultaneously tracked boards |
| `--win-pattern NAME` | `any-line` | Starting win condition |
| `--sim-no-header` | off | Generate plain header-less synthetic cards instead of the default cards with a colored title band + serial number (matching real printed cards) |

## Project layout

```
bingo_solver/
  boards/     Board model, letter-ID allocator, multi-board tracker
  bingo/      win-pattern definitions, call engine
  vision/     card detection (OpenCV), grid slicing + OCR (Tesseract)
  camera/     LiveCamera (webcam) / SimulatedCamera (synthetic or file-based)
  notify/     bingo notifications
  synthetic.py   procedural bingo card generator, used by SimulatedCamera
  cli.py      interactive shell
  demo.py     scripted end-to-end smoke test
tests/        unit tests (fast, no camera/OCR needed) + an integration
              suite that exercises the real OpenCV + Tesseract pipeline
              against generated cards (auto-skipped if tesseract isn't
              installed)
```

## Testing

```bash
pip install pytest
pytest
```

Most tests are pure unit tests against fake camera/detector/OCR stand-ins.
`tests/test_pipeline_synthetic.py` runs the real detection + OCR pipeline
against procedurally generated card images (skipped automatically if the
`tesseract` binary isn't on `PATH`).

## Notes on real-world use

- `BoardDetector` locks onto the largest clean quadrilateral per card in
  frame, which works best when cards are physically separated (visible
  background between them) and laid out with good, even lighting. It
  currently does not attempt to segment cards printed edge-to-edge on an
  uncut sheet with no gap between them.
- Real printed cards typically have a colored title band ("B I N G O") plus
  a small serial/catalog number sitting above the actual 5x5 numbers grid,
  rather than the numbers grid being the whole card. `vision/grid_lines.py`
  handles this: it locates the card's own printed grid lines (via
  directional morphological line extraction, finding the run of lines that
  repeats at a consistent spacing) and crops to just that, so the header
  and serial number are automatically excluded before OCR — regardless of
  header color or exact proportions. A header-less card falls back to
  using the whole detected region, so both styles work unmodified. Set
  `--sim-no-header` to develop/test against plain cards instead.
- OCR results are validated against each column's expected number range
  (B: 1-15, I: 16-30, N: 31-45, G: 46-60, O: 61-75) and rejected if they
  fall outside it, since a genuine misread is far more likely than a card
  with an out-of-range number.
- A card is considered "the same board" across scans once at least 20 of
  its 24 numbers match a previously seen fingerprint, tolerating the
  occasional OCR slip without minting a duplicate ID.
- Detection is tuned and verified against clean, procedurally rendered
  card images (including simulated header bands/serial numbers). Real
  photographs will have lighting, blur, and angle variation this hasn't
  been tuned against — if the grid isn't detected reliably in practice,
  the first things to try are better/more even lighting, holding the
  camera more square to the card, and adjusting `BoardDetector`'s
  `min_area_ratio` / `approx_epsilon` for your camera's framing.
