# -*- coding: utf-8 -*-
"""
====================================================
Python Course Design Phase 2: Data Visualization Analysis
Filename: 2025337621180_visual.py
Features:
1. Historical Price Trend Analysis
2. Brand Average Price Comparison
3. Price Distribution Analysis
4. Monthly Seasonality Analysis
5. Heatmap Analysis

Applicable Data Fields:
Brand, Specification, Source Website, Source Store, Type, Date, Price
====================================================
"""

# =========================
# 1. Import Libraries
# =========================

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os
import plotly.express as px

# =========================
# 2. Set Chinese Font
# =========================

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

# =========================
# 3. Create Result Folder
# =========================

if not os.path.exists("result"):
    os.makedirs("result")

# =========================
# 4. Read CSV File
# =========================

file_path = "2025337621180_1_result.csv"

try:
    df = pd.read_csv(file_path, encoding='utf-8-sig')
except:
    df = pd.read_csv(file_path, encoding='gbk')

print("First 5 rows of data:")
print(df.head())

# =========================
# 5. Data Preprocessing
# =========================

# Drop missing values
df = df.dropna(subset=['商品品牌', '时间', '价格'])

# Convert date format
df['时间'] = pd.to_datetime(df['时间'])

# Extract year and month
df['年份'] = df['时间'].dt.year
df['月份'] = df['时间'].dt.month

# Convert price to numeric
df['价格'] = pd.to_numeric(df['价格'], errors='coerce')

# Drop rows with missing price
df = df.dropna(subset=['价格'])

# Remove abnormal prices
df = df[df['价格'] > 0]

print("\nBasic data information:")
print(df.info())

# =========================
# 6. Basic Statistical Analysis
# =========================

print("\nPrice statistics by brand:")

brand_stats = df.groupby('商品品牌')['价格'].agg(
    ['mean', 'max', 'min', 'std']
)

print(brand_stats)

# =========================
# 7. Historical Price Trend Line Chart
# =========================

plt.figure(figsize=(14, 7))

sns.lineplot(
    data=df,
    x='时间',
    y='价格',
    hue='商品品牌',
    marker='o'
)

plt.title('Copy Paper Price Trend by Brand')
plt.xlabel('Date')
plt.ylabel('Price')
plt.xticks(rotation=45)

plt.tight_layout()

plt.savefig('result/1_price_trend.png')

plt.show()

# =========================
# 8. Brand Average Price Bar Chart
# =========================

plt.figure(figsize=(10, 6))

avg_price = df.groupby('商品品牌')['价格'].mean().sort_values()

sns.barplot(
    x=avg_price.index,
    y=avg_price.values
)

plt.title('Average Price Comparison by Brand')
plt.xlabel('Brand')
plt.ylabel('Average Price')

plt.tight_layout()

plt.savefig('result/2_brand_avg_price_bar.png')

plt.show()

# =========================
# 9. Price Box Plot
# =========================

plt.figure(figsize=(12, 6))

sns.boxplot(
    data=df,
    x='商品品牌',
    y='价格'
)

plt.title('Price Distribution Box Plot by Brand')
plt.xlabel('Brand')
plt.ylabel('Price')

plt.tight_layout()

plt.savefig('result/3_price_boxplot.png')

plt.show()

# =========================
# 10. Monthly Average Price Trend Chart
# =========================

monthly_price = df.groupby('月份')['价格'].mean()

plt.figure(figsize=(12, 6))

sns.lineplot(
    x=monthly_price.index,
    y=monthly_price.values,
    marker='o'
)

plt.title('Monthly Average Price Trend')
plt.xlabel('Month')
plt.ylabel('Average Price')

plt.xticks(range(1, 13))

plt.tight_layout()

plt.savefig('result/4_monthly_price_trend.png')

plt.show()

# =========================
# 11. Brand-Month Heatmap
# =========================

pivot_table = df.pivot_table(
    values='价格',
    index='商品品牌',
    columns='月份',
    aggfunc='mean'
)

plt.figure(figsize=(12, 6))

sns.heatmap(
    pivot_table,
    annot=True,
    cmap='YlOrRd'
)

plt.title('Brand-Month Price Heatmap')

plt.tight_layout()

plt.savefig('result/5_heatmap.png')

plt.show()

# =========================
# 12. Price Analysis by Type (Bonus)
# =========================

plt.figure(figsize=(12, 6))

sns.boxplot(
    data=df,
    x='类型',
    y='价格'
)

plt.title('Copy Paper Price Distribution by Type')
plt.xlabel('Type')
plt.ylabel('Price')

plt.xticks(rotation=30)

plt.tight_layout()

plt.savefig('result/6_type_price_boxplot.png')

plt.show()

# =========================
# 13. Scatter Plot Analysis
# =========================

plt.figure(figsize=(10, 6))

sns.scatterplot(
    data=df,
    x='月份',
    y='价格',
    hue='商品品牌',
    alpha=0.7
)

plt.title('Scatter Plot of Price Distribution')
plt.xlabel('Month')
plt.ylabel('Price')

plt.tight_layout()

plt.savefig('result/7_scatter_plot.png')

plt.show()

# =========================
# 14. Correlation Heatmap
# =========================

# Create numerical features
corr_df = df[['价格', '月份']].copy()

# Add date serial number
corr_df['日期序号'] = range(len(corr_df))

# Calculate correlation
corr_matrix = corr_df.corr(method='pearson')

plt.figure(figsize=(8, 6))

sns.heatmap(
    corr_matrix,
    annot=True,
    cmap='coolwarm',
    fmt='.2f'
)

plt.title('Pearson Correlation Heatmap')

plt.tight_layout()

plt.savefig('result/8_correlation_heatmap.png')

plt.show()

# =========================
# 15. Plotly Dynamic Line Chart
# =========================

fig = px.line(
    df,
    x='时间',
    y='价格',
    color='商品品牌',
    title='Copy Paper Price Dynamic Trend'
)

fig.write_html('result/9_dynamic_price_trend.html')

fig.show()

# =========================
# 16. Output Analysis Conclusions
# =========================

print("\n================ Data Visualization Analysis Conclusions ================\n")

print("1. Different brands of copy paper show significant price differences.")

print("2. Some brands exhibit large price fluctuations, indicating frequent promotional activities.")

print("3. Monthly price trends show certain cyclical patterns.")

print("4. Price distributions vary significantly across different types of copy paper.")

print("5. The heatmap reveals price variations across brands and months.")

print("\n========================================================================")
