# 支持3种格式：openCode、K、periods+num 获取与解析
# json文件：K格式原始保存；openCode / periods+num 解析后保存为K格式
# 格式一：{"k":"101,21,33,32,22,28,14,25,102,09,18,四,21:30:00,2022","t":"1000","tool":"#492130#com","url":"","lhc":"","ok":"0"}
# 格式二：[{"expect":"2025101","openTime":"2025-09-16 21:32:32","type":"9","openCode":"21,33,32,22,28,14,25",
# 格式三：{"periods":"365","num":"34,46,19,44,30,09,35","nextperiods":"001","nexttime":"..."}

import requests
import json
import time
import re
import os
import random
from datetime import datetime, timedelta
import logging
import sys
import signal

# 配置日志
log_file = os.path.abspath("lottery.log")
SEPARATOR = "================= 日志内容结束 =================\n"
# 保留最近5次运行日志
if os.path.exists(log_file):
    with open(log_file, "r", encoding="utf-8") as f:
        content = f.read()
    blocks = content.split(SEPARATOR)
    # 去除空块
    blocks = [b for b in blocks if b.strip()]
    # 日志只保留最后5次运行
    if len(blocks) > 5:
        content = SEPARATOR.join(blocks[-5:]) + SEPARATOR
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(content)
else:
    with open(log_file, "w", encoding="utf-8") as f:
        pass

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

file_handler = logging.FileHandler(log_file, encoding="utf-8")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

# API配置
API_CONFIGS = {
    'hk': {  # 港彩
        'main': 'https://macaumarksix.com/api/hkjc.com',
        'backup': [
            'https://open.macaumarksix.com/api/hkjc.com',
            'https://mnashd213asdhgask.amsndgbaidu.com/asmdasda/xgkj.json',
            'https://154.198.233.78:6777/kj/caiji/hkkj.js',
            'https://154.81.36.17:8335/kj/caiji/hkkj.js',
            'https://154.81.36.8:5935/kj/caiji/hkkj.js',
            'https://154.81.36.18:8925/kj/caiji/hkkj.js',
            'https://156.225.94.42:7625/kj/caiji/hkkj.js',
            'https://156.225.89.155:6825/kj/caiji/hkkj.js',
            'https://156.225.94.15:5395/kj/caiji/hkkj.js',
            'https://156.225.94.25:7395/kj/caiji/hkkj.js',
            'https://156.225.94.30:2255/kj/caiji/hkkj.js',
            'https://156.225.89.149:2285/kj/caiji/hkkj.js',
            'https://156.225.94.47:6523/kj/caiji/hkkj.js',
            'https://156.225.89.140:8255/kj/caiji/hkkj.js',
            'https://156.225.89.144:5576/kj/caiji/hkkj.js',
            'https://45.221.97.29:8775/kj/caiji/hkkj.js',
            'https://45.221.97.23:6165/kj/caiji/hkkj.js',
            'https://156.225.94.20:3335/kj/caiji/hkkj.js',
            'https://kjkj.kj88889.com/bmjg.js',
            'https://001033.com/kj/js/xgjs.asp'
                 
        ]
    },
    'xam': {  # 新澳（历史采集用完整结果接口；live2 为逐号源作备用）
        'main': 'https://macaumarksix.com/api/macaujc2.com',
        'backup': [
            'https://open.macaumarksix.com/api/macaujc2.com',
            'https://macaumarksix.com/api/live2',
            'https://open.macaumarksix.com/api/live2',
            'https://mnashd213asdhgask.amsndgbaidu.com/asmdasda/amksj.json',
            'https://154.198.233.78:6777/kj/caiji/amkj.js',
            'https://154.81.36.17:8335/kj/caiji/amkj.js',
            'https://154.81.36.8:5935/kj/caiji/amkj.js',
            'https://154.81.36.18:8925/kj/caiji/amkj.js',
            'https://156.225.94.42:7625/kj/caiji/amkj.js',
            'https://156.225.89.155:6825/kj/caiji/amkj.js',
            'https://156.225.94.15:5395/kj/caiji/amkj.js',
            'https://156.225.94.25:7395/kj/caiji/amkj.js',
            'https://156.225.94.30:2255/kj/caiji/amkj.js',
            'https://156.225.89.149:2285/kj/caiji/amkj.js',
            'https://156.225.94.47:6523/kj/caiji/amkj.js',
            'https://156.225.89.140:8255/kj/caiji/amkj.js',
            'https://156.225.89.144:5576/kj/caiji/amkj.js',
            'https://45.221.97.29:8775/kj/caiji/amkj.js',
            'https://45.221.97.23:6165/kj/caiji/amkj.js',
            'https://156.225.94.20:3335/kj/caiji/amkj.js', 
            'https://001033.com/kj/js/amjs.asp'
        ]
    },
    'lam': {  # 老澳（主：bmjg.js K格式；备用：lamlhc/48am 的 periods+num）
        'main': 'https://005679.com/2chajian/bmjg.js',
        'backup': [
            'https://kk888-era5d.top/bbs/lamlhc.json',
            'https://zhibo.77kj.vip/kj/data/48am.js'
        ]
    },
    'tc': {  # 台彩
        'main': 'https://49xr.cc/data/xjp.js',
        'backup': [
            'https://api.493210.com/am.js'
        ]
    }
}

# 彩票名称映射
LOTTERY_NAMES = {
    'hk': '港彩',
    'xam': '新澳',
    'lam': '老澳',
    'tc': '快乐8'
}

# 生肖映射表（旧固定表 ≈ 2024 基准；港彩 hkyxh 请用 get_hk_number_zodiac 按年份计算）
ZODIAC_MAPPING = {
    '01': '鼠', '02': '牛', '03': '虎', '04': '兔', '05': '龙', '06': '蛇',
    '07': '马', '08': '羊', '09': '猴', '10': '鸡', '11': '狗', '12': '猪',
    '13': '鼠', '14': '牛', '15': '虎', '16': '兔', '17': '龙', '18': '蛇',
    '19': '马', '20': '羊', '21': '猴', '22': '鸡', '23': '狗', '24': '猪',
    '25': '鼠', '26': '牛', '27': '虎', '28': '兔', '29': '龙', '30': '蛇',
    '31': '马', '32': '羊', '33': '猴', '34': '鸡', '35': '狗', '36': '猪',
    '37': '鼠', '38': '牛', '39': '虎', '40': '兔', '41': '龙', '42': '蛇',
    '43': '马', '44': '羊', '45': '猴', '46': '鸡', '47': '狗', '48': '猪',
    '49': '鼠'
}

DAY_ZODIAC = ['鼠', '牛', '虎', '兔', '龙', '蛇', '马', '羊', '猴', '鸡', '狗', '猪']

# 月循六组：每月 1 号起按日循环 ((day-1) % 6)
YUEXUN_GROUPS = ['鼠牛', '虎兔', '龙蛇', '马羊', '猴鸡', '狗猪']

# 港彩月循/日冲 txt 习惯用繁体生肖
ZODIAC_TO_TRAD = {'龙': '龍', '鸡': '雞', '马': '馬', '猪': '豬'}

# 港彩生肖换年期号（与 App chongxiao.js zodiacThresholds.hk 对齐）
HK_ZODIAC_THRESHOLDS = {
    2023: 9, 2024: 17, 2025: 11, 2026: 20, 2027: 11, 2028: 11, 2029: 11, 2030: 11,
}

# App getZodiac 基准：2024 年号码→生肖顺序
HK_ZODIAC_BASE_ORDER = ['龙', '兔', '虎', '牛', '鼠', '猪', '狗', '鸡', '猴', '羊', '马', '蛇']


def zodiac_to_trad(z):
    z = str(z or '')
    return ZODIAC_TO_TRAD.get(z, z)


def get_hk_number_zodiac(number, year, period=None):
    """
    按公历年/期号计算港彩号码生肖（与 App getZodiac 一致）。
    lottery.hk 只有号码无生肖，不能写死 ZODIAC_MAPPING（那是 2024 表）。
    """
    try:
        num = int(number)
        y = int(year)
    except (TypeError, ValueError):
        return ''
    if num < 1 or num > 49:
        return ''
    use_year = y
    try:
        p = int(period) if period is not None else None
    except (TypeError, ValueError):
        p = None
    if p is not None:
        thr = HK_ZODIAC_THRESHOLDS.get(y, 11)
        if p < thr:
            use_year = y - 1
    offset = use_year - 2024
    # 对齐 JS：baseOrder.slice(-yearOffset%12) + slice(0, -yearOffset%12)
    # Python 的 (-n)%12 与 JS 的 -n%12 不同，按 JS 语义处理负切片
    n = offset % 12
    if n < 0:
        n += 12
    # JS: slice(-offset) when offset>0 moves last |offset| to front
    # yearOffset=2 → ['马','蛇'] + rest → 05→虎
    order = HK_ZODIAC_BASE_ORDER[-n:] + HK_ZODIAC_BASE_ORDER[:-n] if n else list(HK_ZODIAC_BASE_ORDER)
    return order[(num - 1) % 12]


def get_yuexun_group_by_day(day_of_month):
    """
    按当月几号计算月循双肖组（与 App 月循规则一致）：
    ((day-1) % 6) → 鼠牛/虎兔/龙蛇/马羊/猴鸡/狗猪
    """
    try:
        d = int(day_of_month)
    except (TypeError, ValueError):
        d = 1
    if d < 1:
        d = 1
    return YUEXUN_GROUPS[(d - 1) % 6]


def _julian_day_noon(dt):
    """
    计算给定日期中午12点的儒略日（算法参考 lunar-python 的 Solar.getJulianDay）
    只使用年月日，忽略时区影响，精度对日柱/日支足够。
    """
    y = dt.year
    m = dt.month
    # 按中午12点计算
    d = dt.day + (12 / 24.0)
    n = 0
    g = False
    if y * 372 + m * 31 + int(d) >= 588829:
        g = True
    if m <= 2:
        m += 12
        y -= 1
    if g:
        n = int(y / 100)
        n = 2 - n + int(n / 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + n - 1524.5


def get_day_zodiac_and_chong(dt=None):
    """
    根据公历日期计算日柱的地支所对应的生肖，以及该日的冲生肖。
    返回 (日生肖, 冲生肖) 例如 ('牛', '羊')。
    """
    if dt is None:
        dt = datetime.now()
    jd = _julian_day_noon(dt)
    # 对齐 lunar-python：noon.getJulianDay() 转 int 后减 11
    offset = int(jd) - 11
    day_zhi_index = offset % 12  # 0-11 -> 子丑寅...
    day_zodiac = DAY_ZODIAC[day_zhi_index]
    # 六冲：子午冲、丑未冲、寅申冲、卯酉冲、辰戌冲、巳亥冲
    chong_index = (day_zhi_index + 6) % 12
    chong_zodiac = DAY_ZODIAC[chong_index]
    return day_zodiac, chong_zodiac


def ensure_archived_before_year_clear(max_existing_issue, new_issue_int, context=""):
    """
    写入 001 并将清空上一年源数据前：若归档未就绪则强制补档。
    补档仍失败则返回 False，调用方应暂不清空、跳过本次写入。
    """
    if new_issue_int != 1 or max_existing_issue <= 1:
        return True
    try:
        from archive_default_data import ensure_archived_for_rollover
        ok = ensure_archived_for_rollover()
        if ok:
            logger.info(f"✅ 上一年已归档，允许清空并写入 001{('（' + context + '）') if context else ''}")
            return True
        logger.error(
            f"❌ 上一年归档未成功，暂不清空历史数据，跳过本次 001 写入"
            f"{('（' + context + '）') if context else ''}；下次抓取将重试"
        )
        return False
    except Exception as e:
        logger.error(f"❌ 001 清空前补档异常，暂不清空: {e}")
        return False


def build_hkrc_line(dt, issue_int, special_number, special_zodiac):
    """生成日冲一行：117期：46雞 → 羊日冲牛（日冲按开奖日，不按脚本运行日）。"""
    day_zodiac, chong_zodiac = get_day_zodiac_and_chong(dt)
    raw_num = str(special_number).strip()
    special_num = raw_num.zfill(2) if raw_num.isdigit() else raw_num
    special_trad = zodiac_to_trad(special_zodiac)
    return f"{str(issue_int).zfill(3)}期：{special_num}{special_trad} → {day_zodiac}日冲{chong_zodiac}"


def _parse_hkrc_special(line):
    """从日冲行取出特码、生肖。返回 (特码两位, 生肖) 或 (None, None)。"""
    m = re.search(r'期\s*[:：]\s*(\d{1,2})(\S+?)\s*→', line or '')
    if not m:
        return None, None
    return m.group(1).zfill(2), m.group(2)


def sync_hkrc_from_lottery_hk(year=None):
    """
    用 lottery.hk 官方开奖日重算 hkrc.txt 的「X日冲Y」。
    特码与官网一致时保留原行生肖，只改日冲；避免 Actions 跨零点写成「今天」。
    """
    y = int(year or datetime.now().year)
    filename = 'hkrc.txt'
    try:
        jieguo = fetch_lottery_hk_jieguo(y)
        if not jieguo:
            logger.warning("lottery.hk 无数据，跳过 hkrc.txt 校正")
            return False

        existing_lines = []
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                existing_lines = [ln.rstrip('\n') for ln in f if ln.strip()]

        issue_to_line = {}
        for ln in existing_lines:
            m = re.search(r'(\d{1,3})期', ln)
            if not m:
                continue
            try:
                issue_to_line[int(m.group(1))] = ln
            except ValueError:
                continue

        changed = 0
        for period, info in jieguo.items():
            old = issue_to_line.get(period, '')
            old_special, old_zodiac = _parse_hkrc_special(old)
            special = info.get('special') or old_special
            if not special:
                continue
            same_special = bool(old_zodiac and old_special and str(special).zfill(2) == old_special)
            if same_special:
                zodiac = old_zodiac
            else:
                zodiac = get_hk_number_zodiac(special, y, period) or old_zodiac
            if not zodiac:
                continue
            built = build_hkrc_line(info['dt'], period, special, zodiac)
            clash_m = re.search(r'→\s*(\S+)\s*$', built)
            new_clash = clash_m.group(1) if clash_m else ''
            if same_special and old:
                # 只改日冲，保留原行的冒号和简繁写法
                old_clash_m = re.search(r'→\s*(\S+)\s*$', old)
                old_clash = old_clash_m.group(1) if old_clash_m else ''
                if old_clash == new_clash:
                    continue
                new_line = re.sub(r'(→\s*)\S+\s*$', lambda mo, c=new_clash: mo.group(1) + c, old.rstrip())
            else:
                new_line = built
            if old != new_line:
                changed += 1
            issue_to_line[period] = new_line

        if not issue_to_line:
            logger.warning("hkrc.txt 校正后仍无记录")
            return False

        new_content = ''.join(
            issue_to_line[k] + '\n' for k in sorted(issue_to_line.keys(), reverse=True)
        )
        old_content = ''
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                old_content = f.read()
        if new_content == old_content:
            logger.info("hkrc.txt 与 lottery.hk 开奖日一致，无需改写")
            return False

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(new_content)
        logger.info(f"✅ 已按 lottery.hk 开奖日校正 hkrc.txt（变更 {changed} 条，共 {len(issue_to_line)} 期）")
        return True
    except Exception as e:
        logger.error(f"按 lottery.hk 校正 hkrc.txt 失败: {e}")
        return False


def update_hkrc_file(issue_str, special_number, special_zodiac, dt=None):
    """
    更新港彩日冲记录 hkrc.txt：
    - 行格式：024期：45狗 → 牛日冲羊
    - 日冲按开奖日：优先 lottery.hk 官方日期，其次传入 dt，最后才用今天
    - 没有官网日期时，同期同特码不改写（避免用脚本运行日盖掉已写好的日冲）
    - 按期数倒序排列
    - 若最新一期为 001 期，则视为新一年：清空旧记录，从 001 期重新开始
    """
    try:
        try:
            issue_int = int(issue_str)
        except ValueError:
            return

        filename = 'hkrc.txt'
        existing_lines = []
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                existing_lines = [ln.rstrip('\n') for ln in f if ln.strip()]

        # 优先官网日期（避免 Actions 跨零点或改期后写成错日）
        official = False
        try:
            lookup_year = dt.year if dt else datetime.now().year
            jieguo = fetch_lottery_hk_jieguo(lookup_year)
            if issue_int in jieguo:
                info = jieguo[issue_int]
                dt = info['dt']
                official = True
                if info.get('special'):
                    special_number = info['special']
                    special_zodiac = get_hk_number_zodiac(
                        special_number, info.get('year') or dt.year, issue_int
                    ) or special_zodiac
                logger.info(f"hkrc 使用 lottery.hk 日期: {dt.month:02d}.{dt.day:02d} 第{issue_int:03d}期")
        except Exception as e:
            logger.warning(f"查 lottery.hk 日期失败，回退本地日期: {e}")
        if dt is None:
            dt = datetime.now()

        # 没有官网日期时，同期同特码不改写
        if not official:
            for ln in existing_lines:
                m = re.search(r'(\d{1,3})期\s*[:：]\s*(\d{1,2})', ln)
                if not m or int(m.group(1)) != issue_int:
                    continue
                try:
                    if str(special_number).isdigit() and int(m.group(2)) == int(special_number):
                        return
                except (ValueError, AttributeError):
                    pass

        line = build_hkrc_line(dt, issue_int, special_number, special_zodiac)

        issue_to_line = {}
        for ln in existing_lines:
            m = re.search(r'(\d{1,3})期', ln)
            if not m:
                continue
            try:
                old_issue_int = int(m.group(1))
            except ValueError:
                continue
            issue_to_line[old_issue_int] = ln

        # 新一年第一期，从该期开始重记（先确保上一年已归档）
        if issue_int == 1:
            max_existing = max(issue_to_line.keys()) if issue_to_line else 0
            if not ensure_archived_before_year_clear(max_existing, issue_int, "hkrc.txt"):
                return
            issue_to_line = {}

        if issue_to_line.get(issue_int) == line:
            return
        issue_to_line[issue_int] = line

        with open(filename, 'w', encoding='utf-8') as f:
            for k in sorted(issue_to_line.keys(), reverse=True):
                f.write(issue_to_line[k] + '\n')
        # 日志中先打印具体内容，再打印保存成功提示
        logger.info(line)
        logger.info("✅ 已保存港彩日冲记录到 hkrc.txt")
    except Exception as e:
        logger.error(f"更新港彩日冲记录失败: {str(e)}")


# lottery.hk 结果缓存：{(year,): map}，同一次运行避免重复请求
_LOTTERY_HK_JIEGUO_CACHE = {}


def fetch_lottery_hk_jieguo(year=None, force=False):
    """
    从 https://lottery.hk/liuhecai/jieguo/ 抓取港彩日期与开奖结果。
    返回 {period_int: {'year','month','day','special','dt'}}，日期以官网为准。
    """
    y = int(year or datetime.now().year)
    if not force and y in _LOTTERY_HK_JIEGUO_CACHE:
        return _LOTTERY_HK_JIEGUO_CACHE[y]

    urls = [
        f'https://lottery.hk/liuhecai/jieguo/{y}',
        'https://lottery.hk/liuhecai/jieguo/',
    ]
    headers = {
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-HK,zh;q=0.9,en;q=0.8',
    }
    html = ''
    for url in urls:
        try:
            logger.info(f"抓取 lottery.hk 开奖结果: {url}")
            resp = requests.get(url, headers=headers, timeout=25)
            if resp.status_code == 200 and resp.text and len(resp.text) > 200:
                html = resp.text
                break
            logger.warning(f"lottery.hk 响应异常 status={resp.status_code} url={url}")
        except Exception as e:
            logger.warning(f"lottery.hk 抓取失败 {url}: {e}")
    if not html:
        _LOTTERY_HK_JIEGUO_CACHE[y] = {}
        return {}

    text = re.sub(r'<script[\s\S]*?</script>', ' ', html, flags=re.I)
    text = re.sub(r'<style[\s\S]*?</style>', ' ', text, flags=re.I)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'&nbsp;', ' ', text, flags=re.I)
    text = re.sub(r'\s+', ' ', text)

    # 26/107 08/10/2026 18 19 24 31 40 44 5
    re_row = re.compile(
        r'(\d{2})\s*/\s*(\d{1,3})\s+(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})'
        r'([\s\S]{0,220}?)(?=\d{2}\s*/\s*\d{1,3}\s+\d{1,2}\s*/|$)'
    )
    out = {}
    for m in re_row.finditer(text):
        yy_short = int(m.group(1))
        period = int(m.group(2))
        day = int(m.group(3))
        month = int(m.group(4))
        year_full = int(m.group(5))
        if period < 1 or period > 366:
            continue
        if not (1 <= month <= 12 and 1 <= day <= 31 and year_full >= 1993):
            continue
        if (year_full % 100) != yy_short:
            continue
        if year_full != y:
            continue
        chunk = m.group(6) or ''
        nums = []
        for nm in re.finditer(r'\b([1-9]|[1-4]\d)\b', chunk):
            n = int(nm.group(1))
            if 1 <= n <= 49:
                nums.append(n)
            if len(nums) >= 7:
                break
        special = None
        if len(nums) >= 7:
            special = nums[6]
        elif nums:
            special = nums[-1]
        try:
            dt = datetime(year_full, month, day, 21, 30, 0)
        except ValueError:
            continue
        out[period] = {
            'year': year_full,
            'month': month,
            'day': day,
            'special': str(special).zfill(2) if special is not None else None,
            'dt': dt,
        }
    logger.info(f"lottery.hk 解析到 {len(out)} 条 {y} 年开奖记录")
    _LOTTERY_HK_JIEGUO_CACHE[y] = out
    return out


def build_hkyxh_line(dt, issue_int, special_number, special_zodiac=None, year=None):
    """生成月循一行：08.11 → 087期: 13馬 → 猴鸡（生肖按当年规则，非官网提供）"""
    group_label = get_yuexun_group_by_day(dt.day)
    date_str = f"{dt.month:02d}.{dt.day:02d}"
    special_num = str(special_number).zfill(2)
    y = int(year or (dt.year if dt else datetime.now().year))
    if not special_zodiac:
        special_zodiac = get_hk_number_zodiac(special_num, y, issue_int)
    special_trad = zodiac_to_trad(special_zodiac)
    return f"{date_str} → {str(issue_int).zfill(3)}期: {special_num}{special_trad} → {group_label}"


def sync_hkyxh_from_lottery_hk(year=None):
    """
    用 lottery.hk 官方日期/特码校正并回写 hkyxh.txt。
    官网无生肖：生肖按当年号码规则计算（与 App 一致），不用固定 ZODIAC_MAPPING。
    """
    y = int(year or datetime.now().year)
    filename = 'hkyxh.txt'
    try:
        jieguo = fetch_lottery_hk_jieguo(y)
        if not jieguo:
            logger.warning("lottery.hk 无数据，跳过 hkyxh.txt 校正")
            return False

        existing_lines = []
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                existing_lines = [ln.rstrip('\n') for ln in f if ln.strip()]

        issue_to_line = {}
        for ln in existing_lines:
            m = re.search(r'(\d{1,3})期', ln)
            if not m:
                continue
            try:
                issue_to_line[int(m.group(1))] = ln
            except ValueError:
                continue

        changed = 0
        for period, info in jieguo.items():
            special = info.get('special')
            if not special:
                # 官网缺特码时，尽量保留原行特码，只校正日期
                old = issue_to_line.get(period, '')
                msp = re.search(r'期\s*[:：]\s*(\d{1,2})', old)
                special = msp.group(1).zfill(2) if msp else None
            if not special:
                continue
            zodiac = get_hk_number_zodiac(special, y, period)
            new_line = build_hkyxh_line(info['dt'], period, special, zodiac, year=y)
            old_line = issue_to_line.get(period)
            if old_line != new_line:
                changed += 1
            issue_to_line[period] = new_line

        if not issue_to_line:
            logger.warning("hkyxh.txt 校正后仍无记录")
            return False

        new_content = ''.join(
            issue_to_line[k] + '\n' for k in sorted(issue_to_line.keys(), reverse=True)
        )
        old_content = ''
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                old_content = f.read()
        if new_content == old_content:
            logger.info("hkyxh.txt 与 lottery.hk 一致，无需改写")
            return False

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(new_content)
        logger.info(f"✅ 已按 lottery.hk 校正 hkyxh.txt（变更 {changed} 条，共 {len(issue_to_line)} 期）")
        return True
    except Exception as e:
        logger.error(f"按 lottery.hk 校正 hkyxh.txt 失败: {e}")
        return False


def update_hkyxh_file(issue_str, special_number, special_zodiac, dt=None):
    """
    更新港彩月循记录 hkyxh.txt：
    - 行格式：08.11 → 087期: 13馬 → 猴鸡
    - 日期优先用 lottery.hk 官方开奖日；其次传入 dt；最后才用今天
    - 双肖按「当月几号」循环推算
    - 按期数倒序排列
    - 若最新一期为 001 期，则视为新一年：清空旧记录，从 001 期重新开始
    - 若最新一期期数、特码与当前相同，则不更新
    """
    try:
        try:
            issue_int = int(issue_str)
        except ValueError:
            return

        # 优先官网日期（避免 Actions 非开奖日写入错日）
        if dt is None:
            try:
                jieguo = fetch_lottery_hk_jieguo(datetime.now().year)
                if issue_int in jieguo:
                    info = jieguo[issue_int]
                    dt = info['dt']
                    if info.get('special'):
                        special_number = info['special']
                        # 官网无生肖，按当年规则重算
                        special_zodiac = get_hk_number_zodiac(
                            special_number, info.get('year') or dt.year, issue_int
                        )
                    logger.info(f"hkyxh 使用 lottery.hk 日期: {dt.month:02d}.{dt.day:02d} 第{issue_int:03d}期")
            except Exception as e:
                logger.warning(f"查 lottery.hk 日期失败，回退本地日期: {e}")
        if dt is None:
            dt = datetime.now()
        # 保证生肖用当年规则（勿用固定 ZODIAC_MAPPING）
        special_zodiac = get_hk_number_zodiac(
            special_number, dt.year, issue_int
        ) or special_zodiac

        filename = 'hkyxh.txt'
        existing_lines = []
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                existing_lines = [ln.rstrip('\n') for ln in f if ln.strip()]

        # 若最新一期期数、特码与当前相同，则跳过更新
        if existing_lines:
            first_line = existing_lines[0]
            m = re.search(r'(\d{1,3})期\s*[:：]\s*(\d{1,2})', first_line)
            if m:
                old_issue_int = int(m.group(1))
                old_special = m.group(2)
                try:
                    new_special_int = int(special_number) if str(special_number).isdigit() else 0
                    old_special_int = int(old_special)
                    if old_issue_int == issue_int and old_special_int == new_special_int:
                        return
                except (ValueError, AttributeError):
                    pass

        line = build_hkyxh_line(dt, issue_int, special_number, special_zodiac, year=dt.year)

        issue_to_line = {}
        for ln in existing_lines:
            m = re.search(r'(\d{1,3})期', ln)
            if not m:
                continue
            try:
                old_issue_int = int(m.group(1))
            except ValueError:
                continue
            issue_to_line[old_issue_int] = ln

        # 新一年第一期，从该期开始重记（先确保上一年已归档）
        if issue_int == 1:
            max_existing = max(issue_to_line.keys()) if issue_to_line else 0
            if not ensure_archived_before_year_clear(max_existing, issue_int, "hkyxh.txt"):
                return
            issue_to_line = {}

        issue_to_line[issue_int] = line

        with open(filename, 'w', encoding='utf-8') as f:
            for k in sorted(issue_to_line.keys(), reverse=True):
                f.write(issue_to_line[k] + '\n')
        logger.info(line)
        logger.info("✅ 已保存港彩月循记录到 hkyxh.txt")
    except Exception as e:
        logger.error(f"更新港彩月循记录失败: {str(e)}")


def random_sleep(min_time=1, max_time=3):
    """随机等待一段时间"""
    time.sleep(random.uniform(min_time, max_time))

def fetch_api_data(lottery_type):
    """从API获取彩票数据"""
    try:
        # 获取API配置
        api_config = API_CONFIGS[lottery_type]
        main_api = api_config['main']
        backup_apis = api_config['backup']
        
        # 尝试主API
        logger.info(f"尝试从主API获取{LOTTERY_NAMES[lottery_type]}数据: {main_api}")
        response = requests.get(main_api, timeout=10)
        if response.status_code == 200 and response.text:
            return response.text
            
        # 如果主API失败，尝试备用API
        for backup_api in backup_apis:
            logger.info(f"尝试从备用API获取{LOTTERY_NAMES[lottery_type]}数据: {backup_api}")
            try:
                response = requests.get(backup_api, timeout=10)
                if response.status_code == 200 and response.text:
                    return response.text
            except Exception as e:
                logger.error(f"备用API请求失败: {str(e)}")
                continue
                
        logger.error(f"所有API请求失败")
        return None
    except Exception as e:
        logger.error(f"获取API数据出错: {str(e)}")
        return None

# 香港马会官网 GraphQL（bet.hkjc.com 开奖页同源）。查询原文必须与官网白名单一致。
HKJC_GRAPHQL_URL = "https://info.cld.hkjc.com/graphql/base/"
HKJC_MARKSIX_RESULT_QUERY = """fragment lotteryDrawsFragment on LotteryDraw {
  id
  year
  no
  openDate
  closeDate
  drawDate
  status
  snowballCode
  snowballName_en
  snowballName_ch
  lotteryPool {
    sell
    status
    totalInvestment
    jackpot
    unitBet
    estimatedPrize
    derivedFirstPrizeDiv
    lotteryPrizes {
      type
      winningUnit
      dividend
    }
  }
  drawResult {
    drawnNo
    xDrawnNo
  }
}

query marksixResult($lastNDraw: Int, $startDate: String, $endDate: String, $drawType: LotteryDrawType) {
  lotteryDraws(
    lastNDraw: $lastNDraw
    startDate: $startDate
    endDate: $endDate
    drawType: $drawType
  ) {
    ...lotteryDrawsFragment
  }
}
"""


def _hk_ball_ok(value):
    text = str(value).strip()
    return text.isdigit() and 1 <= int(text) <= 49


def hk_complete_expect(data_str):
    """完整 7 个号码时返回可比较期号（YYYYNNN）；否则 -1。"""
    if not data_str or not str(data_str).strip():
        return -1
    info = parse_api_data(data_str, "hk")
    if not info:
        return -1
    numbers = info.get("numbers") or []
    special = info.get("special_number")
    if len(numbers) < 6 or not all(_hk_ball_ok(n) for n in numbers[:6]) or not _hk_ball_ok(special):
        return -1
    text = str(data_str).strip()
    if text.startswith("["):
        try:
            item = json.loads(text)[0]
            expect = int(item.get("expect") or 0)
            if expect >= 1000:
                return expect
        except Exception:
            pass
    try:
        issue = int(info.get("issue") or 0)
    except ValueError:
        return -1
    year = datetime.now().year
    if not text.startswith("["):
        try:
            payload = json.loads(text)
            k_data = payload.get("k") if isinstance(payload, dict) else None
            if isinstance(k_data, str):
                for part in reversed(k_data.split(",")):
                    if len(part) == 4 and part.isdigit() and part.startswith("20"):
                        year = int(part)
                        break
        except Exception:
            pass
    return year * 1000 + issue


def fetch_hkjc_official_text():
    """从香港马会官网取最新一期完整开奖号码，转成现有 openCode 数组格式。"""
    try:
        logger.info("尝试从香港马会官网获取港彩开奖号码: %s", HKJC_GRAPHQL_URL)
        response = requests.post(
            HKJC_GRAPHQL_URL,
            json={
                "operationName": "marksixResult",
                "variables": {"lastNDraw": 1},
                "query": HKJC_MARKSIX_RESULT_QUERY,
            },
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Origin": "https://bet.hkjc.com",
                "Referer": "https://bet.hkjc.com/ch/marksix",
                "User-Agent": "Mozilla/5.0 (compatible; LHCok-draw-bot/1.0; +https://github.com/sileopro/LHCok)",
            },
            timeout=20,
        )
        if response.status_code != 200 or not response.text:
            logger.error("马会官网 HTTP %s", response.status_code)
            return None
        data = response.json()
        draws = ((data or {}).get("data") or {}).get("lotteryDraws") or []
        draw = None
        for item in draws:
            result = (item or {}).get("drawResult") or {}
            nums = result.get("drawnNo") or []
            extra = result.get("xDrawnNo")
            if (
                item.get("status") == "Result"
                and isinstance(nums, list)
                and len(nums) == 6
                and all(_hk_ball_ok(n) for n in nums)
                and _hk_ball_ok(extra)
            ):
                draw = item
                break
        if not draw:
            logger.error("马会官网没有完整开奖号码")
            return None
        result = draw["drawResult"]
        year = str(draw.get("year") or "")
        no = int(draw.get("no") or 0)
        expect = "%s%03d" % (year, no)
        draw_date = str(draw.get("drawDate") or "")[:10]
        open_time = ("%s 21:30:00" % draw_date) if len(draw_date) == 10 else ""
        open_code = ",".join(str(int(n)) for n in result["drawnNo"]) + "," + str(int(result["xDrawnNo"]))
        payload = [{
            "expect": expect,
            "openTime": open_time,
            "openCode": open_code,
            "zodiac": "",
        }]
        logger.info("马会官网港彩第%03d期：%s", no, open_code)
        return json.dumps(payload, ensure_ascii=False)
    except Exception as e:
        logger.error("马会官网开奖号码获取失败: %s", e)
        return None


def prefer_hk_official(data_str):
    """第三方没有更新的完整号码时，改用马会官网。"""
    official = fetch_hkjc_official_text()
    official_expect = hk_complete_expect(official)
    current_expect = hk_complete_expect(data_str)
    if official_expect > current_expect:
        logger.info("港彩改用马会官网号码（官网期号 %s，其它源 %s）", official_expect, current_expect)
        return official
    return data_str

# openCode 格式 2  新API获取函数

def parse_api_data(data_str, lottery_type):
    """解析API返回的数据字符串，自动适配K格式和新数组格式，支持新API实时保存未开全号码"""
    try:
        # 新API格式（数组）自动识别
        if data_str.strip().startswith('['):
            try:
                data = json.loads(data_str)
                if not isinstance(data, list) or not data:
                    logger.error("新API数据不是数组或为空")
                    return None
                item = data[0]
                # 期号后三位
                issue = item.get('expect', '')[-3:]
                # 开奖号码，允许未开全
                open_code = item.get('openCode', '')
                numbers = [n.strip() for n in open_code.split(',')]
                # 实时保存，号码不足7个补空
                while len(numbers) < 7:
                    numbers.append('')
                normal_numbers = numbers[:6]
                special_number = numbers[6] if len(numbers) > 6 else ''
                # 生肖
                zodiacs = item.get('zodiac', '').split(',')
                zodiac = zodiacs[6].strip() if len(zodiacs) >= 7 else ''
                # 下一期信息（新API无，需推算）
                next_issue = str(int(issue) + 1).zfill(3) if issue.isdigit() else ''
                # 下一期开奖时间（用openTime+1天，时间不变）
                open_time = item.get('openTime', '')
                try:
                    dt = datetime.strptime(open_time, '%Y-%m-%d %H:%M:%S')
                    next_dt = dt + timedelta(days=1)
                    next_time = f"{next_dt.month:02d}月{next_dt.day:02d}日 {dt.hour:02d}点{dt.minute:02d}分"
                except Exception:
                    next_time = ''
                return {
                    'issue': issue,
                    'numbers': normal_numbers,
                    'special_number': special_number,
                    'zodiac': zodiac,
                    'next_issue': next_issue,
                    'next_time': next_time,
                    'open_time': open_time,
                }
            except json.JSONDecodeError:
                logger.error(f"解析新API JSON失败: {data_str}")
                return None
        # periods + num（老澳备用 lamlhc.json / 48am.js）
        try:
            periods_obj = json.loads(data_str)
            if isinstance(periods_obj, dict) and isinstance(periods_obj.get('num'), str) and (
                periods_obj.get('periods') is not None or periods_obj.get('period') is not None
            ):
                period_raw = str(
                    periods_obj['periods'] if periods_obj.get('periods') is not None else periods_obj.get('period')
                ).strip()
                issue = period_raw[-3:].zfill(3) if period_raw.isdigit() else period_raw.zfill(3)[-3:]
                num_parts = [n.strip() for n in str(periods_obj.get('num') or '').split(',')]
                while len(num_parts) < 7:
                    num_parts.append('')
                normal_numbers = [n.zfill(2) if n.isdigit() else n for n in num_parts[:6]]
                special_number = num_parts[6].zfill(2) if num_parts[6].isdigit() else num_parts[6]
                zodiac = ZODIAC_MAPPING.get(special_number.zfill(2), '') if special_number.isdigit() else ''
                next_issue = str(periods_obj.get('nextperiods') or '').strip()
                if next_issue.isdigit():
                    next_issue = next_issue[-3:].zfill(3)
                elif issue.isdigit():
                    next_issue = str(int(issue) + 1).zfill(3)
                else:
                    next_issue = ''
                next_time = str(periods_obj.get('nexttime') or '').strip()
                open_time = str(periods_obj.get('times') or periods_obj.get('openTime') or '').strip()
                if not next_time:
                    try:
                        if open_time:
                            for fmt, n in (('%Y/%m/%d %H:%M:%S', 19), ('%Y-%m-%d %H:%M:%S', 19), ('%Y/%m/%d %H:%M', 16)):
                                try:
                                    dt = datetime.strptime(open_time[:n], fmt)
                                    break
                                except ValueError:
                                    dt = None
                            if dt is None:
                                raise ValueError('bad open_time')
                            next_dt = dt + timedelta(days=1)
                            next_time = f"{next_dt.month:02d}月{next_dt.day:02d}日 {dt.hour:02d}点{dt.minute:02d}分"
                        else:
                            today = datetime.now() + timedelta(days=1)
                            next_time = f"{today.month:02d}月{today.day:02d}日 21点30分"
                    except Exception:
                        today = datetime.now() + timedelta(days=1)
                        next_time = f"{today.month:02d}月{today.day:02d}日 21点30分"
                return {
                    'issue': issue,
                    'numbers': normal_numbers,
                    'special_number': special_number,
                    'zodiac': zodiac,
                    'next_issue': next_issue,
                    'next_time': next_time,
                    'open_time': open_time,
                }
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
        # 旧K格式逻辑
        try:
            json_data = json.loads(data_str)
            if 'k' in json_data:
                k_data = json_data['k']
            else:
                logger.warning(f"JSON数据中没有'k'字段")
                k_data = data_str
        except json.JSONDecodeError:
            match = re.search(r'[{,]"k"\s*:\s*"([^"]+)"', data_str)
            if match:
                k_data = match.group(1)
            else:
                k_data = data_str
        if isinstance(k_data, dict) and 'k' in k_data:
            k_data = k_data['k']
        if isinstance(k_data, str):
            parts = k_data.split(',')
            if len(parts) >= 8:
                issue = parts[0].zfill(3)[-3:]
                numbers = [parts[i].zfill(2) for i in range(1, 7)]
                special_number = parts[7].zfill(2)
                zodiac = None
                if lottery_type == 'hk':
                    if len(parts) > 8 and len(parts[8]) <= 2:
                        zodiac = parts[8]
                    else:
                        zodiac = ZODIAC_MAPPING.get(special_number, '')
                else:
                    zodiac = ZODIAC_MAPPING.get(special_number, '')
                next_issue = None
                next_time = None
                if len(parts) >= 9:
                    next_issue = parts[8].zfill(3)[-3:]
                    default_times = {
                        'hk': '21:30',
                        'xam': '21:32',
                        'lam': '21:30',
                        'tc': '21:30'
                    }
                    default_hour = "21"
                    default_minute = "32" if lottery_type == 'xam' else "30"
                    month = None
                    day = None
                    hour = default_hour
                    minute = default_minute
                    if len(parts) >= 11 and parts[9].isdigit() and parts[10].isdigit():
                        month = parts[9].zfill(2)
                        day = parts[10].zfill(2)
                    time_found = False
                    for i in range(11, min(15, len(parts))):
                        part = parts[i]
                        time_match = re.search(r'(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?', part)
                        if time_match:
                            hour = time_match.group(1).zfill(2)
                            minute = time_match.group(2).zfill(2)
                            time_found = True
                            break
                        time_match = re.search(r'(\d+)\u70b9(\d+)\u5206', part)
                        if time_match:
                            hour = time_match.group(1).zfill(2)
                            minute = time_match.group(2).zfill(2)
                            time_found = True
                            break
                    if not month or not day:
                        today = datetime.now()
                        if (int(hour) < today.hour) or (int(hour) == today.hour and int(minute) <= today.minute):
                            next_date = today + timedelta(days=1)
                        else:
                            next_date = today
                        month = f"{next_date.month:02d}"
                        day = f"{next_date.day:02d}"
                    next_time = f"{month}月{day}日 {hour}点{minute}分"
                if not next_issue or not next_time:
                    next_issue = str(int(issue) + 1).zfill(3)
                    today = datetime.now()
                    next_date = today + timedelta(days=1)
                    default_times = {
                        'hk': '21:30',
                        'xam': '21:32',
                        'lam': '21:30',
                        'tc': '21:30'
                    }
                    hour, minute = default_times[lottery_type].split(':')
                    next_time = f"{next_date.month:02d}月{next_date.day:02d}日 {hour}点{minute}分"
                return {
                    'issue': issue,
                    'numbers': numbers,
                    'special_number': special_number,
                    'zodiac': zodiac,
                    'next_issue': next_issue,
                    'next_time': next_time
                }
            else:
                logger.error(f"数据格式不符合预期: {k_data}")
        logger.error(f"无法解析API数据: {data_str}")
        return None
    except Exception as e:
        logger.error(f"解析API数据出错: {str(e)}")
        return None

def save_if_changed(filename, content):
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            old = f.read()
        if old == content:
            # 内容没变，只更新时间戳
            os.utime(filename, None)
            return False  # 不变则不写
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(content)
    return True

def save_lottery_result(lottery_info, lottery_type, data_str=None):
    """保存彩票开奖结果到文件，老API也实时保存API原始内容为json文件，无论号码是否完整"""
    try:
        if not lottery_info:
            logger.error(f"没有可保存的{LOTTERY_NAMES[lottery_type]}开奖结果")
            return False
        issue = lottery_info['issue']
        numbers = lottery_info['numbers']
        special_number = lottery_info['special_number']
        # 格式化结果字符串 - 移除生肖显示
        result = f"第{issue}期：{' '.join(numbers)} 特码 {special_number}"
        # 确定文件名
        filename = 'klb.txt' if lottery_type == 'tc' else f'{lottery_type}.txt'

        # =========================
        # 历史记录保存规则（保持原有格式）：
        # - txt 行格式不变，例如：
        #   第100期：01 02 03 04 05 06 特码 07
        # - 按期数「降序」排列（最新期数在最上面）
        # - 当最新一期的期数为 001 时，视为“新一年”的第一期：
        #   -> 清空旧记录，只从这一期重新开始累积当年的全部记录
        # =========================
        def is_valid_num(n):
            return n.isdigit() and 1 <= int(n) <= 49

        if all(is_valid_num(n) for n in numbers) and is_valid_num(special_number):
            new_issue_str = issue
            try:
                new_issue_int = int(new_issue_str)
            except ValueError:
                new_issue_int = 0

            existing_lines = []
            if os.path.exists(filename):
                with open(filename, 'r', encoding='utf-8') as f:
                    existing_lines = [ln.rstrip('\n') for ln in f if ln.strip()]

            # 从现有行中提取期数
            issue_to_line = {}
            max_existing_issue = 0
            for line in existing_lines:
                m = re.search(r'第(\d{1,3})期', line)
                if not m:
                    continue
                try:
                    issue_int = int(m.group(1))
                except ValueError:
                    continue
                issue_to_line[issue_int] = line
                if issue_int > max_existing_issue:
                    max_existing_issue = issue_int

            # 如果新期数为 001，认为是“新一年”的第一期：
            # 先确保上一年已归档，再清空旧记录，只从这一期重新开始
            if new_issue_int == 1:
                if not ensure_archived_before_year_clear(
                    max_existing_issue, new_issue_int, filename
                ):
                    return False
                issue_to_line = {}

            # 更新 / 新增当前期记录（保持原样格式）
            issue_to_line[new_issue_int] = result

            # 按期数降序写回到文件
            with open(filename, 'w', encoding='utf-8') as f:
                for issue_int in sorted(issue_to_line.keys(), reverse=True):
                    f.write(issue_to_line[issue_int] + '\n')

            # 港彩专用：hk.txt 更新时，同时更新日冲 hkrc.txt、月循 hkyxh.txt
            if lottery_type == 'hk':
                # 优先使用 API 返回的生肖，没有则按号码映射
                special_zodiac = lottery_info.get('zodiac') or ZODIAC_MAPPING.get(special_number.zfill(2), '')
                update_hkrc_file(new_issue_str, special_number, special_zodiac)
                sync_hkrc_from_lottery_hk()
                # 日期优先 openTime，最终仍以 lottery.hk 校正
                open_dt = None
                open_time = str(lottery_info.get('open_time') or '').strip()
                if open_time:
                    for fmt, n in (('%Y-%m-%d %H:%M:%S', 19), ('%Y-%m-%d', 10)):
                        try:
                            open_dt = datetime.strptime(open_time[:n], fmt)
                            break
                        except ValueError:
                            open_dt = None
                update_hkyxh_file(new_issue_str, special_number, special_zodiac, dt=open_dt)
                sync_hkyxh_from_lottery_hk()

        # 保存API原始内容为json文件（无论号码是否完整都保存）
        json_map = {
            'hk': 'hkkj.json',
            'xam': 'xamkj.json',
            'lam': 'lamkj.json',
            'tc': 'tckj.json'
        }
        json_filename = json_map.get(lottery_type)
        if json_filename and data_str:
            # 新API原始格式转换为K格式json
            try:
                if data_str.strip().startswith('['):
                    data = json.loads(data_str)
                    if isinstance(data, list) and data:
                        item = data[0]
                        open_code = item.get('openCode', '')
                        numbers = [n.strip() for n in open_code.split(',')]
                        if len(numbers) < 7:
                            logger.info(f"{LOTTERY_NAMES[lottery_type]} 正在开奖中，已开出号码：{open_code}（未开全）")
                        expect = item.get('expect', '')
                        issue = expect[-3:] if expect else ''
                        # 处理号码区实时开奖提示
                        tip_words = ['实','时','开','奖','将','开','始']
                        if all((not n.strip()) for n in numbers):
                            numbers = tip_words.copy()
                        else:
                            for i in range(len(numbers)):
                                if not numbers[i].strip() and i < len(tip_words):
                                    # 如果tip_words[i]前面有0，去掉0，只保留文字
                                    tip = tip_words[i]
                                    numbers[i] = tip
                                elif i < len(numbers) and re.match(r'^0[\u4e00-\u9fa5]+$', numbers[i]):
                                    # 如果是0+汉字，去掉0只保留文字
                                    numbers[i] = numbers[i][1:]
                        while len(numbers) < 7:
                            numbers.append(tip_words[len(numbers)])
                        # next_issue
                        next_issue = str(int(issue) + 1).zfill(3) if issue.isdigit() else ''
                        # 9,10,11: 备用号码、生肖、开奖时间
                        # 生肖
                        zodiacs = item.get('zodiac', '').split(',')
                        zodiac = zodiacs[6].strip() if len(zodiacs) >= 7 else ''
                        # 开奖时间
                        open_time = item.get('openTime', '')
                        time_part = ''
                        try:
                            dt = datetime.strptime(open_time, '%Y-%m-%d %H:%M:%S')
                            time_part = dt.strftime('%H:%M:%S')
                        except Exception:
                            time_part = ''
                        # 年份
                        year = open_time[:4] if open_time else ''
                        # 取开奖日期，月保持实时数据，日实时数据根据彩种加天数
                        month_day = '09,19'
                        try:
                            if open_time:
                                dt = datetime.strptime(open_time, '%Y-%m-%d %H:%M:%S')
                                if lottery_type == 'hk':
                                    next_dt = dt + timedelta(days=2)
                                elif lottery_type == 'xam':
                                    next_dt = dt + timedelta(days=1)
                                elif lottery_type == 'lam':
                                    next_dt = dt + timedelta(days=1)
                                elif lottery_type == 'tc':
                                    next_dt = dt + timedelta(days=1)
                                else:
                                    next_dt = dt
                                month_day = f"{next_dt.month:02d},{next_dt.day:02d}"
                        except Exception:
                            pass
                        # k字段严格拼接，日期为开奖日期+N天
                        k_str = f"{issue},{','.join(numbers)},{next_issue},{month_day},六,{time_part},{year}"
                        k_json = '{"k":"'+k_str+'","t":"1000","tool":"#492130#com","url":"","lhc":"","ok":"0"}'
                        save_if_changed(json_filename, k_json)
                    else:
                        save_if_changed(json_filename, data_str)
                else:
                    # periods+num → K；已是 K 则原样保存
                    try:
                        obj = json.loads(data_str)
                    except Exception:
                        obj = None
                    if isinstance(obj, dict) and isinstance(obj.get('num'), str) and (
                        obj.get('periods') is not None or obj.get('period') is not None
                    ):
                        issue = str(lottery_info.get('issue') or '').zfill(3)[-3:]
                        numbers = [str(n).zfill(2) if str(n).isdigit() else str(n) for n in (lottery_info.get('numbers') or [])]
                        while len(numbers) < 6:
                            numbers.append('')
                        special = str(lottery_info.get('special_number') or '')
                        if special.isdigit():
                            special = special.zfill(2)
                        next_issue = str(lottery_info.get('next_issue') or '')
                        if next_issue.isdigit():
                            next_issue = next_issue.zfill(3)[-3:]
                        open_time = str(lottery_info.get('open_time') or '').strip()
                        time_part = ''
                        month_day = '01,01'
                        year = ''
                        try:
                            dt = None
                            for fmt, n in (('%Y/%m/%d %H:%M:%S', 19), ('%Y-%m-%d %H:%M:%S', 19), ('%Y/%m/%d %H:%M', 16)):
                                try:
                                    dt = datetime.strptime(open_time[:n], fmt)
                                    break
                                except Exception:
                                    dt = None
                            if dt is None:
                                dt = datetime.now()
                            next_dt = dt + timedelta(days=1)
                            month_day = f"{next_dt.month:02d},{next_dt.day:02d}"
                            time_part = dt.strftime('%H:%M:%S')
                            year = str(dt.year)
                        except Exception:
                            pass
                        k_str = f"{issue},{','.join(numbers)},{special},{next_issue},{month_day},六,{time_part},{year}"
                        k_json = '{"k":"'+k_str+'","t":"1000","tool":"#492130#com","url":"","lhc":"","ok":"0"}'
                        save_if_changed(json_filename, k_json)
                    else:
                        save_if_changed(json_filename, data_str)
            except Exception as e:
                logger.error(f"新API原始格式转K格式保存失败: {str(e)}")
                save_if_changed(json_filename, data_str)
        logger.info(f"{LOTTERY_NAMES[lottery_type]}开奖结果：{result}")
        logger.info(f"✅ 已保存{LOTTERY_NAMES[lottery_type]}开奖结果到 {filename}")
        # 保存下一期开奖时间信息到 time.txt
        next_issue = lottery_info['next_issue']
        next_time = lottery_info['next_time']
        mode = 'w' if lottery_type == 'hk' else 'a'
        with open('time.txt', mode, encoding='utf-8') as f:
            f.write(f"{LOTTERY_NAMES[lottery_type]}第{next_issue}期：{next_time}\n")
        logger.info(f"✅ 已更新{LOTTERY_NAMES[lottery_type]}下一期开奖时间信息")
        return True
    except Exception as e:
        logger.error(f"保存{LOTTERY_NAMES[lottery_type]}结果失败: {str(e)}")
        return False

# 新API保存函数

# 删除save_new_api_result函数

def get_lottery_results():
    """获取所有彩票的开奖结果"""
    results = {}
    lottery_types = ['hk', 'xam', 'lam', 'tc']
        
    # 确保time.txt是空的或不存在
    try:
        open('time.txt', 'w', encoding='utf-8').close()
    except:
        pass
    
    for lottery_type in lottery_types:
        logger.info("="*80)
        logger.info(f"\n开始获取{LOTTERY_NAMES[lottery_type]}开奖结果...")
        
        # 获取API数据
        data_str = fetch_api_data(lottery_type)
        if lottery_type == "hk":
            data_str = prefer_hk_official(data_str)
        if not data_str:
            logger.error(f"❌ 获取{LOTTERY_NAMES[lottery_type]}数据失败")
            continue
            
        # 解析API数据
        lottery_info = parse_api_data(data_str, lottery_type)
        if not lottery_info:
            logger.error(f"❌ 解析{LOTTERY_NAMES[lottery_type]}数据失败")
            continue
            
        # 保存结果
        if save_lottery_result(lottery_info, lottery_type, data_str):
            # 将结果添加到返回值
            results[lottery_type] = {
                'issue': lottery_info['issue'],
                'numbers': lottery_info['numbers'],
                'special_number': lottery_info['special_number'],
                'zodiac': lottery_info['zodiac'],
                'next_issue': lottery_info['next_issue'],
                'next_time': lottery_info['next_time']
            }
            
        # 随机等待一小段时间
        random_sleep()
    
    return results

def main():
    try:
        logger.info("="*80)
        logger.info("开始获取彩票开奖结果...")
        
        results = get_lottery_results()

        # 港彩月循 / 日冲：无论本期是否新增，都用 lottery.hk 开奖日校正
        try:
            sync_hkyxh_from_lottery_hk()
        except Exception as eYx:
            logger.warning(f"lottery.hk 校正 hkyxh.txt 跳过: {eYx}")
        try:
            sync_hkrc_from_lottery_hk()
        except Exception as eRc:
            logger.warning(f"lottery.hk 校正 hkrc.txt 跳过: {eRc}")
        
        # 删除main函数中对fetch_new_api_data和parse_new_api_data的调用
        
        # 显示time.txt内容
        try:
            logger.info("\n✅ time.txt 读取成功")
            logger.info("=== time.txt 内容 ===")
            with open('time.txt', 'r', encoding='utf-8') as f:
                content = f.read().strip()
                logger.info(content)
            logger.info("=== time.txt 内容结束 ===\n")
        except Exception as e:
            logger.error(f"❌ 读取 time.txt 失败: {str(e)}\n")
            
        # 如果在Vercel环境中运行，返回结果
        if os.environ.get('VERCEL_ENV'):
            return results
            
    except Exception as e:
        logger.error(f"运行出错: {str(e)}")
        if os.environ.get('VERCEL_ENV'):
            return {"error": str(e)}
            #  自动执行时间范围21:25~21:40 修改 1-3
def is_in_drawing_time():
    now = datetime.now()
    # 第一个时间段 21:25~21:37
    start1 = now.replace(hour=21, minute=27, second=0, microsecond=0)
    end1 = now.replace(hour=21, minute=37, second=0, microsecond=0)
    # 第二个时间段 22:28~22:35
    start2 = now.replace(hour=22, minute=27, second=0, microsecond=0)
    end2 = now.replace(hour=22, minute=37, second=0, microsecond=0)
    return (start1 <= now <= end1) or (start2 <= now <= end2)
        #  自动执行时间开始修改 2-3
def wait_until_next_drawing_time():
    now = datetime.now()
    # 定义两个开奖时间段
    today_start1 = now.replace(hour=21, minute=27, second=0, microsecond=0)
    today_end1 = now.replace(hour=21, minute=37, second=0, microsecond=0)
    today_start2 = now.replace(hour=22, minute=27, second=0, microsecond=0)
    today_end2 = now.replace(hour=22, minute=37, second=0, microsecond=0)

    # 计算下一个开奖时间段的开始时间
    if now < today_start1:
        next_start = today_start1
    elif now < today_start2:
        if now <= today_end1:
            # 在第一个开奖段内或刚结束，直接等第二段
            next_start = today_start2
        else:
            next_start = today_start2
    else:
        # 已过今天所有开奖段，等到明天第一个段 开始修改 3-3
        tomorrow = now + timedelta(days=1)
        next_start = tomorrow.replace(hour=21, minute=27, second=0, microsecond=0)

    wait_seconds = int((next_start - now).total_seconds())
    while wait_seconds > 60:
        logger.info(f"⏳ 距离下一个开奖时间段还有 {wait_seconds} 秒，等待中...")
        time.sleep(60)
        wait_seconds -= 60
    if wait_seconds > 0:
        logger.info(f"⏳ 距离下一个开奖时间段还有 {wait_seconds} 秒，等待中...")
        time.sleep(wait_seconds)
            #  脚本间隔执行时间修改  `time.sleep(3)` 表示3秒
def run_in_drawing_time():
    # 增加SIGTERM信号处理
    def handle_sigterm(signum, frame):
        logger.info("⚠️ 自动循环已停止（收到SIGTERM）")
        sys.exit(0)
    signal.signal(signal.SIGTERM, handle_sigterm)
    logger.info("进入开奖时间段自动循环模式（每3秒执行一次）...")
    try:
        while True:
            if is_in_drawing_time():
                main()
                for handler in logger.handlers:
                    handler.flush()
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(SEPARATOR)
                time.sleep(3)
            else:
                wait_until_next_drawing_time()
                # 修正：等待结束后强制执行一次main，避免错过开奖段
                main()
                for handler in logger.handlers:
                    handler.flush()
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(SEPARATOR)
    except KeyboardInterrupt:
        logger.info("⚠️ 自动循环已停止。")

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--loop':
        run_in_drawing_time()
    else:
        main()
        for handler in logger.handlers:
            handler.flush()
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(SEPARATOR)
