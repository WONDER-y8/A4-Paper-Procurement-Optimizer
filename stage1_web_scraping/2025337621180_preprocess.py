# -*- coding: utf-8 -*-
import pandas as pd
import matplotlib.pyplot as plt
import os


# ========= 1. Read data =========
def load_data(path):
    try:
        df = pd.read_csv(path)
        print(f"✔ Loaded {len(df)} rows")
        return df
    except Exception as e:
        print("❌ Failed to load file:", e)
        return None


# ========= 2. Data cleaning =========
def clean_data(df):
    # converse date
    df['date'] = pd.to_datetime(df['date'], errors='coerce')

    # converse price
    df['price'] = pd.to_numeric(df['price'], errors='coerce')

    # Delete invalid data
    df = df.dropna(subset=['date', 'price'])

    # sort
    df = df.sort_values(by='date')

    print(f"✔ After cleaning: {len(df)} rows")

    return df


# ========= 3. Fundamental analysis =========
def analyze_trend(df):
    print("\n=== Price Analysis ===")

    if df.empty:
        print("❌ No valid data after cleaning")
        return None

    min_price = df['price'].min()
    max_price = df['price'].max()
    avg_price = df['price'].mean()

    start_price = df.iloc[0]['price']
    end_price = df.iloc[-1]['price']

    if end_price > start_price:
        trend = "Increasing 📈"
    elif end_price < start_price:
        trend = "Decreasing 📉"
    else:
        trend = "Stable ➖"

    print(f"Min Price: {min_price}")
    print(f"Max Price: {max_price}")
    print(f"Average Price: {avg_price:.2f}")
    print(f"Trend: {trend}")

    return {
        "min": min_price,
        "max": max_price,
        "avg": avg_price,
        "trend": trend
    }


# ========= 4. Draw a picture=========
def plot_price(df, save_path):
    plt.figure()

    plt.plot(df['date'], df['price'])
    plt.xlabel("Date")
    plt.ylabel("Price")
    plt.title("Price Trend")

    plt.xticks(rotation=45)
    plt.tight_layout()

    plt.savefig(save_path)
    print(f"📊 Chart saved: {save_path}")

    plt.close()


# ========= 5. Generate reports =========
def generate_report(stats, save_path):
    with open(save_path, 'w', encoding='utf-8') as f:
        f.write("=== Price Analysis Report ===\n\n")
        f.write(f"Min Price: {stats['min']}\n")
        f.write(f"Max Price: {stats['max']}\n")
        f.write(f"Average Price: {stats['avg']:.2f}\n")
        f.write(f"Trend: {stats['trend']}\n")

    print(f"📝 Report saved: {save_path}")


# ========= 6. Save the cleaned CSV =========
def save_cleaned_data(df, save_path):
    df_copy = df.copy()

    # Uniform date format
    df_copy['date'] = df_copy['date'].dt.strftime('%Y-%m-%d')

    df_copy.to_csv(save_path, index=False, encoding='utf-8-sig')

    print(f"🧹 Cleaned data saved: {save_path}")


# ========= 7. Main =========
def main():
    file_path = input("Enter CSV file path:\n> ").strip()

    df = load_data(file_path)
    if df is None:
        return

    df = clean_data(df)

    stats = analyze_trend(df)
    if stats is None:
        return

    # ===== Generate output directory based on input file names =====
    base_name = os.path.splitext(os.path.basename(file_path))[0]
    output_dir = os.path.join(os.path.dirname(file_path), base_name)
    os.makedirs(output_dir, exist_ok=True)

    chart_path = os.path.join(output_dir, f"price_trend_{base_name}.png")
    report_path = os.path.join(output_dir, f"report_{base_name}.txt")
    clean_csv_path = os.path.join(output_dir, f"cleaned_{base_name}.csv")

    plot_price(df, chart_path)
    generate_report(stats, report_path)
    save_cleaned_data(df, clean_csv_path)

    print("\n✅ All tasks completed!")


if __name__ == "__main__":
    main()
