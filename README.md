<p align="center"><img src="docs/icon.png" width="128" alt="ScreenTune icon"></p>
<h1 align="center">ScreenTune</h1>
<p align="center">Adjust the colors of every monitor on your Windows PC, and keep them after a restart.</p>
<p align="center"><b>English</b> | <a href="README.vi.md">Tiếng Việt</a></p>

![The Color tab](docs/color-en.png)

## Features

- **10 presets.** One click for work, reading, movies, games and more.
- **Adjust each display.** Brightness, contrast, gamma, color temperature, red, green, blue, saturation and hue.
- **Adjust by feel.** Say what you see, such as "too dark" or "has a blue tint". ScreenTune changes the right settings in small steps and tells you why.
- **Colors inside the monitor.** Where your monitor allows it, ScreenTune changes the monitor's own settings, so you do not have to use its buttons. The rest goes through Windows.
- **Colors stay.** Every change is saved at once. On supported graphics cards the app does not need to run in the background or start with Windows.
- **Match by photo.** Take one phone photo of all your displays, and ScreenTune makes them look alike.
- **Displays that follow.** Adjust one display and the others change with it.
- **Profiles.** Save your own settings, and share them as a short code.
- **Safe.** Undo, a button and a hotkey that restore the original colors, and a 15-second check for very dark settings.
- **4 languages.** English, Vietnamese, Japanese and Simplified Chinese.

ScreenTune collects no data and needs no account. The downloaded app never goes online.

## Install

You need 64-bit Windows 10 (version 2004 or newer) or Windows 11.

1. Download `ScreenTune-1.2.0-setup.exe` from the [Releases page](https://github.com/golthan/ScreenColorAdjustmentApp/releases/latest).
2. Open it, choose whether you want a Start menu and a desktop shortcut, then click **Install**. It needs no administrator rights.

You can change the shortcuts later on the **Settings** tab.

Prefer not to install? Download `ScreenTune-1.2.0-windows.zip`, unzip it to a folder you will keep and open `ScreenTune.exe`.

The app is not signed yet, so Windows may show "Windows protected your PC" with an unknown publisher. Only download ScreenTune from this page. You can compare the file with the SHA-256 on the Releases page:

```powershell
Get-FileHash ScreenTune-1.2.0-setup.exe
```

## How to use

1. **Pick a preset** on the **Color** tab. To change only one display, untick **Use presets on all displays**.
2. **Fine-tune.** Choose a display from the list and drag the sliders. The test strip at the bottom helps you judge: you should see all 5 dark patches and all 5 light patches.
3. **Or adjust by feel.** On the **By feel** tab, click what is wrong or what you would like. If you went too far, click the opposite: the steps get smaller until it fits.
4. **Match the other displays.** Choose the display you like and click **Match colors**. Contrast is not copied, because every monitor has its own scale. Tick **Other displays follow this one** to keep them together from then on.
5. **Save a profile.** On the **Profiles** tab, click **Save current colors…**. Double-click a profile to use it again.
6. **Share a profile.** Choose it and click **Copy code**, then send the code, for example `ST1-DHQ5-ZZAP-CQ40-BYHK`. The other person clicks **Paste code…**. The code holds only colors, nothing about your PC, and leaves out contrast.
7. **Change the language** on the **Settings** tab.

Close the app whenever you like. The colors stay.

![The Profiles tab](docs/profiles-en.png)

### Match displays with a photo

Two monitors with the same settings can still look different. A photo shows by how much.

1. On the **Photo** tab, click **Show the color charts**. Every display shows a chart.
2. Darken the room. From your usual seat, take one photo with every corner of every display in it. Hold your finger on a white square and lower the exposure until white looks light gray.
3. Send the original photo to this PC by cable or as a file, because chat apps shrink pictures. Drop it on the **Photo** tab. JPG, PNG and HEIC work, and the photo never leaves your PC.
4. Choose the display the others should look like and click **Match colors**.
5. For a finer match, repeat once or twice.

The match stays when you change presets or move sliders. For very warm presets such as **Evening**, a new photo with that preset on gives a better match. **Reset this display** and **Restore original colors** remove it.

A photo corrects white and saturation. It does not change brightness, and a phone cannot replace a color measuring device.

### Go back to the original colors

- Click **Restore original colors**, or
- press **Ctrl+Alt+Shift+R** while the app is open, or
- run `restore.bat` in the ScreenTune folder when the app is closed.

### Uninstall

Close ScreenTune, then remove it under **Settings → Apps → Installed apps** in Windows. This also brings back the original colors. If you used the zip file, restore the original colors and untick the shortcuts, then delete the folder.

Your settings and profiles stay in `%APPDATA%\SceenColorAdjustmentApp`; delete that folder too if you do not need them.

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
| Red, green, blue, saturation and hue inside the monitor | DDC/CI, and a monitor that offers them to the PC. Otherwise Windows does it |
| Brightness on a laptop screen | Works through Windows |

Good to know:

- Tested on one PC so far: Windows 11, an RTX 3060 and two monitors. Laptops and other graphics cards are not tested yet.
- Without saturation and hue support, Windows forgets the colors when you sign out. ScreenTune then adds a small step that sets them again when you sign in.
- To see what your monitor offers, click **Check the monitors** on the **Settings** tab. A control in the monitor's own menu is not always offered to the PC.
- If a monitor reacts strangely, untick **Change colors inside the monitor when it allows that** on the **Settings** tab.
- Turn off HDR, Night Light and f.lux while you use ScreenTune, because they change the same colors.
- **Match colors** on the **Color** tab copies settings. For two different panels, match them with a photo too.
- Photos have been tried with one iPhone so far.
- Windows only. There is no Mac or Linux version.

## For developers

Python and PySide6, with direct Windows calls through `ctypes`. You need [Python 3.12 or newer](https://www.python.org/downloads/).

- `run.bat` starts the app from the source. The first start downloads about 150 MB.
- `build.bat` makes the setup program and the zip file for a release. It needs [Inno Setup 6](https://jrsoftware.org/isinfo.php).
- To publish a version, change `VERSION` in `tools/build.py`, commit, and push a tag such as `v1.0.1` with a message (`git tag -a`). GitHub then builds both files and publishes the release with that message.

To run the tests:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

The tests use fake displays and do not change your colors. The scripts in `tools` do change real displays for a short time.

## Credits

Made by [Golthan](https://github.com/golthan).

## License

[MIT](LICENSE). You may use, change and share ScreenTune, as long as you keep the copyright notice. The Windows download also contains Qt and PySide6 under the LGPL version 3; see its `licenses` folder.
