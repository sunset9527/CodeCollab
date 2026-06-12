"""
自然语言解析模块
将用户输入的简短文本解析为任务标题、截止日期、优先级和标签
支持中文常见表达，如：
- "明天下午3点开会 p1"
- "周五买菜 #个人"
- "下周三提交报告 p2"
"""
import re
from datetime import datetime, date, time, timedelta
from typing import Dict, List, Optional

# 星期映射
WEEKDAYS_CN = {
    "周一": 0, "周二": 1, "周三": 2, "周四": 3, "周五": 4, "周六": 5, "周日": 6,
    "星期一": 0, "星期二": 1, "星期三": 2, "星期四": 3, "星期五": 4, "星期六": 5, "星期天": 6,
}
WEEKDAYS_EN = {
    "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
}


def parse_natural_language(raw_text: str) -> Dict:
    """
    解析自然语言输入，提取标题、日期、时间和优先级
    """
    if not raw_text:
        return {}

    text = raw_text.strip()
    result: Dict = {
        "title": None,
        "due_date": None,
        "due_time": None,
        "priority": None,
        "tags": [],
    }

    # 1. 提取优先级 p1/p2/p3
    priority_match = re.search(r'\b(p[1-3])\b', text, flags=re.IGNORECASE)
    if priority_match:
        result["priority"] = priority_match.group(1).lower()
        text = text[:priority_match.start()] + text[priority_match.end():]

    # 2. 提取标签 #tag1 #tag2
    tags = re.findall(r'#([\u4e00-\u9fa5a-zA-Z0-9_]+)', text)
    if tags:
        result["tags"].extend(tags)
        for tag in tags:
            text = text.replace(f"#{tag}", "").strip()

    # 3. 解析日期和时间
    # 尝试常见模式
    date_obj, time_obj, remaining_text = _parse_datetime(text)
    if remaining_text is not None:
        text = remaining_text.strip()
    if date_obj:
        result["due_date"] = date_obj
    if time_obj:
        result["due_time"] = time_obj

    # 4. 剩余部分作为标题，去除多余空格
    title = text.strip()
    if title:
        result["title"] = title
    else:
        # 如果没剩下文字，尝试用原始文本的前半段作为标题
        original_clean = re.sub(r'#\S+', '', raw_text).strip()
        original_clean = re.sub(r'\bp[1-3]\b', '', original_clean, flags=re.IGNORECASE).strip()
        if original_clean:
            result["title"] = original_clean

    return result


def _parse_datetime(text: str):
    """解析文本中的日期和时间，返回 (date, time, remaining_text)"""
    remaining = text
    parsed_date = None
    parsed_time = None

    # 相对日期
    today = date.today()
    relative_patterns = [
        # 中文
        (r'(今天)', lambda: (today, None)),
        (r'(明天)', lambda: (today + timedelta(days=1), None)),
        (r'(后天)', lambda: (today + timedelta(days=2), None)),
        # 英文
        (r'\b(today)\b', lambda: (today, None)),
        (r'\b(tomorrow)\b', lambda: (today + timedelta(days=1), None)),
        (r'\b(day after tomorrow)\b', lambda: (today + timedelta(days=2), None)),
    ]
    for pattern, func in relative_patterns:
        match = re.search(pattern, remaining, re.IGNORECASE)
        if match:
            parsed_date, _ = func()
            remaining = remaining[:match.start()] + remaining[match.end():]
            break

    # 星期几
    if not parsed_date:
        for week_dict in (WEEKDAYS_CN, WEEKDAYS_EN):
            for week_str, weekday_num in week_dict.items():
                pattern = re.escape(week_str)
                if re.search(pattern, remaining, re.IGNORECASE):
                    # 计算下一个该星期几的日期
                    current_weekday = today.weekday()
                    days_ahead = (weekday_num - current_weekday) % 7
                    if days_ahead == 0:
                        days_ahead = 7  # 下个星期
                    parsed_date = today + timedelta(days=days_ahead)
                    remaining = re.sub(pattern, '', remaining, count=1, flags=re.IGNORECASE)
                    break
            if parsed_date:
                break

    # 具体日期格式：YYYY-MM-DD, YYYY/MM/DD, MM-DD, MM/DD
    date_patterns = [
        (r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})', lambda y,m,d: date(int(y), int(m), int(d))),
        (r'(\d{1,2})[-/](\d{1,2})', lambda m,d: date(today.year, int(m), int(d))),
    ]
    if not parsed_date:
        for pat, func in date_patterns:
            match = re.search(pat, remaining)
            if match:
                try:
                    parsed_date = func(*match.groups())
                    remaining = remaining[:match.start()] + remaining[match.end():]
                    break
                except ValueError:
                    pass

    # 解析时间
    time_patterns = [
        (r'(上午|下午|晚上)?\s*(\d{1,2}):(\d{2})', _handle_colon_time),
        (r'(上午|下午|晚上)?\s*(\d{1,2})点(\d{2})?分?', _handle_cn_time),
        (r'(\d{1,2})\s*(am|pm)', _handle_en_time),
    ]
    for pat, handler in time_patterns:
        match = re.search(pat, remaining, re.IGNORECASE)
        if match:
            parsed_time = handler(match)
            if parsed_time:
                remaining = remaining[:match.start()] + remaining[match.end():]
                break

    return parsed_date, parsed_time, remaining


def _handle_colon_time(match) -> Optional[time]:
    period = match.group(1)
    hour = int(match.group(2))
    minute = int(match.group(3))
    return _adjust_hour(hour, minute, period)

def _handle_cn_time(match) -> Optional[time]:
    period = match.group(1)
    hour = int(match.group(2))
    minute = int(match.group(3)) if match.group(3) else 0
    return _adjust_hour(hour, minute, period)

def _handle_en_time(match) -> Optional[time]:
    hour = int(match.group(1))
    ampm = match.group(2).lower()
    return _adjust_hour(hour, 0, ampm)

def _adjust_hour(hour: int, minute: int, period: Optional[str]) -> time:
    """根据上下午/am/pm调整小时"""
    if period in ("下午", "晚上", "pm") and hour != 12:
        hour += 12
    elif period in ("上午", "am") and hour == 12:
        hour = 0
    # 简单处理晚上 (晚上应该 >=18)
    if period == "晚上" and hour < 18:
        hour += 12
    return time(hour, minute)