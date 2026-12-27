<p align="center"><img src="docs/icon.png" width="128" alt="ScreenTune icon"></p>
<h1 align="center">ScreenTune</h1>
<p align="center">Adjust the colors of every monitor on your Windows PC, and keep them after a restart.</p>
<p align="center"><b>English</b> | <a href="README.vi.md">Tiếng Việt</a></p>

![The Color tab](docs/color-en.png)

## Features

- **10 presets.** One click for work, reading, movies, games and more.
- **Adjust each display.** Brightness, contrast, gamma, color temperature, red, green, blue, saturation and hue.
- **Colors stay.** Every change is saved at once. On supported graphics cards the app does not need to run in the background or start with Windows.
- **Match colors.** Copy one display's settings to all the others.
- **Profiles.** Save, rename, export and import your own settings.
- **Safe.** Undo, a button and a hotkey that restore the original colors, and a 15-second check for very dark settings.
- **4 languages.** English, Vietnamese, Japanese and Simplified Chinese.

ScreenTune collects no data and needs no account. It only goes online the first time you run it, to download the parts it needs.

## Install

You need Windows 10 (version 2004 or newer) or Windows 11, and [Python 3.10 or newer](https://www.python.org/downloads/). Tick **Add python.exe to PATH** when you install Python.

1. On this page, click **Code**, then **Download ZIP**, and unzip it to a folder you will keep.
2. Double-click `run.bat`. The first start downloads about 80 MB.
3. Optional: double-click `shortcut.bat` to put ScreenTune on the desktop and in the Start menu.

## How to use

1. **Pick a preset** on the **Color** tab. To change only one display, untick **Use presets on all displays**.
2. **Fine-tune.** Choose a display from the list and drag the sliders. The test strip at the bottom helps you judge: you should see all 5 dark patches and all 5 light patches.
3. **Match the other displays.** Choose the display you like and click **Match colors**. Contrast is not copied, because every monitor has its own scale.
4. **Save a profile.** On the **Profiles** tab, click **Save current colors…**. Double-click a profile to use it again.
5. **Change the language** on the **Settings** tab.

Close the app whenever you like. The colors stay.

![The Profiles tab](docs/profiles-en.png)

### Go back to the original colors

- Click **Restore original colors**, or
- press **Ctrl+Alt+Shift+R** while the app is open, or
- run `restore.bat` when the app is closed.

To uninstall, restore the original colors first, then delete the ScreenTune folder and its shortcuts. Your settings are in `%APPDATA%\SceenColorAdjustmentApp`; delete that folder too if you do not need them.

## Presets

All presets use 100% brightness and keep your monitor's own contrast.

| Preset | Temperature | Gamma | Saturation | Based on |
|---|---|---|---|---|
| Neutral | 6500K | 2.2 | 100% | [sRGB / D65](https://support.apple.com/en-ug/108321) |
| Daytime | 6500K | 2.0 | 100% | Our estimate for bright rooms |
| Easy eyes | 5500K | 2.2 | 100% | [f.lux forum](https://forum.justgetflux.com/) |
| Evening | 4200K | 2.2 | 100% | [f.lux "fluorescent"](https://www.ghacks.net/2009/04/06/computer-monitor-lighting-software-flux/) |
| Late night | 3400K | 2.2 | 100% | [f.lux "halogen"](https://www.ghacks.net/2009/04/06/computer-monitor-lighting-software-flux/) |
| Reading | 5000K | 2.2 | 60% | D50 paper white; saturation is our estimate |
| Movies | 6500K | 2.4 | 100% | [Rec. 709 viewing](https://www.igorslab.de/en/all-around-the-topic-colors-part-2-monitor-basics/) |
| Gaming | 6500K | 1.9 | 120% | Our estimate |
| Print | 5000K | 2.2 | 100% | [Canon: monitor adjustment](https://ij.manual.canon/ij/webmanual/PrintStudioPro/W/1.2/EN/DPPG/dppg_2-06.html) |
| Grayscale | 6500K | 2.2 | 0% | No color, for focus |

## What works on your PC

ScreenTune asks Windows what each display supports. Controls that cannot work are turned off, with the reason shown.

| Control | Needs |
|---|---|
| Color temperature, gamma, red, green, blue | Almost any PC |
| Saturation and hue | NVIDIA GTX 10 series, AMD RX 400/500, Intel 10th gen (Ice Lake) or newer |
| Brightness and contrast on a monitor | DDC/CI turned on in the monitor's own menu |
| Brightness on a laptop screen | Works through Windows |

Good to know:

- Tested on one PC so far: Windows 11, an RTX 3060 and two monitors. Laptops and other graphics cards are not tested yet.
- Without saturation and hue support, Windows forgets the colors when you sign out. ScreenTune then adds a small step that sets them again when you sign in.
- Turn off HDR, Night Light and f.lux while you use ScreenTune, because they change the same colors.
- **Match colors** copies settings. Two different panels can still look slightly different.
- Windows only. There is no Mac or Linux version.

## For developers

Python and PySide6, with direct Windows calls through `ctypes`. After the first `run.bat`:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

The tests use fake displays and do not change your colors. The scripts in `tools` do change real displays for a short time.

## Credits

Made by [Golthan](https://github.com/golthan).

## License

[MIT](LICENSE). You may use, change and share ScreenTune, as long as you keep the copyright notice.
