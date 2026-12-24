# HEADCOUNT

*All 2,416 passengers accounted for.*

A first-person survival horror game aboard the passenger liner Meridian. You are Jo Mercer, night engineer. The ship is
counting its passengers, and its machines do not care whether the passengers are alive.

**[Play it in the browser](https://bricekrispies.github.io/headcount/)**: a computer with a graphics card and a browser with
WebGPU, about 90 MB to download.

![Arrivals: the Host's face on the split-flap wall, and the Porter coming down its rail](docs/pictures/arrivals.jpg)

Every picture on this page is the running game, photographed while it is played by ordinary key presses and mouse
movement. None is a render or a painting.

| | |
|---|---|
| ![The Matron over an open cradle](docs/pictures/matron.jpg) The Matron, chapter III | ![The Captain, a docking engine with a red lens](docs/pictures/captain.jpg) The Captain, chapter V |
| ![Gate 12 and the yellow suitcase](docs/pictures/gate-12.jpg) Gate 12 and the yellow suitcase, chapter I | ![The open field kit](docs/pictures/field-kit.jpg) The field kit, where everything you carry has to fit |

## The five chapters

![Four moments each from Arrivals, Promenade and Infirmary](docs/pictures/chapters-1.jpg)
![Four moments each from Muster and Departure](docs/pictures/chapters-2.jpg)

## How it plays

The machines keep to rules, and the rules are on signs around the ship. A Porter takes whatever wears a tag. An Usher
turns to the brightest light near it. An Orderly hears but cannot see. The Matron reaches for whatever is warm in a
cradle. Shooting alone is the poor way to deal with any of them: pin a wheel, move a tag, cut the right feed.

| Key | | Key | |
|---|---|---|---|
| W A S D | walk | E | use, pick up |
| Shift | sprint | Left, right mouse | fire, aim |
| Ctrl (X in the browser) | crouch | F, R | the tool's second action, reload |
| Z, C | lean | 1 2 3 | weapons |
| Tab, M | field kit, deck plan | H | ask for a hint |
| V | inspect | Esc | pause, settings |

All keys can be changed, except the few inside the open field kit. Settings has text and subtitle size, high contrast, reduced motion, camera shake, head bob,
flashing, and crouch and sprint that stay on.

**Contents:** horror, peril, medical equipment, dead bodies, loss of a child, flashing light (can be reduced).

## What to expect

- Five chapters, three bosses and an ending. The built-in player, which knows every answer, needs about 19 minutes. How
  long a person takes has not been measured.
- Characters speak in subtitles over radio noise. There are no recorded voices.
- On the desktop: Windows 10 or 11 with Vulkan or DirectX 12. Other systems have not been tried.
- In the browser: tested in Chrome on Windows with a GeForce GTX 1080 Ti, where every chapter opened at 60
  frames a second at 1600 × 900. Safari, Firefox and integrated graphics have not been tried. If it is slow, lower
  Quality in Settings.
- No person outside the project has played it through yet.

## Building

Rust (the version is in `rust-toolchain.toml`):

```
cargo run --release -p headcount
cargo test --release
```

The browser version also needs the `wasm32-unknown-unknown` target, `wasm-bindgen` of the version in `Cargo.lock`, and
Python with Pillow:

```
python tools/build_web.py out/site
python -m http.server -d out/site
```

`headcount play` lets the program play the whole game through ordinary input and prints what happens. `python
tools/pictures.py` takes the pictures above again.

| Folder | |
|---|---|
| `crates/hc_sim` | the game's rules: 60 steps a second, the same input gives the same game |
| `crates/hc_render` | the renderer, in wgpu and WGSL |
| `crates/hc_audio`, `hc_asset`, `hc_files` | sound, models, reading files from disk or from the browser's download |
| `crates/headcount` | window, menus, field kit, animation of the machines, the built-in player |
| `assets_src` | Python that builds every level and, in Blender, every model |

## Licence

The code, and the models, levels, story and sounds made for this game, are under the [MIT licence](LICENSE). Material by
others keeps its own licence, CC0 or the SIL Open Font License; [ASSETS.md](ASSETS.md) names each piece.

## Credits

Models, levels, story and most sounds were made for this game. Surfaces, base bodies, recordings and typefaces from others
are CC0 or under the SIL Open Font License; [ASSETS.md](ASSETS.md) names each one.
