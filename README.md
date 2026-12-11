**English** | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md)

# Fish&Ships Auto Fishing Script

An auto fishing tool made only for the VRChat world "Fish&Ships" (**Desktop mode / Windows**).

> ⚠️ **Please read the "Disclaimer" at the end before using it.** This is an unofficial tool. Using it may violate the VRChat Terms of Service and put your account at risk. Use at your own risk.

The script automatically searches a large area in the middle of the screen for the **yellow `!!` exclamation mark** that appears when a fish bites, then clicks the left mouse button for you:

```
Cast → wait for !! → left click to reel in → left click to store in bag → cast again → ...
```

**No need to set a detection area**: you can turn your head, change your fishing spot, or go sell fish and turn in quests, then come back and just press F9.

Detection checks **color**, **brightness** and **shape**: only a newly appeared, very bright "two yellow bars of the same height, side by side, with dots below" (the shape of `!!`) counts as a bite. Water ripples, the yellow fishing rod and its sparkles, coin numbers, yellow signs already on screen, and players in yellow clothes will not trigger it.

## ⚠️ Before you start (must read)

**You must be holding the fishing rod before starting the script (pressing F9).**

First, summon the fishing rod in the game. Make sure it is **in your hand** and **reeled in, ready to cast** (not cast out yet). Then press F9 to start the script.

The script does not summon the rod for you. If you start it without a rod in your hand, it will not work properly.

## ⚠️ The script pauses automatically when VRChat is not in the foreground

If VRChat leaves the foreground because you switched windows (Alt+Tab) or for any other reason, the script **pauses immediately, no matter which step it is on** (casting, waiting for a bite, reeling in after `!!` appears, ...). This works the same as pressing F9, so the script never clicks inside other windows.

It **does not resume on its own**. To start again, go back to VRChat and check both of these:

1. The rod is **in your hand**.
2. The rod is **reeled in and ready to cast** (not cast out).

Then press **F9** to restart.

- To switch back to VRChat, use **Alt+Tab** or the **taskbar**. Do not click on the game screen, because the game will also receive that click.
- You can also press F9 in another window (for example, the black cmd window). The script will wait until you switch to VRChat before it casts.
- This script cannot run in the background: VRChat must stay in the foreground, and the detection area must not be covered by other windows.

## 🎒 Auto pause when your bag is full

In this game, you can't cast once your bag is full, and a "bag full" message appears on screen. The English, Chinese and Japanese versions of the game are all supported:

- English: **Bag full! Sell to Libby to keep fishing.**
- Chinese (Simplified): **背包满了！卖给 Libby 才能继续钓鱼。**
- Japanese: **バッグがいっぱい！Libbyに売ってから釣りを続けよう。**

- The script keeps watching for this message and **pauses automatically as soon as it appears**, without clicking.
- It also works **if your bag is already full when you start**: after you press F9, the game shows the message on the first cast, and the script pauses within about 1 second. You won't walk away and come back to find nothing happened.
- When it pauses, it **plays an alert sound and shows a message box on top of all windows**, telling you to go sell your fish.

After selling, hold the rod, make sure it is **reeled in and ready to cast**, then press **F9** to continue.

**Backup check**: if the message is somehow missed, the script also pauses when there is no `!!` **2 times in a row** (`NO_BITE_STOP_COUNT`; each wait is up to 90 seconds, `BITE_TIMEOUT`). Catching any fish resets the count.

## 🔔 Sound effects

The script plays soft chimes when it starts, pauses, or finds that your bag is full:

| When | Sound |
|------|-------|
| Start (F9) | Two notes going up |
| Pause (F9 / VRChat leaves the foreground) | Two notes going down |
| Bag full | A slightly longer three-note chime, played twice |

If it's too loud, lower `SOUND_VOLUME`. To turn the sounds off, set `SOUND_EFFECTS` to `False`.

## Installation

1. Install [Python 3](https://www.python.org/downloads/). During installation, check **Add python.exe to PATH**. (If Python is not installed, `run.bat` will offer to install Python 3.14 for you automatically.)
2. Download this repository: click the green **Code → Download ZIP** button at the top of the page, then unzip it.
3. The first time you double-click `run.bat`, it checks and installs the required libraries automatically (internet connection needed). You don't need to install them by hand.

## Usage

1. **Double-click `run.bat`** to start the script. A black window will open. Keep it open while you use the script.
   - The first time, if you see "Windows protected your PC", click **More info → Run anyway**.
   - You can also run `python FishShips_auto_fishing.py` in cmd.
2. Open VRChat (Desktop mode), go to the Fish&Ships world, and **summon the rod so it is in your hand**.
3. Make sure the rod is **in your hand, reeled in and ready to cast**, then press **F9** to start.

| Hotkey | Action |
|--------|--------|
| F9     | Start / Pause |
| F10    | Quit |
| F8     | (Optional) Select a custom detection area. Only use it if auto detection has problems, for example when other yellow bar-shaped things often appear on screen |
| F7     | Clear the custom area and go back to auto detection |

Normally you only need F9 and F10. After selecting an area with F8, the area is fixed, so you need to select it again after turning your head. To stop using the custom area, press F7 to go back to auto detection.

## Settings

Open `FishShips_auto_fishing.py` in Notepad and edit the settings section at the top:

| Setting | Description |
|---------|-------------|
| `LANGUAGE` | Message language: `"auto"` follows your Windows display language; or set `"zh"`, `"en"` or `"ja"` |
| `MIN_BARS` | `2` = needs a full `!!` (two bars of the same height, side by side, with dots below); `1` = a single `!` is enough. If `!!` appears but nothing happens, try 1 |
| `SEARCH_AREA` | Where to look for `!!` in auto detection (fractions of the screen: left, top, right, bottom). The bottom 15% is skipped by default because the coins and level numbers are there |
| `MIN_BAR_PIXELS` | Minimum pixels for one bar. Lower it if the bobber is very far away and `!!` looks tiny |
| `DELAY_AFTER_HOOK` | Seconds to wait after reeling in before clicking "store in bag". Increase it if the catch animation is long |
| `DELAY_AFTER_STORE` | Seconds to wait after storing the fish before casting again |
| `BITE_TIMEOUT` | If nothing bites within this many seconds, reel in and cast again |
| `NO_BITE_STOP_COUNT` | Pause after this many no-bite rounds in a row (bag may be full). Set to `0` to turn this off |
| `BAG_FULL_CHECK` | Detect the "bag full" message (English / Chinese / Japanese). On by default (`True`) |
| `BAG_FULL_MATCH` | How similar the text must be to count as the "bag full" message (0-1). Raise it if it pauses when the bag isn't full; lower it if it doesn't pause when it is |
| `BAG_FULL_MAX_MOVE` | The "bag full" message must stay still to count (moves less than 0.3 x text height between checks). Floating texts, like the caught-fish info, move and are ignored |
| `NOTIFY_POPUP` | Show a message box on top of all windows when the bag is full |
| `SOUND_EFFECTS` / `SOUND_VOLUME` | Play sound effects / their volume (0.0-1.0) |
| `YELLOW_LOWER` / `YELLOW_UPPER` | Color range of the exclamation mark (HSV). `!!` is very bright, so the minimum brightness (3rd number) is 230 to ignore the darker yellow rod and sparkles. Usually no need to change |
| `FOCUS_GUARD` | Pause automatically when VRChat is not in the foreground. On by default (`True`) |

While running, the black window shows "! found X/2" in real time. Normally it is 0; when `!!` appears it becomes 2.

## Troubleshooting

- **Clicks do nothing in the game**: Make sure you are holding the rod and VRChat is the front window. If it still does not work, open cmd as administrator and run the script from there.
- **`!!` appears but nothing happens**: Make sure `!!` is near the middle of the screen and not covered. If it still does not work, try setting `MIN_BARS` to 1. If you used F8 to select a custom area, press F7 to go back to auto detection.
- **It reels in without a bite**: Something else on screen may look like yellow bars. Press F8 and select an area around the bobber only.
- **`run.bat` says Python was not found**: press Y to let it install Python 3.14 automatically. If that doesn't work, install Python by hand as in step 1 of Installation and check "Add python.exe to PATH".
- **Desktop mode only.** It does not work in VR mode.

## ⚠️ Disclaimer

- This is an **unofficial** tool made by an individual. It is **not affiliated with, endorsed by, or connected to** VRChat Inc. or the creators of the Fish&Ships world.
- Section 13.2 of the [VRChat Terms of Service](https://hello.vrchat.com/legal) prohibits using the Platform in a manner inconsistent with individual human usage, and accessing it through automated means such as software tools that VRChat did not provide. **Using this script may violate the VRChat Terms of Service** and could lead to warnings, restrictions or a ban on your account.
- Check the rules of the Fish&Ships world before using it, for example whether AFK or automated fishing is allowed.
- This script is provided "as is", **without any warranty** that it works correctly or is free of errors.
- **You use this script entirely at your own risk.** The author is not responsible for any consequences, including account penalties or any other loss.

By downloading or using this script, you confirm that you understand and accept the above.

## License

This project is licensed under the [MIT License](LICENSE).
