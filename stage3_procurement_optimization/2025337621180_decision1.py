# -*- coding: utf-8 -*-

"""
========================================
A4复印纸采购决策系统（第三阶段PK赛版）
========================================
"""

import re

import pandas as pd

# ====================
# 配置参数
# ====================
INITIAL_BUDGET = 20000.0
INITIAL_STORAGE = 40
MAX_STORAGE = 150

# 每月消耗量（箱）
MONTHLY_USAGE = {
    1: 10, 2: 10,
    3: 20, 4: 20,
    5: 20, 6: 20,
    7: 10, 8: 10,
    9: 20, 10: 20,
    11: 20, 12: 20
}

# 为连续计算，把1-4月映射成13-16
def convert_month_index(month):
    if month >= 5:
        return month
    return month + 12

# ====================
# 全局状态
# ====================
budget = INITIAL_BUDGET
inventory = INITIAL_STORAGE
current_index = 5  # 当前已扣减到哪个月份
debug_mode = False
april_deducted = False  # ✅ 新增：标记是否已扣减4月库存
# 品牌历史价格记录
brand_price_history = {}

# ====================
# 读取统计数据库
# ====================
try:
    product_df = pd.read_csv("product_stats.csv", encoding="utf-8-sig")
    brand_df = pd.read_csv("brand_stats.csv", encoding="utf-8-sig")
    DATA_LOADED = True
except:
    product_df = None
    brand_df = None
    DATA_LOADED = False

# ====================
# 工具函数
# ====================
def fmt(num):
    if abs(num - round(num)) < 0.001:
        return str(int(round(num)))
    return str(round(num, 2))

def reset_system():
    """重置系统"""
    global budget, inventory, current_index

    budget = INITIAL_BUDGET
    inventory = INITIAL_STORAGE
    current_index = 5

    # 扣减5月消耗
    inventory -= MONTHLY_USAGE[5]

    # 输出5.1状态
    print(f"5.1,{inventory},{fmt(budget)}")

# ====================
# 商品模糊匹配
# ====================
def split_keywords(input_name):
    """把“得力（白令海）”这类输入拆成可匹配关键词。"""
    text = str(input_name).strip()
    parts = re.split(r"[\s,，;；:：/\\()（）【】\[\]{}<>《》\-_*]+", text)
    return [p for p in parts if p]

def find_match(input_name, current_price=None):
    keywords = split_keywords(input_name)
    keyword_weight = sum(max(len(k), 1) for k in keywords) or 1

    def score_name(name):
        text = str(name)
        score = 0
        for keyword in keywords:
            if keyword in text:
                score += max(len(keyword), 1)
        return score

    # 商品级匹配
    if product_df is not None:
        candidates = product_df.copy()
        candidates["score"] = candidates["clean_name"].apply(score_name)
        candidates = candidates[candidates["score"] > 0]
        if current_price is not None and len(candidates) > 0:
            candidates["price_gap"] = (candidates["avg_price"] - current_price).abs()
            best = candidates.sort_values(
                ["score", "price_gap", "count"],
                ascending=[False, True, False]
            ).iloc[0]
        elif len(candidates) > 0:
            best = candidates.sort_values(
                ["score", "count"],
                ascending=[False, False]
            ).iloc[0]
        else:
            best = None

        if best is not None and best["score"] > 0:
            return {
                "name": best["clean_name"],
                "avg_price": best["avg_price"],
                "q25": best["q25"],
                "q75": best["q75"],
                "confidence": min(1.0, best["score"] / keyword_weight),
                "is_default": False
            }

    # 品牌级 fallback
    if brand_df is not None and len(keywords) > 0:
        brand = keywords[0]
        match = brand_df[
            brand_df["brand"].astype(str).str.contains(brand, na=False, regex=False)
        ]
        if len(match) > 0:
            row = match.iloc[0]
            return {
                "name": row["brand"],
                "avg_price": row["avg_price"],
                "q25": row["q25"],
                "q75": row["q75"],
                "confidence": 0.5 if len(keywords) == 1 else 0.35,
                "is_default": False
            }

    # 默认值
    return {
        "name": "DEFAULT",
        "avg_price": 88,
        "q25": 80,
        "q75": 96,
        "confidence": 0.0,
        "is_default": True
    }

# ====================
# 库存扣减
# ====================
def deduct_inventory_until(target_month):
    global inventory, current_index
    target_index = convert_month_index(target_month)

    while current_index < target_index:
        next_month = current_index + 1
        real_month = next_month if next_month <= 12 else next_month - 12

        global april_deducted
        if real_month == 4:
            april_deducted = True  # ✅ 标记4月已扣
        inventory -= MONTHLY_USAGE.get(real_month, 20)

        inventory = max(inventory, 0)
        current_index += 1

# ====================
# 需求计算
# ====================
def calc_remaining_demand(month):
    current = convert_month_index(month)
    demand = 0
    for idx in range(current + 1, 17):  # 到次年4月
        real_month = idx if idx <= 12 else idx - 12
        demand += MONTHLY_USAGE.get(real_month, 0)
    # 4月30必须保留20箱
    demand += 20
    return demand

def calc_next_n_month_demand(month, n=3):
    current = convert_month_index(month)
    demand = 0
    for i in range(1, n + 1):
        idx = current + i
        if idx > 16:
            break
        real_month = idx if idx <= 12 else idx - 12
        demand += MONTHLY_USAGE.get(real_month, 0)
    return demand

def is_sale_period(month, day):
    # 618
    if month == 6 and 10 <= day <= 25:
        return True

    # 双11
    if month == 11 and 1 <= day <= 20:
        return True

    # 双12
    if month == 12 and 1 <= day <= 20:
        return True

    return False

def calc_target_inventory(month, price, match, safe_inventory, historical_low, sale_bonus):
    """根据价格水平和赛程阶段，计算本次最多想补到的库存。"""
    month_index = convert_month_index(month)
    avg_price = match["avg_price"]
    q25 = match["q25"]
    q75 = match["q75"]

    # 商品统计有时会偏向某个规格，不能只看相对历史价。
    # 低价纸和高价纸需要不同的绝对锚点，避免100+品类被70/75/80误判。
    price_band = max(avg_price, q75)
    if price_band >= 105:
        absolute_strong, absolute_good, absolute_fair = 98, 108, 118
    elif price_band >= 90:
        absolute_strong, absolute_good, absolute_fair = 78, 88, 96
    else:
        absolute_strong, absolute_good, absolute_fair = 70, 75, 80

    low_price = min(q25, avg_price * 0.9)
    good_price = min(q75, avg_price * 1.05)
    fair_price = max(good_price, avg_price * 1.08)

    strong_price = max(low_price, absolute_strong)
    good_limit = max(good_price, absolute_good)
    fair_limit = max(fair_price, absolute_fair)
    high_price_band = price_band >= 105

    budget_factor = max(0.0, min(1.0, budget / INITIAL_BUDGET))

    # 1-4月是收官阶段：机会越来越少，但仍尽量把高价和最后补仓区分开。
    if month_index >= 13:
        if historical_low or price <= good_limit:
            return MAX_STORAGE
        if price <= fair_limit:
            if month >= 3:
                return MAX_STORAGE
            return max(safe_inventory, 120)
        return MAX_STORAGE if month >= 4 else safe_inventory

    if historical_low and price <= good_limit:
        return MAX_STORAGE

    if sale_bonus and price <= strong_price:
        return MAX_STORAGE

    if sale_bonus and price <= good_limit:
        return 130

    if high_price_band and price > good_limit:
        return safe_inventory

    if price <= strong_price:
        if high_price_band and month <= 8:
            return max(safe_inventory, 110)
        target_ratio = 0.75 + 0.2 * budget_factor
        return int(MAX_STORAGE * target_ratio)

    if price <= good_limit:
        if high_price_band:
            if month <= 8:
                return max(safe_inventory, 90)
            if month <= 10:
                return max(safe_inventory, 100)
            return max(safe_inventory, 120)
        if price_band >= 90 and month <= 5:
            return max(safe_inventory, 90)
        if month <= 8:
            return max(safe_inventory, 110)
        if month <= 10:
            return max(safe_inventory, 120)
        return max(safe_inventory, 130)

    if price <= fair_limit:
        if month <= 7:
            return max(safe_inventory, 60)
        if month <= 10:
            return max(safe_inventory, 80)
        return max(safe_inventory, 100)

    return safe_inventory

# ====================
# 决策函数
# ====================
def decide(month, day_str, price, brand):
    global inventory, budget, april_deducted

    # 更新库存到当前月
    if not (month == 5 and current_index == 5):
        deduct_inventory_until(month)

    match = find_match(brand, price)

    # 记录历史价格
    brand_price_history.setdefault(brand, []).append(price)
    history = brand_price_history[brand]
    historical_low = False

    if len(history) >= 3:
        if price <= min(history):
            historical_low = True

    sale_bonus = is_sale_period(month, int(day_str))

    # =========================
    # 1. 未来必须保障的库存（硬底线）
    # =========================
    remaining_demand = calc_next_n_month_demand(month, 3)

    # 当前至少要保证不缺货
    safe_inventory = remaining_demand

    # =========================
    # 2. 最低必须购买量（防断供）
    # =========================
    min_buy = max(0, safe_inventory - inventory)

    # =========================
    # 3. 分层采购策略
    # =========================
    target_inventory = calc_target_inventory(
        month, price, match, safe_inventory, historical_low, sale_bonus
    )

    # =========================
    # 4. 计算最终购买量
    # =========================
    target_buy = max(min_buy, target_inventory - inventory)

    # 仓库限制
    target_buy = min(target_buy, MAX_STORAGE - inventory)

    # 预算限制（⚠️弱化！不再优先节省）
    if price > 0:
        affordable = int(budget // price)
        # 不再强压，只在必须时限制
        target_buy = min(target_buy, affordable)

    target_buy = max(target_buy, 0)

    # =========================
    # 5. 执行购买
    # =========================
    cost = target_buy * price
    budget -= cost
    inventory += target_buy

    print(f"{month}.{day_str},{fmt(price)},{target_buy},{inventory},{fmt(budget)}")

    if debug_mode:
        avg_price = match["avg_price"]
        low_price = min(match["q25"], match["avg_price"] * 0.9)
        good_price = max(min(match["q75"], match["avg_price"] * 1.05), 75)
        print(
            f"[safe:{safe_inventory}] "
            f"[avg:{fmt(avg_price)}] "
            f"[low:{fmt(low_price)}] "
            f"[good:{fmt(good_price)}] "
            f"[target:{target_inventory}] "
            f"[sale:{sale_bonus}] "
            f"[history_low:{historical_low}] "
            f"[match:{match['name']}]"
        )

# ====================
# 主程序
# ====================
print("="*40)
print("A4复印纸采购决策系统 已启动")
print("="*40)
print("统计数据库已加载" if DATA_LOADED else "未加载，使用默认参考价")
print()

reset_system()

while True:
    try:
        user_input = input("\n请输入：month.day,price,brand\n例如：6.20,82,齐心 白云海\n").strip()
        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in ("exit", "quit", "q"):
            # 输出最终4.30库存
            final_inventory = inventory

            # ✅ 只有没扣过4月才扣20
            if not april_deducted:
                final_inventory -= MONTHLY_USAGE[4]

            print(f"4.30,{final_inventory},{fmt(budget)}")

            break

        if cmd == "reset":
            print()
            reset_system()
            continue

        if cmd == "debug on":
            debug_mode = True
            print("调试模式已开启")
            continue

        if cmd == "debug off":
            debug_mode = False
            print("调试模式已关闭")
            continue

        parts = user_input.split(",", 2)
        if len(parts) < 3:
            print("格式错误！")
            continue

        date_str = parts[0].strip()
        price_str = parts[1].strip()
        brand = parts[2].strip()
        month, day_str = map(int, date_str.split("."))
        price = float(price_str)

        decide(month, str(day_str), price, brand)

    except Exception as e:
        print(f"错误：{e}")
        continue
