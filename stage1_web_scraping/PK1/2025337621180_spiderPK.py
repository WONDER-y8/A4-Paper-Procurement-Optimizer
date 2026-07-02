# -*- coding: utf-8 -*-
import requests
import re
import time
import os
import string
import pandas as pd
from requests.packages.urllib3.exceptions import InsecureRequestWarning

# Disable SSL warnings
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


# ========== 1.  Format File Name ==========
def format_filename(name, max_len=30):
    valid_chars = "-_.() %s%s" % (string.ascii_letters, string.digits)
    return ''.join(c for c in name if c in valid_chars)[:max_len]


# ========== 2. Encode URL for API ==========
def encode_url(url):
    mapping = {'/': '%252F', '?': '%253F', '=': '%253D', ':': '%253A', '&': '%26'}
    return ''.join(mapping.get(c, c) for c in url)


# ========== 3.  Fetch API Data ==========
def fetch_api_data(product_link):
    url = 'https://apapia.manmanbuy.com/ChromeWidgetServices/WidgetServices.ashx'
    session = requests.session()

    timestamp = int(time.time() * 1000)

    postdata = (
        'c_devid=2C5039AF-99D0-4800-BC36-DEB3654D202C'
        '&username=&qs=true&c_engver=1.5.0'
        '&c_devtoken=&c_devmodel=iPhone%20SE&c_contype=wifi&'
        't={}&c_win=w_320_h_568&p_url={}&'
        'c_ostype=ios&jsoncallback=%3F'
        '&c_ctrl=w_search_trend0_f_content'
        '&methodName=getBiJiaInfo_wxsmall'
        '&c_devtype=phone&'
        'jgzspic=no&c_operator=%E4%B8%AD%E5%9B%BD%E7%A7%BB%E5%8A%A8'
        '&c_appver=3.6.0&bj=false&c_dp=2&c_osver=10.3.3'
    ).format(timestamp, encode_url(product_link))

    headers = {
        'Host': 'apapia.manmanbuy.com',
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Proxy-Connection': 'close',
        'Cookie': 'ASP.NET_SessionId=uwhkmhd023ce0yx22jag2e0o;',
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 10_3_3 like Mac OS X) '
                      'AppleWebKit/603.3.8 (KHTML, like Gecko) Mobile/14G60 mmbWebBrowse',
        'Content-Length': str(len(postdata)),
        'Accept-Encoding': 'gzip',
        'Connection': 'close',
    }

    try:
        res = session.post(url, headers=headers, data=postdata, timeout=20, verify=False)
        res.encoding = 'utf-8'
        return res.json()
    except Exception as e:
        print("[ERROR] API request failed")
        return None


# ========== 4. Data Parsing ==========
def parse_data(json_obj):
    if not json_obj or 'single' not in json_obj:
        return pd.DataFrame()

    raw_text = json_obj['single'].get('jiagequshi', '')

    pattern = r'Date\.UTC\((\d+),(\d+),(\d+)\),([\d.]+),"(.*?)"'
    matches = re.findall(pattern, raw_text)

    records = []

    for y, m, d, price, note in matches:
        y, m, d = int(y), int(m) + 1, int(d)

        if m > 12:
            m = 1
            y += 1

        records.append({
            "date": f"{y}-{m:02d}-{d:02d}",
            "price": float(price),
            "note": note
        })

    df = pd.DataFrame(records)

    df["product_name"] = json_obj['single'].get('title', '')
    df["product_url"] = json_obj['single'].get('url', '')

    return df


# ========== 5. Main  ==========
def main():
    products = [
        {
            "url": "https://detail.tmall.com/item.htm?id=729523564359&mi_id=0000jWuXZ_Fb0Rxf3-VB_pQ_I2XSoeNMxAH1ambMMKmq_4M&spm=tbpc.mytb_itemcollect.item.goods&upStreamPrice=7410&skuId=5064268645995",
            "brand": "亚太森博",
            "spec": "70g1箱5包",
            "site": "天猫",
            "shop": "森博办公专营店",
            "type": "橙可乐"
        },
        {
            "url": "https://detail.tmall.com/item.htm?id=528745133415&mi_id=0000bPYp3JB7d4dw7dwbq5FQMMRZXX1EYLp57D9Y_uyvVNw&spm=tbpc.mytb_itemcollect.item.goods&upStreamPrice=2490&skuId=6010754277983",
            "brand": "得力",
            "spec": "70g1箱5包",
            "site": "天猫",
            "shop": "得力班库专卖店",
            "type": "佳宣"
        },
        {
            "url": "https://item.jd.com/10073002467933.html",
            "brand": "晨光",
            "spec": "70g1箱5包",
            "site": "京东",
            "shop": "晨光鲲翔专卖店",
            "type": "蓝晨光"
        },
        {
            "url": "https://detail.tmall.com/item.htm?id=567670458360&mi_id=0000mYAE_axocAW4q5zKqDl4BSmnFtcccVM_xEGiSPbymzY&spm=tbpc.mytb_itemcollect.item.goods&upStreamPrice=7300&skuId=5896893387991",
            "brand": "晨鸣",
            "spec": "70g1箱5包",
            "site": "天猫",
            "shop": "广联办公专营店",
            "type": "晨鸣雪莲"
        },
        {
            "url": "https://item.jd.com/10111828745172.html",
            "brand": "天章",
            "spec": "70g1箱5包",
            "site": "京东",
            "shop": "天章官方旗舰店",
            "type": "新粉天章"
        }
    ]

    all_data = []

    for p in products:
        print("\nProcessing:", p["url"])
        result = fetch_api_data(p["url"])

        if result and result.get("ok") == 1:
            df = parse_data(result)

            if not df.empty:
                for _, row in df.iterrows():
                    all_data.append({
                        "商品品牌": p["brand"],
                        "规格": p["spec"],
                        "来源网站": p["site"],
                        "来源店铺": p["shop"],
                        "类型": p["type"],
                        "时间": row["date"],
                        "价格": row["price"]
                    })
            else:
                print("No data found")
        else:
            print("Request failed")

    final_df = pd.DataFrame(all_data)

    save_path = "2025337621180_result.csv"
    final_df.to_csv(save_path, index=False, encoding='utf-8-sig')

    print("\n✅ All data saved to:", save_path)


if __name__ == "__main__":
    main()
