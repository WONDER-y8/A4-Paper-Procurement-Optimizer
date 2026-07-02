# -*- coding: utf-8 -*-

"""
========================================
A4复印纸价格预测系统（最终比赛稳定版）
========================================

修复内容：
1. 修复“同产品同网站不同店铺”覆盖问题
2. 使用“来源文件”作为唯一序列ID
3. 所有groupby改为series_id
4. 保证10个文件一定预测10个序列
5. 防止递推预测串数据
6. 增强稳定性

最终输出：
产品,来源网站,时间,价格,trend
"""

import os
import re

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from xgboost import XGBRegressor

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)

# ========================================
# 中文显示
# ========================================

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

# ========================================
# 自动读取CSV
# ========================================

folder_path = "."

file_list = [

    f for f in os.listdir(folder_path)
    if f.endswith('.csv')
    and 'predict' not in f

]

all_df = []

for file in file_list:

    file_path = os.path.join(folder_path, file)

    temp_df = pd.read_csv(
        file_path,
        encoding='utf-8-sig'
    )

    # 记录来源文件（核心）
    temp_df['来源文件'] = file

    all_df.append(temp_df)

df = pd.concat(
    all_df,
    ignore_index=True
)

print("成功读取文件数量：", len(file_list))
print("总数据量：", len(df))

# ========================================
# 创建唯一序列ID（比赛关键）
# ========================================

df['series_id'] = df['来源文件']

# ========================================
# 数据预处理
# ========================================

df['时间'] = pd.to_datetime(
    df['时间'],
    errors='coerce'
)

# ========================================
# 价格提取
# ========================================

def extract_price(x):

    if pd.isna(x):
        return np.nan

    x = str(x)

    result = re.findall(
        r'\d+\.?\d*',
        x
    )

    if len(result) == 0:
        return np.nan

    return float(result[0])

df['价格'] = df['价格'].apply(extract_price)

# 删除空值
df = df.dropna(
    subset=['价格', '时间']
)

# ========================================
# 基础价格过滤
# ========================================

df = df[
    (df['价格'] >= 20) &
    (df['价格'] <= 500)
]

# ========================================
# 排序
# ========================================

df = df.sort_values(
    ['series_id', '时间']
)

df = df.reset_index(drop=True)

# ========================================
# IQR异常值处理
# ========================================

clean_df_list = []

series_list = (
    df['series_id']
    .drop_duplicates()
    .tolist()
)

for sid in series_list:

    temp = df[
        df['series_id'] == sid
    ].copy()

    if len(temp) < 5:

        clean_df_list.append(temp)
        continue

    Q1 = temp['价格'].quantile(0.25)
    Q3 = temp['价格'].quantile(0.75)

    IQR = Q3 - Q1

    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR

    temp = temp[
        (temp['价格'] >= lower) &
        (temp['价格'] <= upper)
    ]

    clean_df_list.append(temp)

df = pd.concat(
    clean_df_list,
    ignore_index=True
)

print("异常值处理后数据量：", len(df))

# ========================================
# 编码特征
# ========================================

df['product_code'] = (
    df['产品']
    .astype('category')
    .cat.codes
)

df['platform_code'] = (
    df['来源网站']
    .astype('category')
    .cat.codes
)

# ========================================
# 时间特征
# ========================================

df['weekday'] = df['时间'].dt.weekday
df['month'] = df['时间'].dt.month
df['day'] = df['时间'].dt.day
df['quarter'] = df['时间'].dt.quarter

df['is_weekend'] = (
    df['weekday'] >= 5
).astype(int)

df['is_back_to_school'] = (
    df['month'].isin([8, 9])
).astype(int)

df['is_mid_year_sale'] = (
    df['month'] == 6
).astype(int)

df['is_double11'] = (
    df['month'] == 11
).astype(int)

# ========================================
# 滞后特征
# ========================================

lag_features = [1, 2, 3, 7, 14]

group_columns = ['series_id']

for lag in lag_features:

    df[f'lag{lag}'] = (

        df.groupby(group_columns)['价格']
        .shift(lag)

    )

# ========================================
# 差分特征
# ========================================

df['price_change_1'] = (

    df.groupby(group_columns)['价格']
    .pct_change(1)

)

df['price_change_7'] = (

    df.groupby(group_columns)['价格']
    .pct_change(7)

)

df['diff1'] = (

    df.groupby(group_columns)['价格']
    .diff(1)

)

df['diff7'] = (

    df.groupby(group_columns)['价格']
    .diff(7)

)

# ========================================
# 滚动特征
# ========================================

df['rolling_mean_7'] = (

    df.groupby(group_columns)['价格']
    .apply(
        lambda x:
        x.shift(1).rolling(7).mean()
    )
    .reset_index(drop=True)

)

df['rolling_max_7'] = (

    df.groupby(group_columns)['价格']
    .apply(
        lambda x:
        x.shift(1).rolling(7).max()
    )
    .reset_index(drop=True)

)

df['rolling_min_7'] = (

    df.groupby(group_columns)['价格']
    .apply(
        lambda x:
        x.shift(1).rolling(7).min()
    )
    .reset_index(drop=True)

)

df['rolling_std_7'] = (

    df.groupby(group_columns)['价格']
    .apply(
        lambda x:
        x.shift(1).rolling(7).std()
    )
    .reset_index(drop=True)

)

# ========================================
# 删除空值
# ========================================

df = df.dropna(
    subset=[
        'lag1',
        'lag7',
        'rolling_mean_7'
    ]
)

print("\n特征工程完成")

# ========================================
# 检查序列数量
# ========================================

print("\n序列数量：")
print(df['series_id'].nunique())

# ========================================
# 划分训练测试集
# ========================================

train_list = []
test_list = []

for sid in df['series_id'].unique():

    temp = df[
        df['series_id'] == sid
    ]

    if len(temp) < 10:
        continue

    split_index = int(len(temp) * 0.8)

    train_list.append(
        temp.iloc[:split_index]
    )

    test_list.append(
        temp.iloc[split_index:]
    )

train = pd.concat(train_list)
test = pd.concat(test_list)

print("\n训练集大小：", len(train))
print("测试集大小：", len(test))

# ========================================
# 特征列
# ========================================

feature_columns = [

    'product_code',
    'platform_code',

    'lag1',
    'lag2',
    'lag3',
    'lag7',
    'lag14',

    'weekday',
    'month',
    'day',
    'quarter',

    'price_change_1',
    'price_change_7',

    'diff1',
    'diff7',

    'rolling_mean_7',

    'rolling_max_7',
    'rolling_min_7',
    'rolling_std_7',

    'is_weekend',
    'is_back_to_school',
    'is_mid_year_sale',
    'is_double11'
]

X_train = train[feature_columns]
y_train = train['价格']

X_test = test[feature_columns]
y_test = test['价格']

# ========================================
# XGBoost模型
# ========================================

model = XGBRegressor(

    n_estimators=600,
    learning_rate=0.05,

    max_depth=6,

    subsample=0.8,
    colsample_bytree=0.8,

    reg_alpha=0.1,
    reg_lambda=1.0,

    objective='reg:squarederror',

    random_state=42,
    n_jobs=-1
)

model.fit(X_train, y_train)

print("\n模型训练完成")

# ========================================
# 模型评估
# ========================================

pred = model.predict(X_test)

mae = mean_absolute_error(
    y_test,
    pred
)

rmse = np.sqrt(
    mean_squared_error(
        y_test,
        pred
    )
)

print("\nMAE:", round(mae, 4))
print("RMSE:", round(rmse, 4))

# ========================================
# Actual vs Predicted Visualization
# ========================================

plt.figure(figsize=(14, 6))

plt.plot(
    y_test.values[:200],
    label='Actual Price'
)

plt.plot(
    pred[:200],
    label='Predicted Price'
)

plt.title('Actual vs Predicted Price')
plt.xlabel('Sample')
plt.ylabel('Price')

plt.legend()

plt.tight_layout()

plt.savefig(
    'actual_vs_predicted.png'
)

plt.show()

# ========================================
# 未来递推预测
# ========================================

future_result = []

predict_days = 30

eps = 0.01

for sid in df['series_id'].unique():

    product_df = df[
        df['series_id'] == sid
    ].copy()

    product_df = product_df.sort_values('时间')

    if len(product_df) < 15:
        continue

    # 固定信息（防止串数据）
    product_name = product_df['产品'].iloc[0]
    website_name = product_df['来源网站'].iloc[0]

    history = product_df.copy()

    latest_date = history['时间'].max()

    for i in range(1, predict_days + 1):

        future_date = (
            latest_date +
            pd.Timedelta(days=i)
        )

        # ====================================
        # 新行
        # ====================================

        new_row = history.iloc[-1:].copy()

        new_row['时间'] = future_date

        # ====================================
        # 时间特征
        # ====================================

        new_row['weekday'] = future_date.weekday()

        new_row['month'] = future_date.month

        new_row['day'] = future_date.day

        new_row['quarter'] = (
            (future_date.month - 1) // 3 + 1
        )

        new_row['is_weekend'] = int(
            future_date.weekday() >= 5
        )

        new_row['is_back_to_school'] = int(
            future_date.month in [8, 9]
        )

        new_row['is_mid_year_sale'] = int(
            future_date.month == 6
        )

        new_row['is_double11'] = int(
            future_date.month == 11
        )

        # ====================================
        # 拼接
        # ====================================

        history = pd.concat(
            [history, new_row],
            ignore_index=True
        )

        # ====================================
        # 重建特征
        # ====================================

        for lag in lag_features:

            history[f'lag{lag}'] = (
                history['价格']
                .shift(lag)
            )

        history['price_change_1'] = (
            history['价格']
            .pct_change(1)
        )

        history['price_change_7'] = (
            history['价格']
            .pct_change(7)
        )

        history['diff1'] = (
            history['价格']
            .diff(1)
        )

        history['diff7'] = (
            history['价格']
            .diff(7)
        )

        history['rolling_mean_7'] = (
            history['价格']
            .shift(1)
            .rolling(7)
            .mean()
        )

        history['rolling_max_7'] = (
            history['价格']
            .shift(1)
            .rolling(7)
            .max()
        )

        history['rolling_min_7'] = (
            history['价格']
            .shift(1)
            .rolling(7)
            .min()
        )

        history['rolling_std_7'] = (
            history['价格']
            .shift(1)
            .rolling(7)
            .std()
        )

        # ====================================
        # 预测
        # ====================================

        X_input = history.iloc[-1:][feature_columns]

        future_price = model.predict(
            X_input
        )[0]

        last_price = history['价格'].iloc[-2]

        # ====================================
        # 整数吸附（非常有效）
        # ====================================

        future_price = round(future_price)

        # ====================================
        # 周末价格通常不变
        # ====================================

        if future_date.weekday() >= 5:
            future_price = last_price

        # ====================================
        # 稳定器
        # ====================================



        upper = last_price * 1.05
        lower = last_price * 0.95

        future_price = min(
            future_price,
            upper
        )

        future_price = max(
            future_price,
            lower
        )

        # ====================================
        # 动态trend（高级优化版）
        # ====================================

        change_ratio = (
                               future_price - last_price
                       ) / last_price

        # 最近30天波动率
        recent_std = (
            history['价格']
            .pct_change()
            .tail(30)
            .std()
        )

        # 动态阈值
        threshold = max(
            0.01,
            recent_std * 1.5
        )

        # 小波动视为不变
        if abs(change_ratio) < threshold:

            future_price = last_price

            trend = 0

        elif change_ratio > 0:

            trend = 1

        else:

            trend = -1

        # ====================================
        # 保存结果
        # ====================================

        future_result.append({

            '产品': product_name,

            '来源网站': website_name,

            '时间': future_date.strftime('%Y-%m-%d'),

            '价格': round(float(future_price), 2),

            'trend': trend
        })

        # ====================================
        # 写回历史
        # ====================================

        history.loc[
            history.index[-1],
            '价格'
        ] = future_price

# ========================================
# 导出结果
# ========================================

predict_df = pd.DataFrame(future_result)

predict_df.to_csv(

    '2025337621180_predict.csv',

    index=False,

    encoding='utf-8-sig'
)

print("\n预测结果：")
print(predict_df.head())

print("\n最终文件已导出")
print("2025337621180_predict.csv")

# ========================================
# Historical + Future Forecast Visualization
# ========================================

# Select one product for visualization
sample_product = predict_df['产品'].iloc[0]

history_df = df[
    df['产品'] == sample_product
].copy()

future_df = predict_df[
    predict_df['产品'] == sample_product
].copy()

future_df['时间'] = pd.to_datetime(
    future_df['时间']
)

plt.figure(figsize=(14, 6))

# Historical price
plt.plot(
    history_df['时间'],
    history_df['价格'],
    label='Historical Price'
)

# Future forecast
plt.plot(
    future_df['时间'],
    future_df['价格'],
    label='Future Forecast'
)

plt.title(
    f'Historical and Future 30-Day Forecast: {sample_product}'
)

plt.xlabel('Date')
plt.ylabel('Price')

plt.legend()

plt.tight_layout()

plt.savefig(
    'future_30day_forecast.png'
)

plt.show()

# ========================================
# 19. 交互式采购推荐系统
# ========================================

print("\n====================================")
print("A4复印纸智能采购推荐系统")
print("====================================")

# =========================
# 用户输入
# =========================

budget = float(input("\n请输入预算金额："))

print("\n可选需求：")
print("1 = 价格下降")
print("0 = 价格稳定")
print("-1 = 价格上涨")
print("2 = 不限")

trend_input = int(
    input("\n请输入期望趋势：")
)

brand_input = input(
    "\n请输入指定品牌（直接回车表示不限）："
).strip()

website_input = input(
    "\n请输入指定网站（直接回车表示不限）："
).strip()

# =========================
# 读取预测结果
# =========================

predict_df = pd.read_csv(
    '2025337621180_predict.csv',
    encoding='utf-8-sig'
)

print("\n成功读取预测结果")
print("数据量：", len(predict_df))

# ========================================
# 20. 数据预处理
# ========================================

predict_df['价格'] = pd.to_numeric(
    predict_df['价格'],
    errors='coerce'
)

predict_df = predict_df.dropna(
    subset=['价格']
)

# ========================================
# 21. 趋势筛选
# ========================================

if trend_input != 2:

    predict_df = predict_df[
        predict_df['trend'] == trend_input
    ]

# ========================================
# 22. 品牌筛选
# ========================================

if brand_input != "":

    predict_df = predict_df[

        predict_df['产品']
        .astype(str)
        .str.contains(
            brand_input,
            na=False
        )

    ]

# ========================================
# 23. 网站筛选
# ========================================

if website_input != "":

    predict_df = predict_df[

        predict_df['来源网站']
        .astype(str)
        .str.contains(
            website_input,
            na=False
        )

    ]

# ========================================
# 24. 判断是否为空
# ========================================

if len(predict_df) == 0:

    print("\n没有符合条件的商品")

else:

    # ====================================
    # 25. 同商品取最低价
    # ====================================

    best_df = (

        predict_df
        .sort_values('价格')
        .groupby('产品')
        .first()
        .reset_index()

    )

    # ====================================
    # 26. 按价格排序
    # ====================================

    best_df = best_df.sort_values(
        '价格'
    )

    # ====================================
    # 27. 贪心采购算法
    # ====================================

    result = []

    remain_budget = budget

    total_cost = 0

    for _, row in best_df.iterrows():

        price = float(row['价格'])

        # 至少能买1件
        if remain_budget >= price:

            # 最大购买数量
            quantity = int(
                remain_budget // price
            )

            cost = round(
                quantity * price,
                2
            )

            result.append({

                '品牌': row['产品'],

                '来源网站': row['来源网站'],

                '预测日期': row['时间'],

                '预测单价': round(price, 2),

                '购买数量': quantity,

                '预计花费': cost,

                '价格趋势': row['trend']

            })

            remain_budget -= cost

            total_cost += cost

    # ====================================
    # 28. 输出推荐结果
    # ====================================

    if len(result) == 0:

        print("\n预算不足，无法购买任何商品")

    else:

        recommend_df = pd.DataFrame(result)

        print("\n====================================")
        print("推荐采购方案")
        print("====================================")

        print(recommend_df)

        print("\n总花费：", round(total_cost, 2))

        print("剩余预算：", round(remain_budget, 2))

        # ====================================
        # 29. 导出推荐方案
        # ====================================

        recommend_df.to_csv(

            '2025337621180_model_result.csv',

            index=False,

            encoding='utf-8-sig'
        )

        print("\n推荐结果已导出：")
        print("2025337621180_model_result.csv")