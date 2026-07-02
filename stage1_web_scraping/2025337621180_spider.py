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
    links = [
        "http://item.jd.com/1203982.html",
        "http://item.jd.com/100110965950.html",
        "https://detail.tmall.com/item.htm?id=571274210143",
        "https://cu.manmanbuy.com/discuxiao_542608891.aspx",
        "https://cu.manmanbuy.com/discuxiao_517701972.aspx"
    ]

    for link in links:
        print("\nProcessing:", link)

        if not link.startswith("http"):
            print("Invalid URL")
            continue

        print("Fetching data...")

        result = fetch_api_data(link)

        if result and result.get("ok") == 1:
            df = parse_data(result)

            if not df.empty:
                print(f"✔ {len(df)} records")
                print(df.tail())

                title = result['single'].get('title', 'product')
                filename = format_filename(title)

                os.makedirs("data", exist_ok=True)
                save_path = f"data/{filename}.csv"

                df.to_csv(save_path, index=False, encoding='utf-8-sig')
                print("Saved:", save_path)
            else:
                print("No data found")
        else:
            print("Request failed")


if __name__ == "__main__":
    main()
