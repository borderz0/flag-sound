# Flag Sound

**What does a flag sound like?** Flag Sound traces each flag with a moving dot and turns the dot's height into pitch. Up the flag means a higher note, down means a lower one. Every stripe, star, emblem and letter gets drawn, and the result is a vertical video (1080x1920) ready for Shorts, Reels or TikTok.

<p align="center">
  <img src="docs/demo.gif" alt="A dot tracing the flag of France while a line graph of its height plays as sound" width="300">
</p>

<p align="center">
  <img src="docs/frames.png" alt="Trace mode, the guess countdown, and the reveal" width="760">
</p>

Example videos (with sound): [trace mode](docs/example_trace.mp4) and [guess mode](docs/example_guess.mp4).

## Two modes

| Mode | What happens |
| --- | --- |
| `trace` (default) | The flag is drawn on screen as it plays, with its sound graph underneath. |
| `guess` | The flag stays hidden behind a "?" while it plays. Then comes a 3-2-1 countdown, the flag is revealed, and the video ends on "How many did you get?". |

## Install

You need Python 3.9 or newer. Everything else, including ffmpeg, installs with pip.

```bash
git clone https://github.com/borderz0/flag-sound.git
cd flag-sound
pip install .
```

Using a virtual environment is a good idea but not required:

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # macOS / Linux
pip install .
```

## Use it

### The app (no typing)

Double-click **`start.pyw`** in the folder you downloaded. If anything is missing, it tells you what to install. If you ran `pip install .`, this also works:

```bash
flagsound-gui
```

The other `.py` files are the parts the app is made of, so opening them on their own does nothing.

<img src="docs/gui.png" alt="The Flag Sound window: search box, flag list, chosen flags, mode, title and watermark options" width="420">

Search for a country, double-click it (or press **Add**), put the flags in order, pick a mode and press **Make video**.

To use your own flag (a club, a city, a made-up country), press **Add local flag...**, pick any PNG or JPG and give it a name. It goes into the list like any other flag.

### The command line

```bash
flagsound france japan "south korea" wales brazil
```

That writes `flagsound_fr_jp_kr_gb-wls_br.mp4` in the current folder. More examples:

```bash
flagsound usa england nepal "south africa" --mode guess -o quiz.mp4
flagsound de fr it --title "EUROPE BUT IT SOUNDS INSANE" --watermark @yourhandle
flagsound canada --draw 8                      # slower trace, longer sound
flagsound xx --image xx=my_flag.png            # use your own image
flagsound --list                               # every code and name
```

Flags can be given by name (`japan`), by common short name (`usa`, `uk`, `england`), or by code (`jp`, `gb-sct`, `us-ca`). US states and the UK's four nations are included.

| Option | Meaning |
| --- | --- |
| `-o, --out FILE` | Output .mp4 path |
| `-m, --mode trace\|guess` | Trace mode or the guessing game |
| `-t, --title TEXT` | Headline at the top of the video |
| `-w, --watermark TEXT` | Small text near the bottom, such as your handle |
| `-d, --draw SECONDS` | How long each flag takes to trace (default 4.6) |
| `--hold SECONDS` | How long the finished flag stays up in trace mode (default 0.9) |
| `--font FILE.ttf` | Use your own font |
| `--image CODE=FILE` | Use any image as a "flag" |
| `--list` | Print every flag code and name |

### From Python

```python
from flagsound import render

render(['fr', 'jp', 'br'], 'out.mp4', mode='trace', watermark='@me')
```

## How it works

1. The flag image is split into colour regions. Large areas (stripes, crosses, the field) come first, then every small detail (stars, letters, outlines) is grouped by colour and ordered so the dot hops between nearby shapes.
2. Each region's outline becomes a path, and the dot walks all the paths in order. Time per region scales with its outline length, so detailed flags take longer to trace.
3. The dot's height on the flag becomes pitch, across about four octaves from 110 Hz, played on a simple additive synth.
4. As the dot travels, the area it has swept is filled in with the real flag. Anti-aliased edge pixels are attached to their nearest shape, so nothing pops in at the end.
5. Frames are piped straight into ffmpeg (bundled through `imageio-ffmpeg`) as H.264 with AAC audio.

The first time a flag is used, its image is downloaded and cached in `~/.cache/flagsound` (set `FLAGSOUND_CACHE` to change that). After that it works offline.

## Credits and licence

- Flag images are downloaded at run time from [flagcdn.com](https://flagcdn.com) by [Flagpedia](https://flagpedia.net). They are not included in this repository. Most national flags are in the public domain, but some countries restrict how their flag or emblems may be used (for example in advertising), so check before using a video commercially.
- The country name list (`flagsound/codes.json`) comes from flagcdn.
- Video encoding uses [FFmpeg](https://ffmpeg.org) through [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg).

The code is released under the [MIT licence](LICENSE).
