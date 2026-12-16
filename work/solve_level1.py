import re
import json
import sqlite3
from datetime import datetime
import pandas as pd

csv_path = "level1/crm_members.csv"
db_path = "level1/pos.db"
EXPORT_DATE = datetime.strptime("2026-11-30", "%Y-%m-%d").date()

df_raw = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
conn = sqlite3.connect(db_path)

# ==========================================
# 1-1 資料盤點
# ==========================================
print("=== [1-1 資料盤點] ===")
print(f"crm_members.csv 筆數 (Q1): {len(df_raw)}")
print("crm_members.csv 欄位:", list(df_raw.columns))

tables = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table';", conn)
for t in tables["name"]:
    df_t = pd.read_sql(f"SELECT * FROM {t}", conn)
    print(f"pos.db / {t}: {len(df_t)} 筆, 欄位={list(df_t.columns)}")

# ==========================================
# 1-2 資料剖析（以移除完全重複列為基礎）
# ==========================================
q1_raw_count = len(df_raw)
df_dedup_exact = df_raw.drop_duplicates().copy()
q2_exact_dup_count = q1_raw_count - len(df_dedup_exact)
after_exact_dedup_count = len(df_dedup_exact)

na_tokens = {"", "na", "n/a", "null", "none", "nan"}

def is_missing(val):
    return str(val).strip().lower() in na_tokens

print("\n=== [1-2 欄位空值數與空值率（去完全重複後）] ===")
for col in df_dedup_exact.columns:
    null_cnt = int(df_dedup_exact[col].apply(is_missing).sum())
    null_rate = (null_cnt / after_exact_dedup_count) * 100 if after_exact_dedup_count else 0.0
    print(f"- {col}: 空值 {null_cnt} 筆 ({null_rate:.2f}%) | 原始唯一值範例={df_dedup_exact[col].unique().tolist()[:6]}")

# ==========================================
# 標準化與檢核函式（STD-01 ~ STD-06）
# ==========================================
def std_phone(val):
    if is_missing(val):
        return None, False
    digits = re.sub(r"\D", "", str(val))
    if digits.startswith("886"):
        digits = "0" + digits[3:]
    if re.fullmatch(r"09\d{8}", digits):
        return digits, False
    return None, True

def std_email(val):
    if is_missing(val):
        return None, False
    s = str(val).strip().lower()
    if re.fullmatch(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", s):
        return s, False
    return None, True

def std_date(val):
    if is_missing(val):
        return None, False
    s = str(val).strip()
    for pattern, is_roc in [
        (r"^(\d{2,3})[./-](\d{1,2})[./-](\d{1,2})$", True),
        (r"^(\d{4})[./-](\d{1,2})[./-](\d{1,2})$", False),
    ]:
        m = re.match(pattern, s)
        if m:
            y = int(m.group(1)) + (1911 if is_roc else 0)
            mo, d = int(m.group(2)), int(m.group(3))
            try:
                return datetime(y, mo, d).date().strftime("%Y-%m-%d"), False
            except ValueError:
                return None, True

    m_compact = re.match(r"^(\d{4})(\d{2})(\d{2})$", s)
    if m_compact:
        y, mo, d = int(m_compact.group(1)), int(m_compact.group(2)), int(m_compact.group(3))
        try:
            return datetime(y, mo, d).date().strftime("%Y-%m-%d"), False
        except ValueError:
            return None, True

    return None, True

def std_gender(val):
    if is_missing(val):
        return "U"
    s = str(val).strip().lower()
    if s in {"m", "男", "1", "male"}:
        return "M"
    if s in {"f", "女", "2", "female"}:
        return "F"
    return "U"

def std_city(val):
    if is_missing(val):
        return "未知"
    raw_clean = str(val).strip().replace("台", "臺")
    key = raw_clean.lower()
    city_map = {
        "臺北市": "臺北市", "臺北": "臺北市", "台北": "臺北市", "taipei": "臺北市", "taipei city": "臺北市", "tpe": "臺北市",
        "新北市": "新北市", "新北": "新北市", "new taipei": "新北市", "new taipei city": "新北市", "newtaipei": "新北市",
        "桃園市": "桃園市", "桃園": "桃園市", "taoyuan": "桃園市", "taoyuan city": "桃園市",
        "臺中市": "臺中市", "臺中": "臺中市", "台中": "臺中市", "taichung": "臺中市", "taichung city": "臺中市",
        "臺南市": "臺南市", "臺南": "臺南市", "台南": "臺南市", "tainan": "臺南市", "tainan city": "臺南市",
        "高雄市": "高雄市", "高雄": "高雄市", "kaohsiung": "高雄市", "kaohsiung city": "高雄市",
    }
    return city_map.get(key, raw_clean)

def std_member_id(val):
    s = str(val).strip().upper()
    if s.startswith("M"):
        s = s[1:]
    return f"M{s.zfill(6)}"

def std_level(val):
    if is_missing(val):
        return "一般"
    s = str(val).strip().lower()
    if any(k in s for k in ["金", "gold", "vip"]):
        return "金卡"
    if any(k in s for k in ["銀", "silver"]):
        return "銀卡"
    if any(k in s for k in ["一般", "normal", "basic", "普"]):
        return "一般"
    return s

def mask_phone(p):
    s = str(p).strip()
    return f"{s[:2]}***{s[-2:]}" if len(s) >= 4 else "***"

def mask_email(e):
    s = str(e).strip()
    if "@" in s:
        name, domain = s.split("@", 1)
        head = name[0] if name else "*"
        return f"{head}***@{domain}"
    return "***"

df = df_dedup_exact.copy()
df["clean_phone"], phone_invalid = zip(*df["phone"].apply(std_phone))
df["clean_email"], email_invalid = zip(*df["email"].apply(std_email))
df["clean_birthday"], bday_invalid = zip(*df["birthday"].apply(std_date))
df["clean_join_date"], _ = zip(*df["join_date"].apply(std_date))

q3_invalid_email = int(sum(email_invalid))
q4_invalid_phone = int(sum(phone_invalid))
q5_invalid_bday = int(sum(bday_invalid))
q6_future_join = int(sum(
    1 for d in df["clean_join_date"]
    if d and datetime.strptime(d, "%Y-%m-%d").date() > EXPORT_DATE
))

print("\n=== [1-2 異常檢核與遮罩範例] ===")
print(f"Email 無效 (Q3): {q3_invalid_email} | 範例: {[mask_email(v) for v, bad in zip(df['email'], email_invalid) if bad][:3]}")
print(f"手機無效 (Q4): {q4_invalid_phone} | 範例: {[mask_phone(v) for v, bad in zip(df['phone'], phone_invalid) if bad][:3]}")
print(f"生日無效 (Q5): {q5_invalid_bday} | 範例: {[v for v, bad in zip(df['birthday'], bday_invalid) if bad][:3]}")
future_mask = [d and datetime.strptime(d, "%Y-%m-%d").date() > EXPORT_DATE for d in df["clean_join_date"]]
print(f"入會日晚於匯出日 (Q6): {q6_future_join} | 範例: {[d for d, f in zip(df['clean_join_date'], future_mask) if f][:3]}")

# ==========================================
# 1-3 標準化與去重
# ==========================================
df["clean_member_id"] = df["member_id"].apply(std_member_id)
df["clean_name"] = df["name"].apply(lambda x: str(x).strip() if not is_missing(x) else None)
df["clean_gender"] = df["gender"].apply(std_gender)
df["clean_city"] = df["city"].apply(std_city)
df["clean_member_level"] = df["member_level"].apply(std_level)

df["_sort_join"] = df["clean_join_date"].fillna("9999-12-31")
df = df.sort_values(by=["_sort_join", "clean_member_id"], ascending=[True, True])

has_phone = df[df["clean_phone"].notna()].drop_duplicates(subset=["clean_phone"], keep="first")
no_phone_has_email = df[df["clean_phone"].isna() & df["clean_email"].notna()].drop_duplicates(subset=["clean_email"], keep="first")
neither = df[df["clean_phone"].isna() & df["clean_email"].isna()]

df_clean = pd.concat([has_phone, no_phone_has_email, neither], ignore_index=True)
df_clean = df_clean.sort_values(by="clean_member_id").reset_index(drop=True)

df_final = pd.DataFrame({
    "member_id": df_clean["clean_member_id"],
    "name": df_clean["clean_name"],
    "gender": df_clean["clean_gender"],
    "birthday": df_clean["clean_birthday"],
    "phone": df_clean["clean_phone"],
    "email": df_clean["clean_email"],
    "city": df_clean["clean_city"],
    "join_date": df_clean["clean_join_date"],
    "member_level": df_clean["clean_member_level"],
})
df_final.to_csv("work/clean_members_level1.csv", index=False, encoding="utf-8-sig")

q7_final_members = int(len(df_final))
q8_taipei_members = int((df_final["city"] == "臺北市").sum())
dup_person_removed = int(after_exact_dedup_count - q7_final_members)

print("\n=== [1-3 步驟筆數摘要] ===")
print(f"1. 移除完全重複: {q1_raw_count} -> {after_exact_dedup_count} (移除 {q2_exact_dup_count})")
print(f"2. 標準化: {after_exact_dedup_count} -> {after_exact_dedup_count}")
print(f"3. 去除重複註冊: {after_exact_dedup_count} -> {q7_final_members} (移除 {dup_person_removed})")
print(f"臺北市會員數 (Q8): {q8_taipei_members}")

# ==========================================
# 1-4 資料字典：clean_members
# ==========================================
data_dict_md = """### 1-4 資料字典：clean_members

| 欄位 | 中文名稱 | 型別 | 格式／值域 | 必填 | 範例 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| member_id | 會員編號 | TEXT | M + 6 碼數字（STD-06 補零至 6 碼；表頭慣例 M + 5 碼） | ✔ | M000001 |
| name | 會員姓名 | TEXT | 去除前後空白之字串 | ✘ | 林小美 |
| gender | 性別 | TEXT | STD-04：M、F、U | ✔ | F |
| birthday | 出生日期 | TEXT | STD-03：YYYY-MM-DD，無效日期為空值 | ✘ | 1992-08-15 |
| phone | 手機號碼 | TEXT | STD-01：09 開頭共 10 碼數字，無效為空值 | ✘ | 0912345678 |
| email | 電子信箱 | TEXT | STD-02：小寫標準 Email 格式，無效為空值 | ✘ | mei@example.com |
| city | 居住城市 | TEXT | STD-05：六都正式名稱或 未知 | ✔ | 臺北市 |
| join_date | 入會日期 | TEXT | STD-03：YYYY-MM-DD | ✘ | 2025-03-01 |
| member_level | 會員等級 | TEXT | 一般、銀卡、金卡 | ✔ | 一般 |
"""

print("\n=== [1-4 資料字典：clean_members] ===")
print(data_dict_md)

with open("work/data_dictionary_level1.md", "w", encoding="utf-8") as f:
    f.write(data_dict_md) 
    
# ==========================================
# 1-5 城市會員與營業門市分析
# ==========================================
print("\n=== [1-5 城市會員與營業門市分析] ===")
stores_df = pd.read_sql("SELECT * FROM stores", conn)
stores_df["clean_city"] = stores_df["city"].apply(std_city)
open_stores = stores_df[stores_df["status"] == "OPEN"]

city_members = df_final["city"].value_counts().rename("會員數")
city_stores = open_stores["clean_city"].value_counts().rename("營業中門市數")

analysis_df = pd.concat([city_members, city_stores], axis=1).fillna(0)
analysis_df["會員數"] = analysis_df["會員數"].astype(int)
analysis_df["營業中門市數"] = analysis_df["營業中門市數"].astype(int)
analysis_df["每店平均會員數"] = analysis_df.apply(
    lambda r: round(r["會員數"] / r["營業中門市數"], 1) if r["營業中門市數"] > 0 else 0.0, axis=1
)
print(analysis_df.sort_values(by="會員數", ascending=False))

q9_kaohsiung_avg = float(analysis_df.loc["高雄市", "每店平均會員數"]) if "高雄市" in analysis_df.index else 0.0

# ==========================================
# 輸出 answers_level1.json
# ==========================================
answers = {
    "Q1": q1_raw_count,
    "Q2": q2_exact_dup_count,
    "Q3": q3_invalid_email,
    "Q4": q4_invalid_phone,
    "Q5": q5_invalid_bday,
    "Q6": q6_future_join,
    "Q7": q7_final_members,
    "Q8": q8_taipei_members,
    "Q9": round(q9_kaohsiung_avg, 1),
}

with open("answers_level1.json", "w", encoding="utf-8") as f:
    json.dump(answers, f, indent=2, ensure_ascii=False)

print("\n=== [最終輸出 answers_level1.json] ===")
print(json.dumps(answers, indent=2))
