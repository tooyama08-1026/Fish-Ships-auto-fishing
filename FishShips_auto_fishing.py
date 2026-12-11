# -*- coding: utf-8 -*-
"""
VRChat Auto Fishing Script / VRChat 自动钓鱼脚本 / VRChat 自動釣りスクリプト
(Desktop mode / Windows)

Messages are shown in Chinese, English or Japanese automatically,
based on your Windows display language. See LANGUAGE below to change it.
提示文字会根据 Windows 的显示语言自动切换为中文 / 英文 / 日文，也可以在下面的 LANGUAGE 手动指定。
メッセージは Windows の表示言語に合わせて、中国語 / 英語 / 日本語に自動で切り替わります。下の LANGUAGE で手動指定もできます。

Requirements / 依赖 / 必要なライブラリ:
  pip install -r requirements.txt
"""
import base64
import ctypes
import ctypes.wintypes as wintypes
import io
import json
import os
import queue
import threading
import time
import wave

import cv2
import mss
import numpy as np
import pydirectinput
from pynput import keyboard

# ======================= Settings / 可调参数 / 設定 =======================

# Language: "auto" / "zh" / "en" / "ja"
# 语言："auto" = 跟随 Windows 系统语言
# 言語："auto" = Windows の表示言語に合わせる
LANGUAGE = "auto"

# Color range of the "!!" mark (OpenCV HSV: H 0-180, S 0-255, V 0-255)
# The "!!" is very bright (V about 250); the yellow fishing rod, sparkles and coin icons are darker,
# so V must be at least 230
# 感叹号的颜色范围。!! 非常亮（V 约 250），黄色鱼竿、光效、金币图标比它暗，所以亮度 V 至少要 230
# 「!!」マークの色の範囲。!! はとても明るい（V 約 250）ので、黄色い釣り竿・エフェクト・コインのアイコンと区別するため V は 230 以上
YELLOW_LOWER = (15, 100, 230)
YELLOW_UPPER = (35, 255, 255)

# Where to look for "!!" when no custom area is set (fractions of the main screen: left, top, right, bottom)
# 没有手动框选时，在屏幕的哪个范围里找 !!（占主屏幕的比例：左、上、右、下）
# 手動で範囲を選んでいないとき、画面のどの範囲で !! を探すか（メイン画面に対する割合：左、上、右、下）
# (the bottom 15% is skipped: the coins / level numbers are there)
# （底部 15% 不找：金币、等级数字在那里）/（下 15% は探さない：コインやレベルの数字があるため）
SEARCH_AREA = (0.10, 0.05, 0.90, 0.85)

# Shape of one "!" bar: minimum pixels, minimum height/width ratio, minimum solidness
# 一根 "!" 竖条的形状：最少像素数、最小高宽比、最小实心程度
# 「!」1 本の形：最小ピクセル数、最小の縦横比、最小の塗りつぶし率
MIN_BAR_PIXELS = 40
BAR_MIN_ASPECT = 2.0
BAR_MIN_FILL = 0.45

# 2 = need a real "!!": two bars of the same height, side by side, with the "!" dot below
#     (the yellow fishing rod, sparkles and digits like "1" don't look like this)
# 1 = one "!" (bar + dot) is enough. Try 1 only if "!!" appears but nothing happens
# 2 = 必须是真正的 "!!"：两根一样高、并排、下面有点的竖条（黄色鱼竿、光效、数字 "1" 都不是这个形状）
# 1 = 只要一个 "!"（竖条 + 点）就算。只有 !! 出现了却没反应时才改成 1
# 2 = 本物の「!!」が必要：同じ高さの棒 2 本が並び、下に「!」の点があること（黄色い釣り竿・エフェクト・数字の「1」はこの形ではない）
# 1 = 「!」1 つ（棒 + 点）で OK。!! が出ても反応しないときだけ 1 に
MIN_BARS = 2

# How many checks in a row must see "!!" (prevents false triggers)
# 连续几次检测到才算上钩（防误判）
# 何回連続で検出したら「かかった」とするか（誤検出防止）
CONFIRM_FRAMES = 3

# Seconds to wait after casting before detection starts
# 甩钩后等几秒再开始检测 / キャスト後、検出を始めるまでの秒数
SETTLE_AFTER_CAST = 3.0

# Seconds between "reel in" and "store in bag"
# 收竿后等几秒再点"收进背包" / 釣り上げてから「バッグにしまう」までの秒数
DELAY_AFTER_HOOK = 2.0

# Seconds between "store in bag" and the next cast
# 收进背包后等几秒再甩钩 / バッグにしまってから次のキャストまでの秒数
DELAY_AFTER_STORE = 1.5

# If nothing bites within this many seconds, reel in and cast again
# 超过这么多秒没上钩，就收竿重甩 / この秒数たっても釣れなければ投げ直す
BITE_TIMEOUT = 90.0

# Bag full check: if no "!!" this many times IN A ROW, pause and tell you to sell fish
# (time until pause is about BITE_TIMEOUT x this number). 0 = off
# 背包满了检测：连续这么多次都没等到 !!，就自动暂停并提醒去卖鱼
# （大约 BITE_TIMEOUT × 这个次数 后暂停）。0 = 关闭
# バッグ満杯チェック：この回数連続で !! が出なければ、一時停止して魚を売るよう知らせます
# （一時停止まで約 BITE_TIMEOUT × この回数）。0 = オフ
NO_BITE_STOP_COUNT = 2

# Detect the "Bag full!" message (English / Chinese / Japanese) and pause right away
# 识别「背包满了！」提示（英文 / 中文 / 日文都可以），一出现就立即暂停
# 「バッグがいっぱい！」の表示（英語 / 中国語 / 日本語）を検出して、すぐに一時停止
BAG_FULL_CHECK = True
BAG_FULL_MATCH = 0.575     # how similar the text must be (0-1); raise it if it pauses by mistake
                           # 相似度门槛（0~1），误判时调高 / 一致度のしきい値（0〜1）、誤検出するときは上げる
BAG_FULL_INTERVAL = 0.5    # check every N seconds / 每隔几秒检查一次 / 何秒ごとにチェックするか
BAG_FULL_MAX_MOVE = 0.3    # the message must stay still (moves less than 0.3 x text height between checks);
                           # floating texts (e.g. caught-fish info) move, so they are ignored
                           # 提示必须停在原地（两次检查之间移动不超过文字高度的 0.3 倍）；会飘动的文字（比如钓到鱼的信息）会被忽略
                           # 表示は止まっている必要があります（チェック間の移動が文字の高さの 0.3 倍以内）。浮かんで動く文字（釣った魚の情報など）は無視されます

# Show a message box on top of all windows when the bag is full
# 背包满了时弹出置顶提示框 / バッグ満杯のとき最前面にメッセージボックスを表示
NOTIFY_POPUP = True

# Sound effects for start / pause / bag full, and their volume (0.0 - 1.0)
# 开始、暂停、背包满了时的提示音，以及音量（0.0~1.0）
# 開始・一時停止・バッグ満杯のときの効果音と、その音量（0.0〜1.0）
SOUND_EFFECTS = True
SOUND_VOLUME = 0.35

# Detection interval (seconds) / 检测间隔（秒）/ 検出の間隔（秒）
CHECK_INTERVAL = 0.05

# How long each left click is held (seconds) / 每次左键按住多久（秒）/ 左クリックを押す長さ（秒）
CLICK_HOLD = 0.08

# Show the yellow pixel count in real time / 实时显示黄色像素数量 / 黄色ピクセル数をリアルタイム表示
DEBUG = True

# Pause immediately when VRChat leaves the foreground
# VRChat 不在前台时立即暂停 / VRChat が最前面でなくなったらすぐ一時停止
FOCUS_GUARD = True

# VRChat process name (lowercase) / VRChat 的进程名（小写）/ VRChat のプロセス名（小文字）
VRCHAT_EXE = "vrchat.exe"

# After pressing F9 and switching to VRChat, wait this long before casting
# 按 F9 后切到 VRChat，等几秒再开始甩钩 / F9 の後 VRChat に切り替えてから、キャストまでの秒数
REFOCUS_DELAY = 0.8

# =========================================================================


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------
MESSAGES = {
    "zh": {
        "intro": (
            "VRChat 自动钓鱼脚本（桌面模式 / Windows）\n"
            "\n"
            "流程：甩钩 → 等 !! 出现 → 左键收竿 → 左键收进背包 → 再甩钩 → ……\n"
            "\n"
            "热键（在 VRChat 里也能用）：\n"
            "  F9   开始 / 暂停\n"
            "  F10  退出\n"
            "  F8   （可选）手动框选检测范围，只在自动检测出问题时使用\n"
            "  F7   清除手动框选，恢复自动检测\n"
            "\n"
            "默认会在画面中间的大范围里自动寻找黄色 !!，转头、换位置都不需要重新设置。\n"
            "\n"
            "【使用前提】按 F9 启动前，请先召唤鱼竿，确认鱼竿握在手上、处于收竿等待甩钩的状态。\n"
            "【自动暂停】VRChat 一离开前台（切屏等），脚本会立即暂停，不会自动恢复。\n"
            "            回到 VRChat，确认鱼竿握在手上、处于收竿等待甩钩的状态后，再按 F9 重新启动。\n"
            "切回 VRChat 时请用 Alt+Tab 或任务栏，不要直接点游戏画面。\n"
        ),
        "mode_custom": "检测范围：手动框选 {region}（按 F7 恢复自动检测）",
        "mode_auto": "检测范围：自动（在画面中间大范围寻找 !!，转头、换位置都不用重新设置）",
        "region_cancel": "已取消框选",
        "region_saved": "已保存手动框选的检测范围：{region}（按 F7 可恢复自动检测）",
        "region_next": "现在手动收竿，确认鱼竿握在手上后按 F9 开始",
        "region_cleared": "已清除手动框选，恢复自动检测",
        "waiting_focus": "等待切到 VRChat……（用 Alt+Tab 或任务栏切过去后开始）",
        "cast": "甩钩",
        "waiting_bite": "等待 !! 出现……",
        "debug_line": "  新出现的黄色像素 {px:6d}，检测到的 ! {bars}/{need}   ",
        "bite": "上钩！（检测到 !!）收竿",
        "stored": "已收进背包",
        "caught": "累计 {count} 条",
        "timeout": "太久没上钩（连续第 {count} 次），收竿重甩",
        "bag_full_1": "连续 {count} 次（约 {minutes} 分钟）都没等到 !! → 已自动暂停",
        "bag_full_2": "背包可能已经满了：请去把鱼卖掉。卖完后拿好鱼竿，确认处于收竿等待甩钩的状态，再按 F9 继续",
        "bag_full_seen": "检测到「背包满了！」提示 → 已自动暂停",
        "bag_check_debug": "背包提示检查：甩钩前相似度 {before}，甩钩后最高 {peak}（达到 {need} 才算）",
        "bag_full_seen_2": "背包满了：请去把鱼卖掉。卖完后拿好鱼竿，确认处于收竿等待甩钩的状态，再按 F9 继续",
        "popup_body_seen": "检测到「背包满了！」提示，已自动暂停。\n\n背包满了，请去把鱼卖掉。\n卖完后拿好鱼竿，确认处于收竿等待甩钩的状态，再按 F9 继续。",
        "popup_title": "VRChat 自动钓鱼",
        "popup_body": "连续 {count} 次（约 {minutes} 分钟）都没等到 !!，已自动暂停。\n\n背包可能已经满了，请去把鱼卖掉。\n卖完后拿好鱼竿，确认处于收竿等待甩钩的状态，再按 F9 继续。",
        "unfocused_1": "VRChat 不在前台 → 已自动暂停（等同按 F9）",
        "unfocused_2": "回到 VRChat，确认鱼竿握在手上、处于收竿等待甩钩的状态后，按 F9 重新启动",
        "started": "开始自动钓鱼（F9 暂停，F10 退出）",
        "paused": "已暂停 —— 重新启动前，请确认鱼竿握在手上、处于收竿等待甩钩的状态，再按 F9",
        "quit": "已退出",
    },
    "en": {
        "intro": (
            "VRChat Auto Fishing Script (Desktop mode / Windows)\n"
            "\n"
            "Flow: cast -> wait for !! -> left click to reel in -> left click to store in bag -> cast again -> ...\n"
            "\n"
            "Hotkeys (also work inside VRChat):\n"
            "  F9   Start / Pause\n"
            "  F10  Quit\n"
            "  F8   (Optional) Select a custom detection area. Only use it if auto detection has problems\n"
            "  F7   Clear the custom area and go back to auto detection\n"
            "\n"
            "By default the script looks for the yellow !! in a large area in the middle of the screen,\n"
            "so you don't need to set anything again after turning your head or moving.\n"
            "\n"
            "[Before you start] Summon the fishing rod first. Make sure it is in your hand,\n"
            "                   reeled in and ready to cast, then press F9.\n"
            "[Auto pause]       If VRChat leaves the foreground (Alt+Tab, etc.), the script pauses\n"
            "                   immediately and does not resume on its own. Go back to VRChat, make sure\n"
            "                   the rod is in your hand, reeled in and ready to cast, then press F9.\n"
            "To switch back to VRChat, use Alt+Tab or the taskbar. Do not click on the game screen.\n"
        ),
        "mode_custom": "Detection area: custom {region} (press F7 to go back to auto detection)",
        "mode_auto": "Detection area: auto (searches a large area in the middle of the screen; no need to set it again after turning or moving)",
        "region_cancel": "Selection canceled",
        "region_saved": "Custom detection area saved: {region} (press F7 to go back to auto detection)",
        "region_next": "Now reel in by hand. With the rod in your hand, press F9 to start",
        "region_cleared": "Custom area cleared. Back to auto detection",
        "waiting_focus": "Waiting for VRChat... (switch to it with Alt+Tab or the taskbar to start)",
        "cast": "Cast",
        "waiting_bite": "Waiting for !!...",
        "debug_line": "  new yellow pixels {px:6d}, ! found {bars}/{need}   ",
        "bite": "Bite! (!! found) Reeling in",
        "stored": "Stored in bag",
        "caught": "Total: {count} fish",
        "timeout": "No bite for too long ({count} in a row). Reeling in and casting again",
        "bag_full_1": "No !! {count} times in a row (about {minutes} min) -> paused automatically",
        "bag_full_2": "Your bag may be full: please go sell your fish. Then, with the rod in your hand, reeled in and ready to cast, press F9 to continue",
        "bag_full_seen": "Found the \"Bag full!\" message -> paused automatically",
        "bag_check_debug": "Bag-full check: similarity before cast {before}, highest after cast {peak} (needs {need})",
        "bag_full_seen_2": "Your bag is full: please go sell your fish. Then, with the rod in your hand, reeled in and ready to cast, press F9 to continue",
        "popup_body_seen": "Found the \"Bag full!\" message, so the script paused automatically.\n\nYour bag is full. Please go sell your fish.\nThen, with the rod in your hand, reeled in and ready to cast, press F9 to continue.",
        "popup_title": "VRChat Auto Fishing",
        "popup_body": "No !! {count} times in a row (about {minutes} min), so the script paused automatically.\n\nYour bag may be full. Please go sell your fish.\nThen, with the rod in your hand, reeled in and ready to cast, press F9 to continue.",
        "unfocused_1": "VRChat is not in the foreground -> paused automatically (same as F9)",
        "unfocused_2": "Go back to VRChat. With the rod in your hand, reeled in and ready to cast, press F9 to restart",
        "started": "Auto fishing started (F9 to pause, F10 to quit)",
        "paused": "Paused. Before restarting, make sure the rod is in your hand, reeled in and ready to cast, then press F9",
        "quit": "Exited",
    },
    "ja": {
        "intro": (
            "VRChat 自動釣りスクリプト（デスクトップモード / Windows）\n"
            "\n"
            "流れ：キャスト → !! を待つ → 左クリックで釣り上げ → 左クリックでバッグにしまう → またキャスト → ……\n"
            "\n"
            "ホットキー（VRChat の中でも使えます）：\n"
            "  F9   開始 / 一時停止\n"
            "  F10  終了\n"
            "  F8   （任意）検出範囲を手動で選択。自動検出がうまくいかないときだけ使います\n"
            "  F7   手動の範囲を消して、自動検出に戻す\n"
            "\n"
            "初期設定では画面中央の広い範囲から黄色い !! を自動で探すので、向きや場所を変えても設定し直す必要はありません。\n"
            "\n"
            "【使用前の前提】F9 を押す前に釣り竿を出して、手に持った・竿を上げたキャスト待ちの状態にしてください。\n"
            "【自動一時停止】VRChat が最前面でなくなると（画面切り替えなど）、すぐに一時停止し、自動では再開しません。\n"
            "                VRChat に戻り、釣り竿を手に持った・竿を上げたキャスト待ちの状態にしてから F9 を押してください。\n"
            "VRChat に戻るときは Alt+Tab かタスクバーを使い、ゲーム画面を直接クリックしないでください。\n"
        ),
        "mode_custom": "検出範囲：手動選択 {region}（F7 で自動検出に戻ります）",
        "mode_auto": "検出範囲：自動（画面中央の広い範囲から !! を探します。向きや場所を変えても設定し直す必要はありません）",
        "region_cancel": "範囲の選択をキャンセルしました",
        "region_saved": "手動の検出範囲を保存しました：{region}（F7 で自動検出に戻ります）",
        "region_next": "手動で竿を上げて、釣り竿を手に持った状態で F9 を押して開始してください",
        "region_cleared": "手動の範囲を消して、自動検出に戻しました",
        "waiting_focus": "VRChat への切り替えを待っています……（Alt+Tab かタスクバーで切り替えると開始します）",
        "cast": "キャスト",
        "waiting_bite": "!! を待っています……",
        "debug_line": "  新しく出た黄色ピクセル {px:6d}、検出した ! {bars}/{need}   ",
        "bite": "ヒット！（!! を検出）釣り上げます",
        "stored": "バッグにしまいました",
        "caught": "合計 {count} 匹",
        "timeout": "しばらく釣れないので（{count} 回連続）、竿を上げて投げ直します",
        "bag_full_1": "{count} 回連続（約 {minutes} 分）で !! が出ませんでした → 自動で一時停止しました",
        "bag_full_2": "バッグがいっぱいかもしれません：魚を売ってきてください。売ったあと、釣り竿を手に持った・竿を上げたキャスト待ちの状態で F9 を押すと再開します",
        "bag_full_seen": "「バッグがいっぱい！」の表示を検出しました → 自動で一時停止しました",
        "bag_check_debug": "バッグ満杯チェック：キャスト前の一致度 {before}、キャスト後の最高 {peak}（{need} 以上で判定）",
        "bag_full_seen_2": "バッグがいっぱいです：魚を売ってきてください。売ったあと、釣り竿を手に持った・竿を上げたキャスト待ちの状態で F9 を押すと再開します",
        "popup_body_seen": "「バッグがいっぱい！」の表示を検出したので、自動で一時停止しました。\n\nバッグがいっぱいです。魚を売ってきてください。\n売ったあと、釣り竿を手に持った・竿を上げたキャスト待ちの状態で F9 を押すと再開します。",
        "popup_title": "VRChat 自動釣り",
        "popup_body": "{count} 回連続（約 {minutes} 分）で !! が出なかったので、自動で一時停止しました。\n\nバッグがいっぱいかもしれません。魚を売ってきてください。\n売ったあと、釣り竿を手に持った・竿を上げたキャスト待ちの状態で F9 を押すと再開します。",
        "unfocused_1": "VRChat が最前面ではありません → 自動で一時停止しました（F9 と同じ）",
        "unfocused_2": "VRChat に戻り、釣り竿を手に持った・竿を上げたキャスト待ちの状態にしてから F9 で再開してください",
        "started": "自動釣りを開始しました（F9 で一時停止、F10 で終了）",
        "paused": "一時停止しました。再開する前に、釣り竿を手に持った・竿を上げたキャスト待ちの状態にしてから F9 を押してください",
        "quit": "終了しました",
    },
}


def detect_language():
    """Pick zh / ja / en from the Windows display language."""
    if LANGUAGE in MESSAGES:
        return LANGUAGE
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        primary = langid & 0x3FF
        if primary == 0x04:   # Chinese
            return "zh"
        if primary == 0x11:   # Japanese
            return "ja"
    except Exception:
        pass
    return "en"


LANG = detect_language()


def t(key, **kwargs):
    """Get a message in the current language."""
    return MESSAGES[LANG][key].format(**kwargs)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
REGION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fishing_region.json")

pydirectinput.PAUSE = 0.0

running = threading.Event()
fishing_started = threading.Event()  # set once F9 was pressed AND VRChat is in front
quitting = threading.Event()
commands = queue.Queue()
region_lock = threading.Lock()
region = None  # {"left", "top", "width", "height"}


def log(msg):
    print(time.strftime("[%H:%M:%S] ") + msg, flush=True)


# ---------------------------------------------------------------------------
# Sound effects (soft chimes made in code, no sound files needed)
# ---------------------------------------------------------------------------
def _make_chime(notes, gap=0.04):
    """notes: list of (frequency Hz, seconds). Returns WAV bytes of a soft bell-like chime."""
    sr = 44100
    parts = []
    for freq, dur in notes:
        n = int(sr * dur)
        x = np.arange(n) / sr
        env = np.minimum(1.0, x / 0.008) * np.exp(-x * 5.0 / dur)   # quick soft attack, smooth decay
        wavef = np.sin(2 * np.pi * freq * x) + 0.25 * np.sin(2 * np.pi * 2 * freq * x)
        parts.append(wavef * env)
        parts.append(np.zeros(int(sr * gap)))
    a = np.concatenate(parts)
    a = a / (np.abs(a).max() or 1.0) * max(0.0, min(1.0, SOUND_VOLUME))
    pcm = (a * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    return buf.getvalue()


_SOUNDS = {}


def play_sound(name):
    """name: "start" (rising), "pause" (falling), "alert" (bag full). Plays in the background."""
    if not SOUND_EFFECTS:
        return
    if not _SOUNDS:
        _SOUNDS["start"] = _make_chime([(659, 0.16), (880, 0.28)])                     # E5 -> A5
        _SOUNDS["pause"] = _make_chime([(880, 0.16), (659, 0.28)])                     # A5 -> E5
        _SOUNDS["alert"] = _make_chime([(880, 0.18), (1109, 0.18), (1319, 0.34),
                                        (880, 0.18), (1109, 0.18), (1319, 0.40)], gap=0.06)

    def _play(data):
        try:
            import winsound
            winsound.PlaySound(data, winsound.SND_MEMORY)
        except Exception:
            pass

    threading.Thread(target=_play, args=(_SOUNDS[name],), daemon=True).start()


def notify_bag_full(body):
    """Alert chime + a topmost message box, without blocking the script."""
    play_sound("alert")

    def _popup():
        try:
            MB_OK, MB_ICONWARNING, MB_SETFOREGROUND, MB_TOPMOST = 0x0, 0x30, 0x10000, 0x40000
            ctypes.windll.user32.MessageBoxW(
                None, body, t("popup_title"), MB_OK | MB_ICONWARNING | MB_SETFOREGROUND | MB_TOPMOST)
        except Exception:
            pass

    if NOTIFY_POPUP:
        threading.Thread(target=_popup, daemon=True).start()


# ---------------------------------------------------------------------------
# Foreground window check
# ---------------------------------------------------------------------------
if os.name == "nt":
    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _foreground_exe_and_title():
    """Return (process name, window title) of the foreground window."""
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return "", ""
    title_buf = ctypes.create_unicode_buffer(512)
    _user32.GetWindowTextW(hwnd, title_buf, 512)
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    exe = ""
    h = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if h:
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if _kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                exe = os.path.basename(buf.value).lower()
        finally:
            _kernel32.CloseHandle(h)
    return exe, title_buf.value


def vrchat_active():
    """True if VRChat is the foreground window."""
    if not FOCUS_GUARD or os.name != "nt":
        return True
    exe, title = _foreground_exe_and_title()
    if exe:
        return exe == VRCHAT_EXE
    return title == "VRChat"  # fallback when the process name is not available


def stop_because_unfocused():
    """VRChat left the foreground: pause now (same as F9). Never resumes on its own."""
    if not running.is_set():
        return
    running.clear()
    fishing_started.clear()
    if DEBUG:
        print()
    log(t("unfocused_1"))
    log(t("unfocused_2"))
    play_sound("pause")


def safe_click():
    """Click only if VRChat is still in front; otherwise pause. Returns True if clicked."""
    if not running.is_set():
        return False
    if not vrchat_active():
        stop_because_unfocused()
        return False
    click()
    return True


def focus_watchdog():
    """Every 0.1 s: once fishing has started, pause as soon as VRChat leaves the foreground."""
    while not quitting.is_set():
        if running.is_set() and fishing_started.is_set() and not vrchat_active():
            stop_because_unfocused()
        time.sleep(0.1)


# ---------------------------------------------------------------------------
# Input / screen helpers
# ---------------------------------------------------------------------------
def new_sct():
    # newer mss uses mss.MSS, older uses mss.mss
    return mss.MSS() if hasattr(mss, "MSS") else mss.mss()


def click():
    """Left click at the current cursor position (VRChat locks it to the center)."""
    pydirectinput.mouseDown()
    time.sleep(CLICK_HOLD)
    pydirectinput.mouseUp()


def wait(seconds):
    """Sleep that stops early on pause/quit. Returns False if interrupted."""
    end = time.time() + seconds
    while time.time() < end:
        if quitting.is_set() or not running.is_set():
            return False
        time.sleep(0.05)
    return True


def yellow_mask(sct, reg):
    """Binary mask of "!!"-yellow pixels in the region."""
    img = np.ascontiguousarray(np.asarray(sct.grab(reg))[:, :, :3])
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, YELLOW_LOWER, YELLOW_UPPER)


_GROW_KERNEL = np.ones((7, 7), np.uint8)


def grow(mask):
    """Slightly enlarge the baseline mask so tiny shakes of existing yellow things are ignored."""
    return cv2.dilate(mask, _GROW_KERNEL)


def _bang_marks(new_mask):
    """
    Find "!" marks in the mask of NEW yellow pixels.
    A "!" = a tall, narrow, solid bar with a small solid dot just below it.
    A real "!!" = two such bars with the same height, tops aligned, side by side.
    Returns how many "!" form a valid "!!" (2), a single "!" (1), or nothing (0).
    """
    n, _, st, _ = cv2.connectedComponentsWithStats(new_mask, connectivity=8)
    comps = [tuple(int(v) for v in st[i]) for i in range(1, n)]
    bars = [c for c in comps
            if c[4] >= MIN_BAR_PIXELS and c[3] >= c[2] * BAR_MIN_ASPECT and c[4] >= c[2] * c[3] * BAR_MIN_FILL]

    def has_dot(bar):
        x, y, w, h, _a = bar
        for c in comps:
            if c == bar:
                continue
            dx, dy, dw, dh, da = c
            if not (y + h - 1 <= dy <= y + h + 0.35 * h):          # just below the bar
                continue
            if not (0.4 * w <= dw <= 1.6 * w and dh <= 0.45 * h):  # dot-sized
                continue
            if dx + dw < x - 0.3 * w or dx > x + w + 0.3 * w:      # under the bar
                continue
            if da < dw * dh * 0.45:                                 # solid
                continue
            return True
        return False

    if MIN_BARS <= 1:
        return 1 if any(has_dot(b) for b in bars) else 0
    for i in range(len(bars)):
        for j in range(i + 1, len(bars)):
            a_, b_ = bars[i], bars[j]
            if min(a_[3], b_[3]) < 0.75 * max(a_[3], b_[3]):        # same height
                continue
            if abs(a_[1] - b_[1]) > 0.25 * max(a_[3], b_[3]):        # tops aligned
                continue
            wavg = (a_[2] + b_[2]) / 2
            dist = abs((a_[0] + a_[2] / 2) - (b_[0] + b_[2] / 2))
            if not (0.9 * wavg <= dist <= 3.5 * wavg):               # side by side, close together
                continue
            if has_dot(a_) or has_dot(b_):
                return 2
    return 0


def find_new_bars(mask_now, base_grown):
    """
    Look only at yellow that was NOT there right after casting, and look for a real "!!".
    Returns (number of "!" found: 2 = "!!", number of new yellow pixels).
    """
    new = cv2.bitwise_and(mask_now, cv2.bitwise_not(base_grown))
    return _bang_marks(new), int(cv2.countNonZero(new))


def auto_region(sct):
    """The default search area: a large part of the main screen."""
    mon = sct.monitors[1]
    l, t_, r, b = SEARCH_AREA
    return {
        "left": mon["left"] + int(mon["width"] * l),
        "top": mon["top"] + int(mon["height"] * t_),
        "width": max(1, int(mon["width"] * (r - l))),
        "height": max(1, int(mon["height"] * (b - t_))),
    }


# ---------------------------------------------------------------------------
# "Bag full!" message detector (English / Chinese / Japanese game text)
#   EN: Bag full! Sell to Libby to keep fishing.
#   ZH: 背包满了！卖给 Libby 才能继续钓鱼。
#   JA: バッグがいっぱい！Libbyに売ってから釣りを続けよう。
# How it works:
#   1) find lines of white text on screen (any size)
#   2) compare each line with the saved shape of the FIRST LINE of each message
# ---------------------------------------------------------------------------
_BAG_FULL_TEMPLATES_B64 = {
    "en": "iVBORw0KGgoAAAANSUhEUgAAALoAAAANCAAAAAA7qivgAAABlUlEQVRIDb3BUW4bBhAFMc79D/26ktzKcWA4H0HJ5uSrkac1Tc6cvKzJb5anCZPvTb418rL8rjn5auRpaMI85GVNzuRtOWvC5LPJ2+Q7o8nDcpbPWky+mLwMTZi8rcmZvC1nTZh8NnmbfGcyeVjO8lnTaMicMDRZQxOGMGRNGBrysJw1p3nJhKEhZ5qGDBlyhqahIWtOc9KcLNOcnNFkTWty5mROa3JG0+QsZ03znyZnNE3O0JzmoTk5ozUt89Sc5qTJNE+xnMlkTWvyMh9akzNZLGc5azJkaHImiwkj89ZiOZM1NBlahkyaWPMUy5lM1rQmH+alNTmTxXKWsyZDppGHyWLCyHwWy5ks85ChZcikeWiypsmZTNO0JsxT0zTkjKbJWaM1zck08jCZJmdoMmTI5EzWNGRomdO05qF5C5N5aU3OnMxpyJkPOXNac5qTkafRkDNNQ4bm5GGyhiZDyzSn5Vdr+dfEtCZPy5lYlj8z+d5yFtPykyH5bE7+vsmfmPxkHpJfDPn7Jn9i8qMh8n+Y/HX/ACjqIxuiY5UPAAAAAElFTkSuQmCC",
    "zh": "iVBORw0KGgoAAAANSUhEUgAAAOIAAAAVCAAAAAB+7G2qAAACuUlEQVRYCc3BC5IkVwFFMZ39L/rysrJ+bQ/hMeAIpFyWb8sfLZbftvz3lt+0HJOH5bIcOUaTl8nbhGny2yYvEyZ/z8jDhMlttJg8TJg8TJgcmUtzyTHyNt8yX8LIl/kII4z8LSMPQyYTJqNpYjK3mEuTI3NpLjnmLcyXzJcw8mU+woQhf8vIZS7NJUzmFiZzi/lSLtPQwnzkWEyTb0MY+TIfMcQc+R3zQ/PQHGFac4tpYXLMDzFHExOT2+Qyb3kZcpl8zJeYptHIb5gfmpdYTPMU5g/CPDUPzUPmKRPLvOVpyMPkY741P+SvzQ8NGWKab5lvmVuYMpnMpXnJZIhp8jbyNPmYL5kfckwuk2PyZ0Me5q81TZN5iinMW6x5yMRoXnKbvEy+zUMj80OOCUOOyZ/Mkcs8NJcMzVOGzC1MRkxh3nJMTCbHmpfcJi+TL3PLckx+mjCXGPmjOXKZmKcYTYYwmUvLMTIyhXnLMQ+ZHGtomtwmL5MvQ5PbfMllwtyah0yeRpPLPMViHpoj5miaMLdGU5i3HPOQyTEfuU1eJh/zrfmWy4T5gya3kcllnhoyb03zQ3PLNIV5yzFvOeYjt8mvzbfmaMTkMmHIHM0tDyMml4m5xdBcmobmJUyOaQrzlmNyzBHzJbfJr823XIaYXCYMmSNzyWUIk8u85Wlo8jAfYfIwCvOWY/I0mebSyG3yMvlpHnKZh5hcJgyZo3nIMeSYXOYpLOaSyTFH5shlyDEJI5fJMXKbRqPJ5DZ5mXybt8y3XObPMnKZXCaXyRwxzQ8NMRphjhyTHBOGXOaj0eQYOebIy+RjLmFoyNxymS/NEZOPOXKZ5q0R89TEECOGmCM5Jgy5zFssk2PkmCO/NuQ2eRgZ+fcmH3PkMo3mIb8yckxMjiHynxj5Hxv5J+T/xeQfkf8Xk3/EvwCIXIcjrXfUygAAAABJRU5ErkJggg==",
    "ja": "iVBORw0KGgoAAAANSUhEUgAAAOgAAAAUCAAAAACiki7GAAACmElEQVRYCdXBWXJcBwIEMeT9D13zlt4oMUZ0yD8G8nOTT5N/YuRfN/JneRryrYk55DDCkB9bQ/7G5Fcjf5anOeQ7I4YcRhjyR5PTaPKbyQ9N3uaLfG9OYTIN+c6EIYcRhoxclu9MTnPK5LJcJj80mVvmi/xiPoTJaPnWPOQyYYSR08jvRk5ziMlp5DT5mZG55Tb53nwIE5OXyds8xDw1YeQy+d1oHsLkMjlNfmbCnMK85TcTRggTI6fJxOQ0woh5asTIZeRhyGkyD2FyGTlMXiaXCZO3yad5y9OQp5FDmDA5jSYmh5HDCHPIaMLkNjnNQ5hcJqfJbXKYvEyYJkzeJl/MW05zy8PkFCOMnCaTCSOnyW1iGjG5TZiXMLlMTpPb5DB5mTBNmLxNPsynmLdcJpcYOUxOk8nEkMPIZcRkYnKbMOQwYnKZnCa3ESYvE6Yhc2gymXyYTzHkMHKZXGJympxGGHkbuUyYTEwsjLDcJkZOk9PEwgiTlwnTHJpbJiPLw2QymbDcJpfJJSankdNymLyN3CZMLhMTJh8mhswhp4kJEyYvE6b51Mho8jCZTCYfJpfJJSOXycvIy5DbhMllZMLkbcTIXHIYmTD5xYRpMmQuMZq8jUy+GrlMLhm5jDyMvAy5jRi5TSNMXkYYjQxhNMKEycuEOWTINMRo8jYxmbyM3EZOjdxGbkOehjxMy+RhDvliTmE0MYcwh7xMXuYbjTCZhzBiMrnMJQ9ziEYeJpchD3PIw2gOeRryYS45jObShDnkZfIyn5pTI0zMLUPMJac55W0OyfK0XIY8DXkazSEvky+G3CZzyNPkbXmbW0PWxAiT03IYcphTTkO+GJFvTD4sf2H5a5PfTU5zyP+X/4CRv5T/gMnf+h99dHkhhbnADQAAAABJRU5ErkJggg==",
}
_BAG_TEMPLATES = {}
for _k, _v in _BAG_FULL_TEMPLATES_B64.items():
    _img = cv2.imdecode(np.frombuffer(base64.b64decode(_v), np.uint8), cv2.IMREAD_GRAYSCALE)
    _BAG_TEMPLATES[_k] = (_img, _img.shape[1] / _img.shape[0], cv2.countNonZero(_img) / _img.size)


def white_text_mask(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (0, 0, 150), (180, 80, 255))


def _text_line_boxes(mask):
    boxes = set()
    for kw in (3, 5, 9, 15, 25):   # different gaps between words/characters, for different text sizes
        merged = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_RECT, (kw, 3)))
        n, _, st, _ = cv2.connectedComponentsWithStats(merged, 8)
        for i in range(1, n):
            x, y, w, h, _a = st[i]
            if 7 <= h <= 150 and w >= 3 * h:
                boxes.add((int(x), int(y), int(w), int(h)))
    return boxes


def _line_score(mask, box, tmpl, nseg=3):
    """
    Compare one text line with a template.
    1) find the best position/size for the whole line
    2) at that position, every one of `nseg` parts must ALSO match on its own
       (texts in the same game font, e.g. "Rare Huge ... Fish 9.3 kg", look similar as a whole
        but differ in at least one part)
    Returns (score, (center_x, center_y, height)) in mask coordinates.
    """
    x, y, w, h = box
    m = int(h * 0.6) + 4
    x0, y0 = max(0, x - m), max(0, y - m)
    roi = cv2.GaussianBlur(mask[y0:y + h + m, x0:x + w + m], (3, 3), 0)
    base = w / tmpl.shape[1]
    best = (0.0, None, None)
    for f in (0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15):
        tw = max(8, int(tmpl.shape[1] * base * f))
        th = max(4, int(tmpl.shape[0] * base * f))
        if tw >= roi.shape[1] or th >= roi.shape[0]:
            continue
        tt = cv2.GaussianBlur(cv2.resize(tmpl, (tw, th), interpolation=cv2.INTER_AREA), (3, 3), 0)
        r = np.nan_to_num(cv2.matchTemplate(roi, tt, cv2.TM_CCOEFF_NORMED))
        _, mv, _, ml = cv2.minMaxLoc(r)
        if mv > best[0]:
            best = (float(mv), tt, ml)
    overall, tt, ml = best
    if tt is None:
        return 0.0, None
    th, tw = tt.shape
    score = overall
    for i in range(nseg):
        a_, b_ = int(tw * i / nseg), int(tw * (i + 1) / nseg)
        seg = tt[:, a_:b_]
        sh = max(1, int(tw * 0.04))
        xa, xb = max(0, ml[0] + a_ - sh), min(roi.shape[1], ml[0] + b_ + sh)
        ya, yb = max(0, ml[1] - 2), min(roi.shape[0], ml[1] + th + 2)
        area = roi[ya:yb, xa:xb]
        if area.shape[0] < seg.shape[0] or area.shape[1] < seg.shape[1]:
            return 0.0, None
        score = min(score, float(np.nan_to_num(cv2.matchTemplate(area, seg, cv2.TM_CCOEFF_NORMED)).max()))
    where = (x0 + ml[0] + tw / 2, y0 + ml[1] + th / 2, th)
    return score, where


def bag_full_score(img):
    """
    How much something on screen looks like the "Bag full!" message (any of the 3 languages).
    Returns (score 0..1, (center_x, center_y, height) of the best match or None).
    """
    mask = white_text_mask(img)
    best, where = 0.0, None
    for box in _text_line_boxes(mask):
        x, y, w, h = box
        ys, xs = np.nonzero(mask[y:y + h, x:x + w])
        if len(xs) == 0 or ys.max() - ys.min() + 1 < 8:      # real text lines are at least 8 px tall
            continue
        fill = len(xs) / ((xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1))
        for tmpl, t_aspect, t_fill in _BAG_TEMPLATES.values():
            if not (t_aspect * 0.6 <= w / h <= t_aspect * 1.6):  # line shape must be similar
                continue
            if not (t_fill * 0.4 <= fill <= t_fill * 2.0):        # amount of "ink" must be similar
                continue
            sc, wh = _line_score(mask, box, tmpl)
            if sc > best:
                best, where = sc, wh
    return best, where


class BagFullWatcher:
    """
    Looks for the "Bag full!" message ONLY right after a cast, because that is when the game shows it
    (you try to cast, but can't). Other floating texts, like the "you caught a ..." message after a
    catch, appear BEFORE the next cast, so anything already on screen before the cast is ignored.
    """

    def __init__(self, sct):
        self.sct = sct
        self.reset()

    def reset(self):
        self.last = 0.0
        self.hits = 0
        self.before = 0.0     # score just before the cast click
        self.peak = 0.0       # highest score seen after the cast
        self.score = 0.0      # latest score
        self.where = None     # position of the last match

    def _score_now(self):
        img = np.ascontiguousarray(np.asarray(self.sct.grab(self.sct.monitors[1]))[:, :, :3])
        return bag_full_score(img)

    def before_cast(self):
        """Call right before clicking to cast."""
        self.reset()
        if BAG_FULL_CHECK:
            self.before, _ = self._score_now()

    def seen(self):
        """
        True once the message NEWLY appeared after the cast, and was found
        2 checks in a row at the SAME place (floating texts like the caught-fish text move, so they fail).
        """
        if not BAG_FULL_CHECK or time.time() - self.last < BAG_FULL_INTERVAL:
            return False
        self.last = time.time()
        self.score, where = self._score_now()
        self.peak = max(self.peak, self.score)
        is_new = self.before < BAG_FULL_MATCH          # it was NOT already on screen before the cast
        if self.score >= BAG_FULL_MATCH and is_new and where is not None:
            if self.hits and self.where is not None:
                dx, dy = abs(where[0] - self.where[0]), abs(where[1] - self.where[1])
                still = max(dx, dy) <= max(2.0, BAG_FULL_MAX_MOVE * where[2])
                self.hits = self.hits + 1 if still else 1
            else:
                self.hits = 1
            self.where = where
        else:
            self.hits = 0
            self.where = None
        return self.hits >= 2


# ---------------------------------------------------------------------------
# Detection area
# ---------------------------------------------------------------------------
def load_region():
    global region
    if os.path.exists(REGION_FILE):
        with open(REGION_FILE, encoding="utf-8") as f:
            region = json.load(f)
        log(t("mode_custom", region=region))
    else:
        log(t("mode_auto"))


def clear_region():
    global region
    with region_lock:
        region = None
    if os.path.exists(REGION_FILE):
        os.remove(REGION_FILE)
    log(t("region_cleared"))


def select_region():
    global region
    with new_sct() as sct:
        mon = sct.monitors[1]  # primary monitor
        shot = np.ascontiguousarray(np.asarray(sct.grab(mon))[:, :, :3])
    h, w = shot.shape[:2]
    scale = min(1.0, 1600 / w, 900 / h)
    view = cv2.resize(shot, (int(w * scale), int(h * scale))) if scale < 1 else shot

    # OpenCV window titles can't show Chinese/Japanese, so this one stays in English
    win = "Select area around bobber and !! - drag, then Enter (c = cancel)"
    x, y, rw, rh = cv2.selectROI(win, view, showCrosshair=True, fromCenter=False)
    cv2.destroyWindow(win)
    cv2.waitKey(1)
    if rw == 0 or rh == 0:
        log(t("region_cancel"))
        return

    new = {
        "left": mon["left"] + int(x / scale),
        "top": mon["top"] + int(y / scale),
        "width": max(1, int(rw / scale)),
        "height": max(1, int(rh / scale)),
    }
    with region_lock:
        region = new
    with open(REGION_FILE, "w", encoding="utf-8") as f:
        json.dump(new, f)
    log(t("region_saved", region=new))
    log(t("region_next"))


# ---------------------------------------------------------------------------
# Main fishing loop
# ---------------------------------------------------------------------------
def fishing_loop():
    caught = 0
    no_bite_streak = 0  # timeouts in a row without "!!"
    with new_sct() as sct:
        bag = BagFullWatcher(sct)

        def pause_bag_full():
            """The "Bag full!" message is on screen: pause WITHOUT clicking."""
            running.clear()
            fishing_started.clear()
            if DEBUG:
                print()
            log(t("bag_full_seen") + f"  ({bag.score:.2f} / {BAG_FULL_MATCH:.2f})")
            log(t("bag_full_seen_2"))
            notify_bag_full(t("popup_body_seen"))
            bag.reset()

        def wait_watching_bag(seconds):
            """Like wait(), but also watches for "Bag full!". Returns False if paused/quit."""
            end = time.time() + seconds
            while time.time() < end:
                if quitting.is_set() or not running.is_set():
                    return False
                if bag.seen():
                    pause_bag_full()
                    return False
                time.sleep(0.05)
            return True

        while not quitting.is_set():
            if not running.is_set():
                time.sleep(0.1)
                continue
            with region_lock:
                reg = dict(region) if region else None
            if reg is None:
                reg = auto_region(sct)

            # 0. F9 pressed while VRChat is not in front: wait for it before starting
            if not fishing_started.is_set():
                if not vrchat_active():
                    log(t("waiting_focus"))
                    while running.is_set() and not quitting.is_set() and not vrchat_active():
                        time.sleep(0.1)
                    if not running.is_set() or quitting.is_set():
                        continue
                    time.sleep(REFOCUS_DELAY)
                    if not running.is_set() or not vrchat_active():
                        continue
                fishing_started.set()  # from here on, leaving VRChat pauses the script
                no_bite_streak = 0     # fresh start after F9
                bag.reset()

            # 1. Cast
            bag.before_cast()
            log(t("cast"))
            if not safe_click():
                continue
            # If the bag is full, the game shows "Bag full!" right after trying to cast
            if not wait_watching_bag(SETTLE_AFTER_CAST):
                continue
            if DEBUG and BAG_FULL_CHECK:
                log(t("bag_check_debug", before=f"{bag.before:.2f}", peak=f"{bag.peak:.2f}",
                      need=f"{BAG_FULL_MATCH:.2f}"))

            # 2. Record the usual yellow pixel count, then wait for "!!"
            if not vrchat_active():
                stop_because_unfocused()
                continue
            # Yellow that is already on screen right after casting (signs, lights...) is ignored
            base_grown = grow(yellow_mask(sct, reg))
            log(t("waiting_bite"))

            start = time.time()
            hits = 0
            bars = 0
            bitten = False
            while running.is_set() and not quitting.is_set():
                if not vrchat_active():
                    stop_because_unfocused()
                    break
                bars, px = find_new_bars(yellow_mask(sct, reg), base_grown)
                if DEBUG:
                    print("\r" + t("debug_line", px=px, bars=bars, need=MIN_BARS), end="", flush=True)
                hits = hits + 1 if bars >= MIN_BARS else 0
                if hits >= CONFIRM_FRAMES:
                    bitten = True
                    break
                if time.time() - start > BITE_TIMEOUT:
                    break
                time.sleep(CHECK_INTERVAL)
            if DEBUG and running.is_set():
                print()
            if quitting.is_set() or not running.is_set():
                continue

            if bitten:
                # 3. Reel in
                no_bite_streak = 0
                log(t("bite", bars=bars))
                if not safe_click():
                    continue
                if not wait(DELAY_AFTER_HOOK):
                    continue
                # 4. Store in bag
                if not safe_click():
                    continue
                log(t("stored"))
                caught += 1
                log(t("caught", count=caught))
                if not wait(DELAY_AFTER_STORE):
                    continue
            else:
                no_bite_streak += 1
                if NO_BITE_STOP_COUNT and no_bite_streak >= NO_BITE_STOP_COUNT:
                    # Probably the bag is full: pause WITHOUT clicking (rod state is unknown)
                    minutes = max(1, round(BITE_TIMEOUT * no_bite_streak / 60))
                    running.clear()
                    fishing_started.clear()
                    log(t("bag_full_1", count=no_bite_streak, minutes=minutes))
                    log(t("bag_full_2"))
                    notify_bag_full(t("popup_body", count=no_bite_streak, minutes=minutes))
                    no_bite_streak = 0
                    continue
                log(t("timeout", count=no_bite_streak))
                if not safe_click():
                    continue
                if not wait(DELAY_AFTER_HOOK):
                    continue


# ---------------------------------------------------------------------------
# Hotkeys and startup
# ---------------------------------------------------------------------------
def on_press(key):
    if key == keyboard.Key.f8:
        commands.put("select")
    elif key == keyboard.Key.f7:
        commands.put("clear")
    elif key == keyboard.Key.f9:
        if running.is_set():
            running.clear()
            fishing_started.clear()
            log(t("paused"))
            play_sound("pause")
        else:
            fishing_started.clear()
            running.set()
            log(t("started"))
            play_sound("start")
    elif key == keyboard.Key.f10:
        commands.put("quit")


def main():
    # Use real pixel coordinates (avoids offsets with 125%/150% Windows scaling)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    print(t("intro"))
    load_region()
    threading.Thread(target=fishing_loop, daemon=True).start()
    threading.Thread(target=focus_watchdog, daemon=True).start()
    listener = keyboard.Listener(on_press=on_press)
    listener.start()

    try:
        while True:
            try:
                cmd = commands.get(timeout=0.2)
            except queue.Empty:
                continue
            if cmd == "select":
                running.clear()
                fishing_started.clear()
                select_region()
            elif cmd == "clear":
                clear_region()
            elif cmd == "quit":
                break
    except KeyboardInterrupt:
        pass
    finally:
        quitting.set()
        running.clear()
        listener.stop()
        log(t("quit"))


if __name__ == "__main__":
    main()
