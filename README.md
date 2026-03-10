# GeoDashLevMaker

An advanced rhythmic level editor and macro creator designed specifically for Geometry Dash. This tool lets you tap to the beat of any song, edit those taps visually on a multi track timeline, and instantly export the data as a playable Geometry Dash Level String.

## Features

- **Rhythm Recording:** Tap your keyboard in sync with an MP3/WAV file to record timings.
- **Master Averaging:** Record multiple takes and average them together to create a smooth, highly accurate "Master" track.
- **Visual Timeline Editor:** A fully featured, scrubbing timeline GUI to visualize, move, and delete taps down to the millisecond.
- **Zoom & Pan Controls:** Inspect intricate rhythms closely with hotkey driven zooming and scrubbing.
- **Direct Export:** Converts the tap sequence directly into a Geometry Dash level string format, ready to be pasted into the games editor.
- **Project Saving:** Save and load your work in progress beatmaps as JSON projects.

## Tech Stack

- Python 3.9+
- Python `tkinter` (file dialogs)
- `pygame` (audio playback and GUI rendering)

## Prerequisites

- Python 3.9 or higher
- Geometry Dash (for importing the output strings)

## Installation

1. Clone this repository:
```bash
git clone https://github.com/Naguroka/GeoDashLevMaker.git
cd GeoDashLevMaker
```

2. Install dependencies:
```bash
pip install pygame
```

## Usage

**Start the application:**
```bash
python tap_to_gd.py
```

### Workflow

1. Select your target song file (.mp3 or .wav)
2. Press `R` to record taps while the song plays
3. Press `Space` to stop recording and add the take to the project
4. Press `M` to average all takes into a Master track
5. Enter **Edit Mode** (`E`) and use the timeline to refine your taps
   - Use Arrow Keys to seek, or click and drag
   - `Left Click` to move a tap
   - `Right Click` to delete a tap
   - `Mouse Wheel` to zoom the timeline
6. Press the Export button (or hotkey) to copy the Level String to your clipboard, then paste it directly into Geometry Dash.

## Project Structure

```
GeoDashLevMaker/
  tap_to_gd.py          # Core application and GUI
  saves/                # Saved JSON project data
  exports/              # Level string output files
```
