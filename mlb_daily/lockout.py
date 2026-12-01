"""首頁「封館計數」區塊：依 settings/lockout.json 的起訖日決定是否顯示，天數以台北日期計算。"""

import json
import sys
from datetime import date, datetime

from . import htmlutil, timeutil
from .config import LOCKOUT_PATH

TALLY_GROUP_SVG = (
    '<svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><g fill="none" stroke="#a3a9b3" '
    'stroke-width="2.5" stroke-linecap="round">'
    '<path d="M5 4v26M12 4v26M19 4v26M26 4v26M1 26L33 8"/></g></svg>'
)
ICICLE_SVG = (
    '<svg class="lockout-ice" viewBox="0 0 640 14" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
    '<path d="M0 0 H640 L632 0 L626 12 L618 0 L600 0 L596 8 L590 0 L560 0 L553 14 L546 0 L500 0 L496 7 L491 0 '
    'L430 0 L424 11 L417 0 L360 0 L356 6 L351 0 L290 0 L283 13 L276 0 L220 0 L216 8 L211 0 L150 0 L144 12 '
    'L137 0 L80 0 L76 6 L71 0 L30 0 L24 10 L18 0 Z" fill="#9fd3ee" opacity="0.85"/></svg>'
)
ART_ALT = "戴紅色球帽的球迷坐在鐵窗後流淚，舉著寫有還我棒球的牌子，身旁有一顆被冰封的棒球"


def _parse_day(value):
    if not isinstance(value, str):
        raise ValueError(f"日期格式不符：{value!r}")
    return datetime.strptime(value, "%Y-%m-%d").date()


def load_lockout(path=None):
    """讀 settings/lockout.json，回傳 {"start": date, "end": date|None, "note": str}；
    檔案不存在、JSON 錯誤或日期格式不符時印警告並回傳 None。"""
    path = path or LOCKOUT_PATH
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("最外層不是物件")
        start = _parse_day(data.get("start"))
        end = _parse_day(data["end"]) if data.get("end") is not None else None
        note = data.get("note") or ""
        if not isinstance(note, str):
            raise ValueError("note 不是字串")
    except (OSError, ValueError, TypeError) as e:
        print(f"Warning: 無法讀取封館設定 {path}（{type(e).__name__}: {e}），封館區塊不顯示。", file=sys.stderr)
        return None
    return {"start": start, "end": end, "note": note}


def lockout_day(today, cfg):
    """封館第幾天（start 當天為第 1 天）；尚未開始、已結束（today >= end）或無設定時為 None。"""
    if not cfg:
        return None
    if isinstance(today, datetime):
        today = today.date()
    if today < cfg["start"] or (cfg["end"] is not None and today >= cfg["end"]):
        return None
    return (today - cfg["start"]).days + 1


def _tally_html(days):
    groups, rest = divmod(days, 5)
    parts = [TALLY_GROUP_SVG] * groups
    if rest:
        lines = "".join(f"M{5 + 7 * i} 4v26" for i in range(rest))
        parts.append('<svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><g fill="none" '
                     f'stroke="#a3a9b3" stroke-width="2.5" stroke-linecap="round"><path d="{lines}"/></g></svg>')
    return f'<div class="lockout-tally" role="img" aria-label="已刻 {days} 天">{"".join(parts)}</div>'


def render_lockout(today=None, path=None):
    """封館區塊 HTML；不在封館期間或設定無效時回傳空字串。"""
    if today is None:
        today = timeutil.get_taipei_now().date()
    cfg = load_lockout(path)
    days = lockout_day(today, cfg)
    if days is None:
        return ""
    start_iso = cfg["start"].isoformat()
    note = f'\n        <p class="lockout-note">{htmlutil.esc(cfg["note"])}</p>' if cfg["note"] else ""
    return f"""  <section class="section lockout" aria-labelledby="lockout-h">
    <div class="section-head"><h2 id="lockout-h">大聯盟封館中</h2><span class="count">勞資協議到期</span></div>
    <div class="lockout-wrap">
      {ICICLE_SVG}
      <div class="lockout-card">
        <div class="lockout-main">
          <div class="lockout-lbl">封館第</div>
          <div class="lockout-days"><span class="lockout-num">{days}</span><span class="lockout-unit">天</span></div>
          {_tally_html(days)}
          <p class="lockout-desc">自 <time datetime="{start_iso}">{start_iso}</time> 起。40 人名單凍結，自由球員簽約、交易與入札交涉暫停。</p>{note}
        </div>
        <div class="lockout-art">
          <img src="assets/lockout.webp" width="600" height="600" loading="lazy" alt="{ART_ALT}">
          <span class="lockout-sign" aria-hidden="true">還我棒球</span>
          <img class="lockout-bar" src="assets/lockout.webp" width="600" height="600" alt="" aria-hidden="true">
        </div>
      </div>
    </div>
  </section>"""
